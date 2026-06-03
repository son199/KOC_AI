import json
import logging
from typing import Any

import google.generativeai as genai
from google.generativeai.types import GenerationConfig


logger = logging.getLogger("gemini_json")


class GeminiJSONError(Exception):
    """Raised when Gemini does not return parseable JSON after retries."""


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _extract_json_document(raw_text: str) -> str:
    text = _strip_json_fences(raw_text)
    if not text:
        return text

    first_object = text.find("{")
    first_array = text.find("[")
    starts = [index for index in (first_object, first_array) if index >= 0]
    if not starts:
        return text

    start = min(starts)
    opener = text[start]
    closer = "}" if opener == "{" else "]"
    end = text.rfind(closer)
    if end <= start:
        return text[start:]
    return text[start : end + 1]


def loads_gemini_json(raw_text: str) -> Any:
    """Parse Gemini JSON text while tolerating markdown fences and prefix/suffix text."""
    return json.loads(_extract_json_document(raw_text))


def generate_json_with_retry(
    model: genai.GenerativeModel,
    prompt_text: str,
    *,
    operation_name: str,
    temperatures: tuple[float, ...] = (0.7, 0.25),
    max_output_tokens: tuple[int, ...] = (8192, 12000),
) -> Any:
    """
    Generate and parse JSON from Gemini.

    The common failure mode is a truncated JSON string when the response is too long.
    Retrying with a larger token budget and lower temperature is safer than trying to
    persist a locally "repaired" incomplete business object.
    """
    last_error: Exception | None = None
    attempts = max(len(temperatures), len(max_output_tokens))

    for attempt_index in range(attempts):
        temperature = temperatures[min(attempt_index, len(temperatures) - 1)]
        token_budget = max_output_tokens[min(attempt_index, len(max_output_tokens) - 1)]
        retry_suffix = ""
        if attempt_index:
            retry_suffix = (
                "\n\nYour previous response was not valid JSON. Return one complete, "
                "closed JSON document only. Keep strings concise. Do not add markdown."
            )

        try:
            response = model.generate_content(
                prompt_text + retry_suffix,
                generation_config=GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=token_budget,
                    response_mime_type="application/json",
                ),
            )
            raw_text = response.text.strip()
            return loads_gemini_json(raw_text)
        except json.JSONDecodeError as exc:
            last_error = exc
            preview = raw_text[:300] if "raw_text" in locals() else ""
            logger.warning(
                "%s returned invalid JSON on attempt %d/%d: %s | preview=%r",
                operation_name,
                attempt_index + 1,
                attempts,
                exc,
                preview,
            )
        except Exception as exc:
            last_error = exc
            logger.exception("%s Gemini call failed on attempt %d/%d", operation_name, attempt_index + 1, attempts)

    raise GeminiJSONError(f"{operation_name} returned invalid JSON after {attempts} attempts: {last_error}") from last_error

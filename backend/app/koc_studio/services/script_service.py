import json
import logging
import time
from pathlib import Path
from uuid import UUID

import google.generativeai as genai
from google.generativeai.types import GenerationConfig
from jinja2 import Environment, FileSystemLoader
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import (
    GenerateScriptRequest,
    ProductInfo,
    ReviewScript,
    ScriptScoreReport,
    ConfirmScriptRequest,
)
from app.koc_studio.services.gemini_json import GeminiJSONError, generate_json_with_retry

logger = logging.getLogger("script_service")

# Minimum threshold for script confirmation
_SCORE_THRESHOLD_OVERALL = 60
_SCORE_THRESHOLD_COMPLIANCE = 70

# Timing tolerance: allow ±8s deviation from target
_TIMING_TOLERANCE_SECONDS = 8.0


class ScriptError(Exception):
    """Generic error during script generation."""
    pass


class ScriptValidationError(Exception):
    """Raised when a generated script fails content validation."""
    pass


class ScriptService:
    """
    Orchestrates script generation using Gemini AI.
    Handles prompt rendering, API calls, validation, scoring, and persistence.
    """

    def __init__(self) -> None:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel("gemini-2.5-flash")
        prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        self.jinja_env = Environment(loader=FileSystemLoader(str(prompts_dir)))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate_review_script(
        self,
        db: AsyncSession,
        koc_id: UUID,
        request: GenerateScriptRequest,
    ) -> tuple[ReviewScript, str]:
        """
        End-to-end script generation:
        1. Load KOC — phase_4 must be passed.
        2. Render review_script.j2 with full context.
        3. Call Gemini JSON mode.
        4. Parse & validate ReviewScript.
        5. Validate timing.
        6. Save file to disk.
        7. Return ReviewScript.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ScriptError(f"KOC not found: {koc_id}")

        phase_status = dict(koc.phase_status or {})
        if phase_status.get("phase_4") != "passed":
            raise ScriptError(
                "Phase 4 (Sales Brain) must be completed before generating scripts."
            )

        # Build prompt context
        koc_json = json.dumps(
            {
                "name": koc.name,
                "market": koc.market,
                "gender": koc.gender,
                "age_range": koc.age_range,
                "main_niche": koc.main_niche,
                "audience": koc.audience,
                "personality": koc.personality,
                "expertise_level": koc.expertise_level,
                "content_style": koc.content_style,
            },
            ensure_ascii=False,
        )
        speaking_style_json = json.dumps(koc.speaking_style or {}, indent=2, ensure_ascii=False)
        # Pass a lightweight sales brain summary (only hooks and CTAs) to keep prompt size reasonable
        sales_brain_summary = {}
        if koc.sales_brain:
            sb = koc.sales_brain
            sales_brain_summary = {
                "buyer_pains": sb.get("buyer_pains", [])[:5],
                "hook_patterns": sb.get("hook_patterns", [])[:5],
                "cta_patterns": sb.get("cta_patterns", [])[:3],
                "banned_claims": sb.get("banned_claims", []),
                "safe_claim_guidelines": sb.get("safe_claim_guidelines", []),
            }
        sales_brain_json = json.dumps(sales_brain_summary, ensure_ascii=False)
        product_json = json.dumps(request.product.model_dump(), ensure_ascii=False)

        template = self.jinja_env.get_template("review_script.j2")
        prompt_text = template.render(
            koc_json=koc_json,
            speaking_style_json=speaking_style_json,
            sales_brain_json=sales_brain_json,
            product_json=product_json,
            duration_seconds=request.duration_seconds,
            platform=request.platform,
            script_goal=request.script_goal,
            hook_style=request.hook_style,
            cta_style=request.cta_style,
        )

        logger.info(
            "Generating script for KOC %s | platform=%s | goal=%s | duration=%ds",
            koc_id,
            request.platform,
            request.script_goal,
            request.duration_seconds,
        )

        try:
            script_dict = generate_json_with_retry(
                self.model,
                prompt_text,
                operation_name="Script generation",
                temperatures=(0.75, 0.25),
                max_output_tokens=(8192, 12000),
            )
        except GeminiJSONError as e:
            raise ScriptError(str(e)) from e

        try:
            script = ReviewScript.model_validate(script_dict)
        except Exception as e:
            logger.exception("ReviewScript Pydantic validation failed")
            raise ScriptError(f"Script schema validation failed: {e}") from e

        # Validate timing
        self._validate_timing(script, request.duration_seconds)

        # Persist to disk
        script_path = self._save_script_file(koc_id, script)
        logger.info("Script saved: %s", script_path)

        return script, script_path.name

    async def score_script(
        self,
        db: AsyncSession,
        koc_id: UUID,
        script: ReviewScript,
        product: ProductInfo,
    ) -> ScriptScoreReport:
        """
        Score a script using rule-based checks + Gemini judge.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ScriptError(f"KOC not found: {koc_id}")

        issues: list[str] = []
        suggestions: list[str] = []

        hook_score = self._score_hook(script, issues, suggestions)
        clarity_score = self._score_clarity(script, issues, suggestions)
        trust_score = self._score_trust(script, product, issues, suggestions)
        cta_score = self._score_cta(script, issues, suggestions)
        compliance_score = self._score_compliance(script, issues, suggestions)

        overall_score = int(
            hook_score * 0.25
            + clarity_score * 0.15
            + trust_score * 0.20
            + cta_score * 0.20
            + compliance_score * 0.20
        )

        return ScriptScoreReport(
            hook_score=hook_score,
            clarity_score=clarity_score,
            trust_score=trust_score,
            cta_score=cta_score,
            compliance_score=compliance_score,
            overall_score=overall_score,
            issues=issues,
            suggestions=suggestions,
        )

    async def regenerate_segment(
        self,
        db: AsyncSession,
        koc_id: UUID,
        script: ReviewScript,
        segment_index: int,
        instruction: str,
    ) -> ReviewScript:
        """
        Regenerate a single segment within a script.
        Preserves role and approximate timing.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ScriptError(f"KOC not found: {koc_id}")

        if segment_index < 0 or segment_index >= len(script.segments):
            raise ScriptError(
                f"Segment index {segment_index} out of range (0-{len(script.segments) - 1})."
            )

        target_segment = script.segments[segment_index]

        regen_prompt = (
            f"You are rewriting a single segment of a short-form affiliate video script.\n\n"
            f"KOC context:\n"
            f"- Name: {koc.name}\n"
            f"- Niche: {koc.main_niche}\n"
            f"- Speaking style tone: {(koc.speaking_style or {}).get('tone', 'friendly')}\n\n"
            f"Segment to rewrite:\n"
            f"- Role: {target_segment.role}\n"
            f"- Current text: {target_segment.text}\n"
            f"- Target duration: {target_segment.estimated_seconds}s\n\n"
            f"Instruction from user: {instruction}\n\n"
            f"Rules:\n"
            f"- Keep the same role: {target_segment.role}\n"
            f"- Keep duration close to {target_segment.estimated_seconds}s\n"
            f"- No fake proof, no guaranteed results\n"
            f"- Match KOC's speaking style\n\n"
            f"Return JSON only:\n"
            f'{{"text": "...", "estimated_seconds": {target_segment.estimated_seconds}, '
            f'"visual_hint": "...", "emotion": "..."}}'
        )

        try:
            response = self.model.generate_content(
                regen_prompt,
                generation_config=GenerationConfig(
                    temperature=0.8,
                    max_output_tokens=512,
                    response_mime_type="application/json",
                ),
            )
        except Exception as e:
            logger.exception("Gemini error during segment regeneration")
            raise ScriptError(f"Segment regeneration failed: {e}") from e

        try:
            regen_dict = json.loads(response.text.strip())
        except json.JSONDecodeError as e:
            raise ScriptError(f"Gemini returned invalid JSON for segment regen: {e}") from e

        # Build updated segments list
        updated_segments = []
        for seg in script.segments:
            if seg.index == target_segment.index:
                updated_segments.append(
                    seg.model_copy(
                        update={
                            "text": regen_dict.get("text", seg.text),
                            "estimated_seconds": regen_dict.get("estimated_seconds", seg.estimated_seconds),
                            "visual_hint": regen_dict.get("visual_hint", seg.visual_hint),
                            "emotion": regen_dict.get("emotion", seg.emotion),
                        }
                    )
                )
            else:
                updated_segments.append(seg)

        # Rebuild full_script
        full_script = " ".join(s.text for s in updated_segments)

        return script.model_copy(
            update={"segments": updated_segments, "full_script": full_script}
        )

    async def confirm_script(
        self,
        db: AsyncSession,
        koc_id: UUID,
        script_filename: str,
        score_report: ScriptScoreReport,
        script: ReviewScript | None = None,
    ) -> KOCProfile:
        """
        Confirm a script as the KOC's test review script.
        Updates phase_status["phase_5"] = "passed" if score threshold met.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ScriptError(f"KOC not found: {koc_id}")

        if score_report.overall_score < _SCORE_THRESHOLD_OVERALL:
            raise ScriptError(
                f"Script overall score too low: {score_report.overall_score} "
                f"(minimum: {_SCORE_THRESHOLD_OVERALL}). Improve the script before confirming."
            )
        if score_report.compliance_score < _SCORE_THRESHOLD_COMPLIANCE:
            raise ScriptError(
                f"Script compliance score too low: {score_report.compliance_score} "
                f"(minimum: {_SCORE_THRESHOLD_COMPLIANCE}). Fix compliance issues before confirming."
            )

        if script:
            script_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "scripts" / script_filename
            script_path.parent.mkdir(parents=True, exist_ok=True)
            with open(script_path, "w", encoding="utf-8") as f:
                json.dump(script.model_dump(), f, indent=2, ensure_ascii=False)
            logger.info("Saved confirmed script modifications to disk for KOC %s", koc_id)

        phase_status = dict(koc.phase_status or {})
        phase_status["phase_5"] = "passed"
        koc.phase_status = phase_status
        flag_modified(koc, "phase_status")

        asset_paths = dict(koc.asset_paths or {})
        asset_paths["test_review_script"] = f"data/kocs/{koc_id}/scripts/{script_filename}"
        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        await db.commit()
        await db.refresh(koc)

        logger.info("Phase 5 confirmed for KOC %s with script: %s", koc_id, script_filename)
        return koc

    def list_scripts(self, koc_id: UUID) -> list[dict]:
        """List all saved script files for a KOC."""
        script_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "scripts"
        if not script_dir.exists():
            return []
        files = []
        for f in sorted(script_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            files.append(
                {
                    "filename": f.name,
                    "size_bytes": f.stat().st_size,
                    "created_at": f.stat().st_mtime,
                }
            )
        return files

    def load_script(self, koc_id: UUID, filename: str) -> dict:
        """Load a script JSON file from disk."""
        # Prevent path traversal
        if ".." in filename or "/" in filename or "\\" in filename:
            raise ScriptError(f"Invalid filename: {filename}")
        script_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "scripts" / filename
        if not script_path.exists():
            raise ScriptError(f"Script file not found: {filename}")
        with open(script_path, encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _validate_timing(self, script: ReviewScript, target_seconds: int) -> None:
        actual = sum(seg.estimated_seconds for seg in script.segments)
        deviation = abs(actual - target_seconds)
        if deviation > _TIMING_TOLERANCE_SECONDS:
            raise ScriptValidationError(
                f"Script timing {actual:.1f}s deviates {deviation:.1f}s from target {target_seconds}s "
                f"(tolerance: {_TIMING_TOLERANCE_SECONDS}s)."
            )

    def _save_script_file(self, koc_id: UUID, script: ReviewScript) -> Path:
        script_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "scripts"
        script_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{int(time.time())}_review_script.json"
        output_path = script_dir / filename
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(script.model_dump(), f, indent=2, ensure_ascii=False)
        return output_path

    # --- Scoring helpers ---

    def _score_hook(
        self, script: ReviewScript, issues: list[str], suggestions: list[str]
    ) -> int:
        hook_segs = [s for s in script.segments if s.role == "hook"]
        if not hook_segs:
            issues.append("No hook segment found.")
            return 20
        hook_text = hook_segs[0].text
        score = 70
        if len(hook_text) > 15:
            score += 15
        if any(w in hook_text.lower() for w in ["bạn", "mình", "này", "có biết", "từng"]):
            score += 15
        else:
            suggestions.append("Hook nên dùng ngôn ngữ gần gũi, hướng vào 'bạn' hoặc 'mình'.")
        return min(score, 100)

    def _score_clarity(
        self, script: ReviewScript, issues: list[str], suggestions: list[str]
    ) -> int:
        all_text = script.full_script
        avg_seg_len = len(all_text) / max(len(script.segments), 1)
        score = 80
        if avg_seg_len > 200:
            issues.append("Segments trung bình quá dài — nên chia nhỏ hơn.")
            score -= 20
        elif avg_seg_len < 30:
            suggestions.append("Segments trung bình quá ngắn — có thể thêm chi tiết.")
            score -= 10
        return max(score, 0)

    def _score_trust(
        self, script: ReviewScript, product: ProductInfo, issues: list[str], suggestions: list[str]
    ) -> int:
        has_proof = any(s.role == "proof" for s in script.segments)
        has_evidence = bool(product.evidence)
        score = 70
        if has_proof and has_evidence:
            score = 95
        elif has_proof and not has_evidence:
            suggestions.append("Script có proof segment nhưng product không có evidence — cân nhắc thêm bằng chứng.")
            score = 65
        elif not has_proof:
            suggestions.append("Cân nhắc thêm proof segment để tăng trust.")
        if script.missing_evidence_warnings:
            issues.append(f"{len(script.missing_evidence_warnings)} missing evidence warnings detected.")
            score = max(score - 10 * len(script.missing_evidence_warnings), 30)
        return min(score, 100)

    def _score_cta(
        self, script: ReviewScript, issues: list[str], suggestions: list[str]
    ) -> int:
        cta_segs = [s for s in script.segments if s.role == "cta"]
        if not cta_segs:
            issues.append("No CTA segment found.")
            return 20
        cta_text = cta_segs[-1].text
        score = 75
        # Check for hard-sell patterns
        hard_sell = ["mua ngay", "order ngay", "chỉ còn", "hết hàng"]
        if any(p in cta_text.lower() for p in hard_sell):
            suggestions.append("CTA có vẻ quá thúc ép — cân nhắc dùng soft CTA để tăng trust.")
            score -= 10
        if len(cta_text) > 10:
            score += 15
        return min(score, 100)

    _UNSAFE_PHRASES = [
        "chữa khỏi", "điều trị", "hết bệnh", "100% hiệu quả", "cam kết",
        "chắc chắn giảm", "đảm bảo kết quả", "lãi chắc", "thu nhập đảm bảo",
        "hàng nghìn người", "triệu người", "best seller #1",
    ]

    def _score_compliance(
        self, script: ReviewScript, issues: list[str], suggestions: list[str]
    ) -> int:
        score = 100
        full_text_lower = script.full_script.lower()
        for phrase in self._UNSAFE_PHRASES:
            if phrase in full_text_lower:
                issues.append(f"Phát hiện claim nguy hiểm: '{phrase}'")
                score -= 15
        if script.compliance_notes:
            suggestions.append(
                f"Script tự ghi nhận {len(script.compliance_notes)} compliance notes — hãy review."
            )
        return max(score, 0)

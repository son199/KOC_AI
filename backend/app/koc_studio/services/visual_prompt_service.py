import logging
from jinja2 import Environment, FileSystemLoader
import google.generativeai as genai
from google.generativeai.types import GenerationConfig

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile

logger = logging.getLogger("visual_prompt_service")

MARKET_MAP = {
    "VN": "Vietnamese",
    "ID": "Indonesian",
    "TH": "Thai",
    "MY": "Malaysian",
    "SG": "Singaporean",
    "PH": "Filipino"
}

class VisualPromptService:
    def __init__(self):
        # Configure the Google GenerativeAI client using the API key
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.jinja_env = Environment(loader=FileSystemLoader("app/koc_studio/prompts"))

    async def generate_visual_prompt(self, koc: KOCProfile, temperature: float = 0.8, variation_hint: str = "") -> str:
        """
        Takes a KOCProfile ORM object, renders the Jinja2 visual template,
        and requests Gemini to generate a highly detailed prompt.
        """
        # 1. Render Jinja2 template
        template = self.jinja_env.get_template("visual_prompt.j2")
        meta_prompt = template.render(koc=koc, market_map=MARKET_MAP)

        if variation_hint:
            meta_prompt += f"\n\nVariation guideline: {variation_hint}"

        # 2. Call Gemini API
        logger.info(f"Sending prompt instruction to Gemini for KOC: {koc.id}")
        model = genai.GenerativeModel("gemini-2.5-flash")
        
        response = model.generate_content(
            contents=meta_prompt,
            generation_config=GenerationConfig(
                temperature=temperature,
                max_output_tokens=600
            )
        )

        prompt_text = response.text.strip()

        # 3. Clean and validate output
        # Strip code fences if Gemini accidentally wrapped it
        prompt_text = prompt_text.replace("```markdown", "").replace("```", "").strip()

        if len(prompt_text) < 5:
            raise ValueError(f"Gemini returned an excessively short prompt: '{prompt_text}'")

        logger.info(f"Successfully generated visual prompt: {prompt_text[:100]}...")
        return prompt_text

    async def generate_batch_prompts(self, koc: KOCProfile, count: int = 4) -> list[str]:
        """
        Generates batch of variations by adjusting temperature and guidelines.
        """
        prompts = []
        # Fallback list of variation guides
        variation_guides = [
            "focus closely on professional facial features, close-up shot",
            "full upper body portrait showing styling details in natural lighting",
            "showing KOC in an active workspace or lifestyle studio background",
            "professional color graded studio look, looking directly into the camera"
        ]

        temperatures = [0.7, 0.85, 0.95, 1.0]

        for i in range(count):
            guide = variation_guides[i % len(variation_guides)]
            temp = temperatures[i % len(temperatures)]
            try:
                prompt_text = await self.generate_visual_prompt(
                    koc=koc,
                    temperature=temp,
                    variation_hint=guide
                )
                prompts.append(prompt_text)
            except Exception as e:
                logger.error(f"Error generating visual variation #{i+1}: {e}")
                # Use a basic template-rendered fallback in case of API failure
                fallback = f"A photorealistic portrait of {koc.name}, {MARKET_MAP.get(koc.market, 'Southeast Asian')} virtual influencer, {koc.gender}, {koc.age_range} years old, specializing in {koc.main_niche}. High detail, social media background, variation {i+1}."
                prompts.append(fallback)
                
        return prompts

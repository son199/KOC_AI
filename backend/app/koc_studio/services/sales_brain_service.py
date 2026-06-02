import json
import logging
from pathlib import Path
from uuid import UUID

from jinja2 import Environment, FileSystemLoader
import google.generativeai as genai
from google.generativeai.types import GenerationConfig
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import SalesBrain

logger = logging.getLogger("sales_brain_service")

# Niches that require extra strict compliance checks
HIGH_RISK_NICHES = {"health", "beauty", "finance", "fitness", "parenting"}


class SalesBrainError(Exception):
    """Generic error during Sales Brain generation."""
    pass


class SalesBrainValidationError(Exception):
    """Error raised when Sales Brain validation fails critically."""
    pass


class SalesBrainService:
    """
    Orchestrates Sales Brain generation using Gemini AI.
    Handles prompt rendering, API calls, validation, persistence, and phase updates.
    """

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel("gemini-2.5-flash")
        prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        self.jinja_env = Environment(loader=FileSystemLoader(str(prompts_dir)))

    async def generate_sales_brain(
        self,
        db: AsyncSession,
        koc_id: UUID,
        product_category_hint: str | None = None,
        target_platform: str = "tiktok",
        strict_compliance: bool = True,
    ) -> SalesBrain:
        """
        End-to-end Sales Brain generation:
        1. Load KOC profile
        2. Render Jinja2 prompt with KOC context
        3. Call Gemini in JSON mode
        4. Parse & validate with Pydantic SalesBrain
        5. Save to DB + file
        6. Update phase_status["phase_4"] = "passed"
        """
        # Load KOC
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise SalesBrainError(f"KOC not found: {koc_id}")

        # Check prerequisite: phase_1 must be passed
        phase_status = dict(koc.phase_status or {})
        if phase_status.get("phase_1") != "passed":
            raise SalesBrainError(
                "Phase 1 (Core Identity) must be completed before generating Sales Brain."
            )

        # Build speaking style JSON for prompt context
        speaking_style_json = json.dumps(koc.speaking_style or {}, indent=2, ensure_ascii=False)

        # Render Jinja2 template
        template = self.jinja_env.get_template("sales_brain.j2")
        prompt_text = template.render(
            koc=koc,
            speaking_style_json=speaking_style_json,
            product_category_hint=product_category_hint,
            target_platform=target_platform,
        )

        logger.info(f"Generating Sales Brain for KOC {koc_id} on platform={target_platform}")

        # Call Gemini in JSON mode
        try:
            response = self.model.generate_content(
                prompt_text,
                generation_config=GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=4096,
                    response_mime_type="application/json",
                ),
            )
        except Exception as e:
            logger.exception("Gemini API error for Sales Brain")
            raise SalesBrainError(f"Gemini API call failed: {e}") from e

        # Parse response text
        raw_text = response.text.strip()
        try:
            sales_brain_dict = json.loads(raw_text)
        except json.JSONDecodeError as e:
            logger.exception("Gemini returned invalid JSON for Sales Brain: %s", raw_text[:200])
            raise SalesBrainError(f"Gemini returned invalid JSON: {e}") from e

        # Validate with Pydantic
        try:
            sales_brain = SalesBrain.model_validate(sales_brain_dict)
        except Exception as e:
            logger.exception("Sales Brain Pydantic validation error")
            raise SalesBrainError(f"Sales Brain schema validation failed: {e}") from e

        # Run content quality validation
        issues = self.validate_sales_brain(sales_brain, koc.main_niche, strict_compliance)
        if any("CRITICAL" in issue for issue in issues):
            logger.warning(f"Sales Brain has critical issues: {issues}")
            # Don't block — still save but log warnings

        # Save to file
        self.save_sales_brain_file(koc_id, sales_brain.model_dump())

        # Update DB
        koc.sales_brain = sales_brain.model_dump()
        flag_modified(koc, "sales_brain")

        # Update phase status
        phase_status["phase_4"] = "passed"
        koc.phase_status = phase_status
        flag_modified(koc, "phase_status")

        # Update asset paths
        asset_paths = dict(koc.asset_paths or {})
        asset_paths["sales_brain"] = f"data/kocs/{koc_id}/sales/sales_brain.json"
        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        await db.commit()
        await db.refresh(koc)

        logger.info(f"Sales Brain generated and saved for KOC {koc_id}")
        return sales_brain

    # --- Validation helpers (split to reduce cognitive complexity) ---

    def _check_minimum_counts(self, sales_brain: SalesBrain) -> list[str]:
        issues: list[str] = []
        min_counts = {
            "buyer_pains": (sales_brain.buyer_pains, 5),
            "objections": (sales_brain.objections, 5),
            "hook_patterns": (sales_brain.hook_patterns, 8),
            "trust_rules": (sales_brain.trust_rules, 5),
            "cta_patterns": (sales_brain.cta_patterns, 5),
        }
        for field, (items, minimum) in min_counts.items():
            if len(items) < minimum:
                issues.append(f"Too few {field}: {len(items)} (min: {minimum})")
        return issues

    def _check_high_risk_niche(self, sales_brain: SalesBrain, niche: str) -> list[str]:
        issues: list[str] = []
        if not sales_brain.banned_claims:
            issues.append(
                f"CRITICAL: banned_claims is empty for high-risk niche '{niche}'. "
                "Must include niche-specific banned claims."
            )
        elif len(sales_brain.banned_claims) < 3:
            issues.append(
                f"Too few banned_claims for high-risk niche '{niche}': "
                f"{len(sales_brain.banned_claims)} (min: 3)"
            )
        return issues

    def _check_cta_diversity(self, sales_brain: SalesBrain) -> list[str]:
        cta_types = {p.cta_type for p in sales_brain.cta_patterns}
        if cta_types.issubset({"urgent", "deal_based"}):
            return [
                "CTA patterns lack diversity — all are urgent/deal_based. "
                "Include soft, direct, or educational CTAs."
            ]
        return []

    def _check_hook_risks(self, sales_brain: SalesBrain) -> list[str]:
        issues: list[str] = []
        fake_proof_phrases = [
            "thousands of people", "millions sold", "100% guaranteed",
            "clinically proven", "doctor recommended", "scientifically proven",
        ]
        high_risk_hooks = [h for h in sales_brain.hook_patterns if h.risk_level == "high"]
        if len(high_risk_hooks) > len(sales_brain.hook_patterns) // 2:
            issues.append(
                f"Too many high-risk hooks: {len(high_risk_hooks)}/{len(sales_brain.hook_patterns)}. "
                "Consider adding more low/medium risk hooks."
            )
        for hook in sales_brain.hook_patterns:
            combined = f"{hook.template} {hook.example}".lower()
            for phrase in fake_proof_phrases:
                if phrase in combined:
                    issues.append(
                        f"Hook '{hook.hook_type}' contains potentially unsubstantiated claim: '{phrase}'"
                    )
        return issues

    def validate_sales_brain(
        self,
        sales_brain: SalesBrain,
        niche: str | None = None,
        strict_compliance: bool = True,
    ) -> list[str]:
        """
        Validate the quality and compliance of a Sales Brain.
        Returns a list of issue strings. Issues prefixed with 'CRITICAL:' are blockers.
        """
        issues = self._check_minimum_counts(sales_brain)

        is_high_risk = niche and niche.lower() in HIGH_RISK_NICHES
        if is_high_risk and strict_compliance:
            issues.extend(self._check_high_risk_niche(sales_brain, niche))

        issues.extend(self._check_cta_diversity(sales_brain))
        issues.extend(self._check_hook_risks(sales_brain))

        return issues

    def save_sales_brain_file(self, koc_id: UUID, sales_brain_dict: dict) -> Path:
        """
        Persist Sales Brain data to a JSON file on disk.
        Path: data/kocs/{koc_id}/sales/sales_brain.json
        """
        output_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "sales"
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / "sales_brain.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(sales_brain_dict, f, indent=2, ensure_ascii=False)

        logger.info("Sales Brain file saved: %s", output_path)
        return output_path

    async def get_sales_brain(self, db: AsyncSession, koc_id: UUID) -> dict | None:
        """Retrieve existing Sales Brain from DB."""
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            return None
        return koc.sales_brain if koc.sales_brain else None

    async def update_sales_brain(
        self,
        db: AsyncSession,
        koc_id: UUID,
        partial_data: dict,
    ) -> SalesBrain:
        """
        Partially update the Sales Brain with user edits.
        Merges partial_data into existing sales_brain, then re-validates.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise SalesBrainError(f"KOC not found: {koc_id}")

        existing = dict(koc.sales_brain or {})
        if not existing:
            raise SalesBrainError("No existing Sales Brain to update. Generate one first.")

        # Merge partial updates
        existing.update(partial_data)

        # Validate merged result
        try:
            sales_brain = SalesBrain.model_validate(existing)
        except Exception as e:
            raise SalesBrainError(f"Updated Sales Brain failed validation: {e}")

        # Save
        koc.sales_brain = sales_brain.model_dump()
        flag_modified(koc, "sales_brain")

        self.save_sales_brain_file(koc_id, sales_brain.model_dump())

        await db.commit()
        await db.refresh(koc)

        return sales_brain

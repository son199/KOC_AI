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
    ClaimRisk,
    ComplianceReport,
    ProductInfo,
    ReviewScript,
    RunComplianceRequest,
    RewriteUnsafeScriptRequest,
)
from app.koc_studio.services.gemini_json import GeminiJSONError, generate_json_with_retry

logger = logging.getLogger("compliance_service")

# Rule-based quick scanner — catches the most obvious violations before calling Gemini
_BLOCKED_PHRASES = [
    "chữa khỏi hoàn toàn",
    "cam kết trị khỏi",
    "100% hết bệnh",
    "cam kết thu nhập",
    "lãi chắc chắn",
    "không thể thua lỗ",
    "đảm bảo không rủi ro",
    "guaranteed results",
    "100% cure",
    "no side effects guaranteed",
]

_HIGH_RISK_PHRASES = [
    "chữa khỏi",
    "trị được",
    "hết bệnh",
    "triệu đơn",
    "hàng triệu người",
    "tăng thu nhập x",
    "giảm cân trong",
    "trắng da trong",
    "hết mụn trong",
    "clinically proven",
    "doctor recommended",
    "scientifically proven",
    "100% hiệu quả",
    "cam kết kết quả",
]

_MEDIUM_RISK_PHRASES = [
    "chỉ còn",
    "sắp hết hàng",
    "giá hôm nay thôi",
    "flash sale",
    "đặt ngay kẻo hết",
    "số lượng có hạn",
    "best seller số 1",
    "dẫn đầu thị trường",
]


class ComplianceError(Exception):
    """Generic compliance service error."""
    pass


class ComplianceService:
    """
    Compliance Guard — Phase 6.
    Combines rule-based pre-scan with Gemini AI deep analysis.
    """

    def __init__(self) -> None:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel("gemini-2.5-flash")
        prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        self.jinja_env = Environment(loader=FileSystemLoader(str(prompts_dir)))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run_compliance_check(
        self,
        db: AsyncSession,
        koc_id: UUID,
        request: RunComplianceRequest,
    ) -> ComplianceReport:
        """
        Full compliance check:
        1. Rule-based pre-scan (instant, catches obvious blockers).
        2. Gemini AI deep analysis.
        3. Merge results and return ComplianceReport.
        4. Save report to disk.
        5. Update KOC phase_status["phase_6"] if passed.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ComplianceError(f"KOC not found: {koc_id}")

        # Rule-based pre-scan
        pre_scan_risks = self._rule_based_scan(request.script, request.strict_mode)

        # Gemini AI analysis
        ai_report = self._gemini_analysis(koc, request)

        # Merge: keep all unique claim_risks, combining pre-scan + AI
        all_claims = list(ai_report.claim_risks)
        ai_texts = {r.claim_text for r in ai_report.claim_risks}
        for risk in pre_scan_risks:
            if risk.claim_text not in ai_texts:
                all_claims.append(risk)

        # Platform rules
        platform_warnings = list(ai_report.platform_warnings)
        platform_warnings.extend(self._platform_specific_warnings(request.script, request.platform))

        # Recalculate overall risk
        risk_levels = [r.risk_level for r in all_claims]
        if "blocked" in risk_levels:
            overall_risk = "blocked"
        elif "high" in risk_levels:
            overall_risk = "high"
        elif "medium" in risk_levels:
            overall_risk = "medium"
        else:
            overall_risk = "low"

        passed = overall_risk in ("low", "medium")

        report = ComplianceReport(
            passed=passed,
            overall_risk=overall_risk,
            claim_risks=all_claims,
            platform_warnings=platform_warnings,
            fake_proof_warnings=ai_report.fake_proof_warnings,
            missing_evidence_warnings=ai_report.missing_evidence_warnings,
            required_rewrites=[r.claim_text for r in all_claims if r.risk_level in ("high", "blocked")],
            safe_script=None,
        )

        # Save report file
        self._save_report(koc_id, report)

        # Update KOC phase_status if passed
        if passed:
            phase_status = dict(koc.phase_status or {})
            phase_status["phase_6"] = "passed"
            koc.phase_status = phase_status
            flag_modified(koc, "phase_status")

            # Update the verified script file on disk
            asset_paths = dict(koc.asset_paths or {})
            script_path_str = asset_paths.get("test_review_script")
            if script_path_str:
                try:
                    rel_path = script_path_str.replace("data/kocs/", "")
                    full_script_path = Path(settings.STORAGE_BASE_PATH) / rel_path
                    full_script_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(full_script_path, "w", encoding="utf-8") as f:
                        json.dump(request.script.model_dump(), f, indent=2, ensure_ascii=False)
                    logger.info("Saved compliance-passed script to %s", full_script_path)
                except Exception as e:
                    logger.warning("Failed to save compliant script to disk: %s", e)

            await db.commit()
            await db.refresh(koc)
            logger.info("Phase 6 passed for KOC %s", koc_id)

        return report

    async def rewrite_unsafe_script(
        self,
        db: AsyncSession,
        koc_id: UUID,
        request: RewriteUnsafeScriptRequest,
    ) -> ReviewScript:
        """
        Use Gemini to rewrite segments that contain required_rewrites.
        Only rewrites segments containing flagged phrases.
        Returns a new ReviewScript with safe_script populated.
        """
        koc = await db.get(KOCProfile, koc_id)
        if not koc:
            raise ComplianceError(f"KOC not found: {koc_id}")

        if not request.compliance_report.required_rewrites:
            return request.script

        required_rewrites = request.compliance_report.required_rewrites
        claim_risk_map = {
            r.claim_text: r.suggested_rewrite
            for r in request.compliance_report.claim_risks
            if r.suggested_rewrite
        }

        updated_segments = []
        for seg in request.script.segments:
            seg_text_lower = seg.text.lower()
            needs_rewrite = any(phrase.lower() in seg_text_lower for phrase in required_rewrites)
            if needs_rewrite:
                rewritten = self._rewrite_segment(
                    koc,
                    seg,
                    required_rewrites,
                    claim_risk_map,
                    request.preserve_timing,
                )
                updated_segments.append(rewritten)
            else:
                updated_segments.append(seg)

        full_script = " ".join(s.text for s in updated_segments)
        return request.script.model_copy(
            update={"segments": updated_segments, "full_script": full_script}
        )

    def load_latest_report(self, koc_id: UUID) -> dict | None:
        """Load the most recently saved compliance report for a KOC."""
        report_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "compliance"
        if not report_dir.exists():
            return None
        reports = sorted(
            report_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not reports:
            return None
        with open(reports[0], encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _rule_based_scan(self, script: ReviewScript, strict_mode: bool) -> list[ClaimRisk]:
        """Fast phrase-matching scan on the full script text."""
        risks: list[ClaimRisk] = []
        full_text_lower = script.full_script.lower()

        for phrase in _BLOCKED_PHRASES:
            if phrase in full_text_lower:
                risks.append(
                    ClaimRisk(
                        claim_text=phrase,
                        risk_level="blocked",
                        reason=f"Blocked phrase detected: '{phrase}'",
                        suggested_rewrite=None,
                    )
                )

        for phrase in _HIGH_RISK_PHRASES:
            if phrase in full_text_lower:
                risks.append(
                    ClaimRisk(
                        claim_text=phrase,
                        risk_level="high",
                        reason=f"High-risk claim: '{phrase}' — requires evidence or must be removed.",
                        suggested_rewrite=None,
                    )
                )

        medium_level = "high" if strict_mode else "medium"
        for phrase in _MEDIUM_RISK_PHRASES:
            if phrase in full_text_lower:
                risks.append(
                    ClaimRisk(
                        claim_text=phrase,
                        risk_level=medium_level,
                        reason=f"Potential false urgency or unverified claim: '{phrase}'",
                        suggested_rewrite=None,
                    )
                )

        return risks

    def _platform_specific_warnings(self, script: ReviewScript, platform: str) -> list[str]:
        warnings: list[str] = []
        full_text_lower = script.full_script.lower()

        if platform == "tiktok":
            first_seg = script.segments[0] if script.segments else None
            if first_seg and any(w in first_seg.text.lower() for w in ["mua ngay", "nhấn link"]):
                warnings.append(
                    "TikTok: Hard-sell CTAs in the first segment may reduce reach. "
                    "Consider softer opening."
                )

        if platform == "shopee":
            if "shopee" not in full_text_lower and "link" not in full_text_lower:
                warnings.append(
                    "Shopee: Script does not mention the Shopee platform or link. "
                    "Consider adding explicit Shopee product reference."
                )

        return warnings

    def _gemini_analysis(
        self,
        koc: KOCProfile,
        request: RunComplianceRequest,
    ) -> ComplianceReport:
        """Run the Gemini compliance check prompt."""
        koc_json = json.dumps(
            {
                "name": koc.name,
                "market": koc.market,
                "main_niche": koc.main_niche,
                "expertise_level": koc.expertise_level,
            },
            ensure_ascii=False,
        )
        banned_claims_json = json.dumps(
            (koc.sales_brain or {}).get("banned_claims", []),
            ensure_ascii=False,
        )
        product_json = json.dumps(request.product.model_dump(), ensure_ascii=False)
        script_json = json.dumps(request.script.model_dump(), ensure_ascii=False)

        template = self.jinja_env.get_template("compliance_check.j2")
        prompt_text = template.render(
            koc_json=koc_json,
            banned_claims_json=banned_claims_json,
            product_json=product_json,
            script_json=script_json,
            platform=request.platform,
            strict_mode=str(request.strict_mode).lower(),
        )

        try:
            report_dict = generate_json_with_retry(
                model=self.model,
                prompt_text=prompt_text,
                operation_name="compliance_check",
                temperatures=(0.3, 0.1),
                max_output_tokens=(4096, 8192),
            )
        except Exception as e:
            raise ComplianceError(f"Gemini compliance check failed: {e}") from e

        try:
            return ComplianceReport.model_validate(report_dict)
        except Exception as e:
            logger.exception("ComplianceReport Pydantic validation failed")
            raise ComplianceError(f"Compliance schema validation failed: {e}") from e

    def _rewrite_segment(
        self,
        koc: KOCProfile,
        segment,
        required_rewrites: list[str],
        claim_risk_map: dict[str, str | None],
        preserve_timing: bool,
    ):
        """Ask Gemini to rewrite a single unsafe segment."""
        seg_text_lower = segment.text.lower()
        suggestions = "\n".join(
            f"- '{k}' → '{v}'" for k, v in claim_risk_map.items()
            if k.lower() in seg_text_lower and v
        )
        timing_note = (
            f"Keep estimated_seconds close to {segment.estimated_seconds}s."
            if preserve_timing
            else "Timing adjustment allowed."
        )
        unsafe_list = [r for r in required_rewrites if r.lower() in seg_text_lower]
        prompt = (
            f"Rewrite this script segment to remove unsafe claims.\n\n"
            f"Current text: {segment.text}\n"
            f"Role: {segment.role}\n"
            f"Unsafe phrases to remove/replace:\n"
            f"{chr(10).join(f'- {r}' for r in unsafe_list)}\n"
            f"Suggested rewrites:\n{suggestions or '(none provided)'}\n\n"
            f"Rules:\n"
            f"- Remove or soften all unsafe claims\n"
            f"- NEVER use absolute, guaranteed, or aggressive claim words (like: 'chữa khỏi', 'trị được', 'đặc trị', 'tận gốc', 'dứt điểm', 'cam kết', '100% hết', 'trắng da cấp tốc', 'cam kết thu nhập', 'giá hôm nay thôi').\n"
            f"- ALWAYS use soft, subjective, or support-oriented phrasing (e.g., use 'hỗ trợ cải thiện', 'giúp làm dịu', 'dưỡng sáng tự nhiên', 'nhiều người dùng đánh giá tích cực' instead of absolute claims).\n"
            f"- Keep the same role and message intent\n"
            f"- Match KOC voice: {koc.name}, {koc.main_niche} niche\n"
            f"- {timing_note}\n\n"
            f"Return JSON only: "
            f'{{ "text": "...", "estimated_seconds": {segment.estimated_seconds}, '
            f'"visual_hint": "{segment.visual_hint}", "emotion": "{segment.emotion}" }}'
        )
        try:
            regen_dict = generate_json_with_retry(
                model=self.model,
                prompt_text=prompt,
                operation_name="segment_rewrite",
                temperatures=(0.5, 0.2),
                max_output_tokens=(512, 1024),
            )
            return segment.model_copy(
                update={
                    "text": regen_dict.get("text", segment.text),
                    "estimated_seconds": regen_dict.get("estimated_seconds", segment.estimated_seconds),
                    "visual_hint": regen_dict.get("visual_hint", segment.visual_hint),
                    "emotion": regen_dict.get("emotion", segment.emotion),
                }
            )
        except Exception:
            logger.exception("Gemini error during segment rewrite — keeping original")
            return segment

    def _save_report(self, koc_id: UUID, report: ComplianceReport) -> Path:
        report_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "compliance"
        report_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{int(time.time())}_compliance_report.json"
        output_path = report_dir / filename
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report.model_dump(), f, indent=2, ensure_ascii=False)
        logger.info("Compliance report saved: %s", output_path)
        return output_path

from enum import Enum
from uuid import UUID
from datetime import datetime
from typing import Any, List, Optional, Dict, Literal
from pydantic import BaseModel, Field, model_validator, ConfigDict

class MarketEnum(str, Enum):
    VN = "VN"
    ID = "ID"
    TH = "TH"
    MY = "MY"
    SG = "SG"
    PH = "PH"

class GenderEnum(str, Enum):
    male = "male"
    female = "female"
    non_binary = "non_binary"

class AgeRangeEnum(str, Enum):
    age_18_24 = "18-24"
    age_25_34 = "25-34"
    age_35_44 = "35-44"
    age_45_plus = "45+"

class NicheEnum(str, Enum):
    beauty = "beauty"
    tech = "tech"
    fashion = "fashion"
    health = "health"
    food = "food"
    travel = "travel"
    finance = "finance"
    parenting = "parenting"
    fitness = "fitness"

class ExpertiseLevelEnum(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    expert = "expert"

class ContentStyleEnum(str, Enum):
    review = "review"
    tutorial = "tutorial"
    lifestyle = "lifestyle"
    unboxing = "unboxing"
    storytelling = "storytelling"

class KOCProfileCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    market: MarketEnum
    gender: GenderEnum
    age_range: AgeRangeEnum
    main_niche: NicheEnum
    audience: List[str] = Field(..., min_length=1, max_length=10)
    personality: List[str] = Field(..., min_length=1, max_length=8)
    expertise_level: ExpertiseLevelEnum = ExpertiseLevelEnum.intermediate
    content_style: ContentStyleEnum

    @model_validator(mode="after")
    def validate_lists(self) -> 'KOCProfileCreate':
        if not self.audience:
            raise ValueError("Audience list must not be empty.")
        if not self.personality:
            raise ValueError("Personality list must not be empty.")
        return self

class KOCProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    market: Optional[MarketEnum] = None
    gender: Optional[GenderEnum] = None
    age_range: Optional[AgeRangeEnum] = None
    main_niche: Optional[NicheEnum] = None
    audience: Optional[List[str]] = Field(None, min_length=1, max_length=10)
    personality: Optional[List[str]] = Field(None, min_length=1, max_length=8)
    expertise_level: Optional[ExpertiseLevelEnum] = None
    content_style: Optional[ContentStyleEnum] = None

    @model_validator(mode="after")
    def validate_lists_update(self) -> 'KOCProfileUpdate':
        if self.audience is not None and not self.audience:
            raise ValueError("Audience list must not be empty if provided.")
        if self.personality is not None and not self.personality:
            raise ValueError("Personality list must not be empty if provided.")
        return self

class KOCProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    market: MarketEnum
    gender: GenderEnum
    age_range: AgeRangeEnum
    main_niche: NicheEnum
    audience: List[str]
    personality: List[str]
    expertise_level: ExpertiseLevelEnum
    content_style: ContentStyleEnum
    phase_status: Dict[str, str]
    asset_paths: Dict[str, Any]
    voice_config: Dict[str, bool | str | int | float | dict | list | None]
    speaking_style: Dict[str, bool | str | list | dict | None]
    sales_brain: Optional[Dict] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[dict] = None
    error: Optional[str] = None

class ReadinessCheckResponse(BaseModel):
    koc_id: UUID
    ready: bool
    missing_items: List[str]
    phase_status: Dict[str, str]
    status: str

class GenerateVisualRequest(BaseModel):
    count: int = Field(default=4, ge=1, le=8)
    style_hint: Optional[str] = None

class GenerateVisualResponse(BaseModel):
    task_id: str
    koc_id: UUID
    message: str
    estimated_time_seconds: int

class SelectMainVisualRequest(BaseModel):
    selected_filename: str

# --- Phase 2 Visual Identity Sub-phases Schemas ---

class FaceConsistencyResult(BaseModel):
    filename: str
    score: float
    status: Literal["pass", "warning", "fail"]
    message: str

class VisualIdentityPack(BaseModel):
    koc_id: UUID
    face_reference: str             # path to face_reference.png
    character_seed_prompt: str      # nội dung của character_seed_prompt.txt
    negative_prompt: str            # nội dung negative prompt
    body_references: Dict           # {"full_body": path, "waist_up": path, "close_up": path}
    angle_pack: Dict                # {"front": path, "3q_left": path, ...}
    expression_sheet: Dict          # {"neutral": path, "smile": path, ...}
    consistency_report: Dict        # output của check_consistency_batch
    overall_consistency_score: float
    pack_status: Literal["incomplete", "passed", "failed"]
    created_at: datetime
    version: str = "1.0.0"

class GenerateFaceAnchorRequest(BaseModel):
    count: int = Field(default=8, ge=4, le=12)

class ConfirmFaceAnchorRequest(BaseModel):
    selected_filename: str          # e.g. "face_candidate_3_crop.png"
    face_description: str           # user mô tả thêm hoặc AI auto-extract

class GenerateBodyReferenceRequest(BaseModel):
    regenerate_shots: List[str] = []  # để trống = gen hết, có value = chỉ gen lại shots đó

class GenerateAnglePackRequest(BaseModel):
    angles: List[str] = []  # để trống = gen hết 6 góc

class GenerateExpressionSheetRequest(BaseModel):
    expressions: List[str] = []    # để trống = gen hết 4 expression

class ConsistencyCheckRequest(BaseModel):
    check_all: bool = True          # check toàn bộ assets phase 2

class BuildVisualPackRequest(BaseModel):
    force_rebuild: bool = False

class Phase2StatusResponse(BaseModel):
    koc_id: UUID
    phase_2a: str   # "not_started" | "in_progress" | "passed" | "failed"
    phase_2b: str
    phase_2c: str
    phase_2d: str
    phase_2e: str
    overall: str
    missing_items: List[str]
    consistency_score: float

# --- Character DNA Schemas ---

class HairFingerprint(BaseModel):
    color: str = ""
    length: str = ""
    style: str = ""
    texture: str = ""
    parting: str = ""
    highlights: str = "none"
    prompt_descriptor: str = ""

class SkinTone(BaseModel):
    hex: str = "#C8A882"
    r: Optional[int] = None
    g: Optional[int] = None
    b: Optional[int] = None
    description: str = "warm beige"
    method: str = "default"

class CharacterDNASummary(BaseModel):
    koc_id: str
    version: str
    embedding_status: str               # "extracted" | "no_face_detected" | "error"
    face_embedding_dim: Optional[int] = None
    skin_tone: Optional[SkinTone] = None
    hair: Optional[HairFingerprint] = None
    face_reference_path: str = ""
    dna_ready: bool = False

class FaceLockResult(BaseModel):
    image: str
    similarity_before: float
    similarity_after: float
    face_lock_applied: bool
    status: str   # "pass" | "locked" | "lock_partial" | "lock_failed" | "skipped" | "no_face" | "error"
    reason: Optional[str] = None

class FaceLockBatchReport(BaseModel):
    koc_id: str
    total_images: int
    passed: int
    locked: int
    failed: int
    results: List[FaceLockResult]
    avg_similarity_before: float
    avg_similarity_after: float

# --- Phase 3 Voice Identity Schemas ---

# --- Phase 3 Voice Identity Schemas ---

class VoiceGenderEnum(str, Enum):
    male = "male"
    female = "female"
    neutral = "neutral"

class VoiceToneEnum(str, Enum):
    warm = "warm"
    energetic = "energetic"
    calm = "calm"
    expert = "expert"
    friendly = "friendly"
    luxury = "luxury"
    youthful = "youthful"

class SpeakingPaceEnum(str, Enum):
    slow = "slow"
    medium = "medium"
    medium_fast = "medium_fast"
    fast = "fast"

class BreathPausePatternEnum(str, Enum):
    minimal = "minimal"
    light = "light"
    medium = "medium"
    natural = "natural"
    expressive = "expressive"

class VoiceConfigRequest(BaseModel):
    voice_id: str = Field(..., min_length=1, description="OmniVoice voice ID")
    voice_name: str = Field(..., description="Tên hiển thị của voice")
    gender: VoiceGenderEnum
    age_tone: Literal["teen", "young_adult", "adult", "mature"] = "young_adult"
    tone: VoiceToneEnum
    speed: float = Field(default=1.0, ge=0.75, le=1.25)
    pitch: int = Field(default=0, ge=-5, le=5)
    emotion: str = Field(default="friendly")
    stability: float = Field(default=0.75, ge=0.0, le=1.0)
    similarity_boost: float = Field(default=0.80, ge=0.0, le=1.0)
    style: float = Field(default=0.30, ge=0.0, le=1.0)
    use_speaker_boost: bool = True

class FillerProfile(BaseModel):
    filler_words: list[str] = Field(default_factory=list, description="Filler words đặc trưng của KOC")
    breath_pause_pattern: BreathPausePatternEnum = BreathPausePatternEnum.medium
    sentence_ending_style: Literal["rising", "falling", "neutral"] = "neutral"
    laugh_style: Literal["none", "subtle", "natural", "expressive"] = "subtle"

class SpeakingStyleRequest(BaseModel):
    tone: str = Field(..., description="VD: friendly_expert, energetic_friend, calm_advisor")
    pace: SpeakingPaceEnum
    sentence_style: Literal["short_clear", "conversational", "emotional", "educational", "story_driven"]
    use_slang: bool = False
    cta_style: Literal["soft_direct", "urgent_clear", "friendly_invite", "expert_recommendation"]
    trust_style: Literal["honest_review", "personal_experience", "evidence_based", "comparison_based"]
    do_say: list[str] = Field(default_factory=list, max_length=10)
    do_not_say: list[str] = Field(default_factory=list, max_length=10)
    sample_lines: list[str] = Field(default_factory=list, max_length=5)
    filler_profile: FillerProfile = Field(default_factory=FillerProfile)

class GenerateVoiceSampleRequest(BaseModel):
    voice_config: VoiceConfigRequest
    speaking_style: Optional[SpeakingStyleRequest] = None
    sample_script: Optional[str] = Field(None, max_length=500, description="Override script. None = tự sinh.")

class AutoGenerateSpeakingStyleRequest(BaseModel):
    product_category_hint: Optional[str] = None

class ConfirmVoiceRequest(BaseModel):
    selected_sample_filename: str
    voice_config: VoiceConfigRequest
    speaking_style: SpeakingStyleRequest

class VoicePreset(BaseModel):
    id: str
    name: str
    description: str
    gender: VoiceGenderEnum
    tone: VoiceToneEnum
    age_tone: str
    suitable_niches: list[str]
    default_speed: float
    default_pitch: int
    default_emotion: str
    default_stability: float
    preview_text: str

class VoiceAssetResponse(BaseModel):
    filename: str
    url: str
    size_bytes: int
    duration_seconds: Optional[float]
    created_at: datetime

class GenerateVoiceSampleResponse(BaseModel):
    task_id: str
    koc_id: UUID
    message: str
    estimated_time_seconds: int = 60

class Phase3StatusResponse(BaseModel):
    koc_id: UUID
    speaking_style_generated: bool
    samples_count: int
    sample_confirmed: bool
    phase_3: str   # "not_started" | "in_progress" | "passed"
    voice_config: Optional[dict]
    missing_items: list[str]

# --- Phase 4 Sales Brain Schemas ---

class BuyerPain(BaseModel):
    pain: str
    intensity: Literal["low", "medium", "high"]
    emotional_trigger: str
    content_angle: str

class BuyerObjection(BaseModel):
    objection: str
    response_strategy: str
    safe_phrase: str

class HookPattern(BaseModel):
    hook_type: Literal[
        "pain_first",
        "curiosity_gap",
        "mistake_warning",
        "before_after_soft",
        "myth_busting",
        "social_context",
        "problem_solution"
    ]
    template: str
    example: str
    risk_level: Literal["low", "medium", "high"]

class TrustRule(BaseModel):
    trust_type: Literal[
        "honest_limitation",
        "personal_experience",
        "use_case_fit",
        "comparison",
        "evidence_reference",
        "expectation_setting"
    ]
    rule: str
    example_phrase: str

class CTAPattern(BaseModel):
    cta_type: Literal["soft", "direct", "urgent", "educational", "deal_based"]
    template: str
    when_to_use: str
    avoid_when: str

class SalesBrain(BaseModel):
    niche: str
    target_audience: List[str]
    buyer_pains: List[BuyerPain]
    objections: List[BuyerObjection]
    hook_patterns: List[HookPattern]
    trust_rules: List[TrustRule]
    cta_patterns: List[CTAPattern]
    banned_claims: List[str]
    safe_claim_guidelines: List[str]

class GenerateSalesBrainRequest(BaseModel):
    product_category_hint: Optional[str] = None
    target_platform: Literal["tiktok", "shopee", "youtube_shorts", "reels"] = "tiktok"
    strict_compliance: bool = True

class GenerateSalesBrainResponse(BaseModel):
    koc_id: UUID
    sales_brain: Optional[SalesBrain] = None
    status: str

class SalesBrainValidationResponse(BaseModel):
    valid: bool
    issues: List[str]
    risk_level: Literal["low", "medium", "high"]


# ---------------------------------------------------------------------------
# PHASE 5 — Script Engine
# ---------------------------------------------------------------------------

class ProductEvidence(BaseModel):
    source_type: Literal["user_input", "product_page", "review", "image", "manual_note"]
    text: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ProductInfo(BaseModel):
    product_name: str
    product_category: str
    product_url: Optional[str] = None
    price_text: Optional[str] = None
    key_features: List[str] = []
    target_customer: List[str] = []
    pain_points: List[str] = []
    objections: List[str] = []
    evidence: List[ProductEvidence] = []
    user_notes: Optional[str] = None


class GenerateScriptRequest(BaseModel):
    product: ProductInfo
    duration_seconds: int = Field(default=45, ge=15, le=90)
    platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
    script_goal: Literal["click", "add_to_cart", "trust", "educate", "conversion"] = "click"
    hook_style: Optional[str] = None
    cta_style: Optional[str] = None
    strict_compliance: bool = True


class ScriptSegment(BaseModel):
    index: int
    role: Literal["hook", "problem", "solution", "proof", "demo", "objection", "cta"]
    text: str
    estimated_seconds: float
    visual_hint: str
    emotion: str


class ReviewScript(BaseModel):
    title: str
    total_estimated_seconds: float
    segments: List[ScriptSegment]
    full_script: str
    hook: str
    cta: str
    compliance_notes: List[str]
    missing_evidence_warnings: List[str]


class ScriptScoreReport(BaseModel):
    hook_score: int = Field(ge=0, le=100)
    clarity_score: int = Field(ge=0, le=100)
    trust_score: int = Field(ge=0, le=100)
    cta_score: int = Field(ge=0, le=100)
    compliance_score: int = Field(ge=0, le=100)
    overall_score: int = Field(ge=0, le=100)
    issues: List[str]
    suggestions: List[str]


class ConfirmScriptRequest(BaseModel):
    script_filename: str


class RegenerateSegmentRequest(BaseModel):
    instruction: str


class GenerateScriptResponse(BaseModel):
    script: ReviewScript
    filename: str


# ---------------------------------------------------------------------------
# PHASE 6 — Compliance Guard
# ---------------------------------------------------------------------------

class ClaimRisk(BaseModel):
    claim_text: str
    risk_level: Literal["low", "medium", "high", "blocked"]
    reason: str
    suggested_rewrite: Optional[str] = None


class ComplianceReport(BaseModel):
    passed: bool
    overall_risk: Literal["low", "medium", "high", "blocked"]
    claim_risks: List[ClaimRisk]
    platform_warnings: List[str]
    fake_proof_warnings: List[str]
    missing_evidence_warnings: List[str]
    required_rewrites: List[str]
    safe_script: Optional["ReviewScript"] = None


class RunComplianceRequest(BaseModel):
    script: ReviewScript
    product: ProductInfo
    platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
    strict_mode: bool = True


class RewriteUnsafeScriptRequest(BaseModel):
    script: ReviewScript
    compliance_report: ComplianceReport
    preserve_timing: bool = True


# ---------------------------------------------------------------------------
# PHASE 6 — Compliance confirm
# ---------------------------------------------------------------------------

class ConfirmComplianceRequest(BaseModel):
    report_filename: str
    safe_script_filename: Optional[str] = None


# ---------------------------------------------------------------------------
# PHASE 7 — KOC Test Video
# ---------------------------------------------------------------------------

class CaptionSegment(BaseModel):
    index: int
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str

    @model_validator(mode="after")
    def validate_timing(self) -> "CaptionSegment":
        if self.end <= self.start:
            raise ValueError(f"end ({self.end}) must be > start ({self.start})")
        return self


class TestVideoManifest(BaseModel):
    koc_id: UUID
    portrait_path: str
    voice_audio_path: str
    script_path: str
    caption_path: str
    output_video_path: str
    duration_seconds: float
    resolution: str = "1080x1920"
    aspect_ratio: str = "9:16"
    created_at: datetime


class GenerateTestVideoRequest(BaseModel):
    script_text: Optional[str] = None
    use_confirmed_script: bool = True
    background_style: Literal["studio", "lifestyle", "gradient", "clean_product"] = "studio"
    caption_style: Literal["tiktok", "minimal", "bold", "clean"] = "tiktok"
    duration_limit_seconds: int = Field(default=45, ge=15, le=90)


class GenerateTestVideoResponse(BaseModel):
    task_id: str
    koc_id: UUID
    message: str
    estimated_time_seconds: int


class ConfirmTestVideoRequest(BaseModel):
    accepted: bool
    note: Optional[str] = None


# ── Phase 8 — KOC Package Export ──────────────────────────────────────────────

class KOCPackage(BaseModel):
    koc_id: UUID
    name: str
    market: str
    niche: str
    identity: Dict
    visual: Dict
    voice: Dict
    speaking_style: Dict
    sales_brain: Dict
    compliance_rules: Dict
    test_video: Dict
    asset_paths: Dict
    version: str = "1.0.0"
    created_at: datetime


class ExportKOCPackageResponse(BaseModel):
    koc_id: UUID
    package_path: str
    zip_path: Optional[str] = None
    ready: bool
    missing_items: List[str]


# ── Phase 9 — Affiliate Campaign Video Pipeline ───────────────────────────────

class CreateCampaignRequest(BaseModel):
    koc_id: UUID
    product_name: str = Field(..., min_length=1, max_length=200)
    product_url: Optional[str] = None
    platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
    duration_seconds: int = Field(default=45, ge=15, le=90)
    campaign_goal: Literal["click", "conversion", "trust", "education"] = "click"
    style_hint: Optional[str] = None


class CampaignResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    koc_id: UUID
    product_name: str
    platform: str
    duration_seconds: int
    campaign_goal: str
    status: str
    product_info: Dict
    scene_plan: Dict
    asset_paths: Dict
    render_report: Dict
    created_at: datetime


class CampaignScene(BaseModel):
    index: int
    role: Literal["hook", "pain", "product", "demo", "trust", "objection", "cta"]
    duration_seconds: float = Field(gt=0)
    voice_text: str
    visual_description: str
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    required_assets: List[str] = []
    risk_notes: List[str] = []


class CampaignScenePlan(BaseModel):
    campaign_id: UUID
    total_duration_seconds: float = Field(gt=0)
    scenes: List[CampaignScene] = Field(min_length=4, max_length=10)
    full_voiceover_script: str
    cta_text: str
    compliance_notes: List[str] = []


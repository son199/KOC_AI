export enum Market {
  VN = "VN",
  ID = "ID",
  TH = "TH",
  MY = "MY",
  SG = "SG",
  PH = "PH"
}

export enum Gender {
  MALE = "male",
  FEMALE = "female",
  NON_BINARY = "non_binary"
}

export enum AgeRange {
  age_18_24 = "18-24",
  age_25_34 = "25-34",
  age_35_44 = "35-44",
  age_45_plus = "45+"
}

export enum Niche {
  BEAUTY = "beauty",
  TECH = "tech",
  FASHION = "fashion",
  HEALTH = "health",
  FOOD = "food",
  TRAVEL = "travel",
  FINANCE = "finance",
  PARENTING = "parenting",
  FITNESS = "fitness"
}

export enum ExpertiseLevel {
  BEGINNER = "beginner",
  INTERMEDIATE = "intermediate",
  EXPERT = "expert"
}

export enum ContentStyle {
  REVIEW = "review",
  TUTORIAL = "tutorial",
  LIFESTYLE = "lifestyle",
  UNBOXING = "unboxing",
  STORYTELLING = "storytelling"
}

export interface KOCProfileCreate {
  name: string;
  market: Market;
  gender: Gender;
  age_range: AgeRange;
  main_niche: Niche;
  audience: string[];
  personality: string[];
  expertise_level: ExpertiseLevel;
  content_style: ContentStyle;
}

export interface KOCProfileResponse extends KOCProfileCreate {
  id: string;
  phase_status: Record<string, string>;
  asset_paths: Record<string, string>;
  voice_config: Record<string, any>;
  speaking_style: Record<string, any>;
  sales_brain: SalesBrain | null;
  created_at: string;
  updated_at: string | null;
}

export interface VoicePreset {
  id: string;
  name: string;
  gender: string;
  tone: string;
  suitable_niches: string[];
  default_speed: number;
  default_pitch: number;
}

export interface VoiceAsset {
  filename: string;
  url: string;
  size_bytes: number;
  created_at: number;
}

export interface TaskStatusResponse {
  task_id: string;
  status: string;
  result: Record<string, any> | null;
  error: string | null;
}

export interface ReadinessCheckResponse {
  koc_id: string;
  ready: boolean;
  missing_items: string[];
  phase_status: Record<string, string>;
  status: string;
}

export interface ApiError {
  detail: string;
  errors?: Array<{
    loc: (string | number)[];
    msg: string;
    type: string;
  }>;
}

// --- Phase 4: Sales Brain Types ---

export type RiskLevel = "low" | "medium" | "high";
export type ExtendedRiskLevel = "low" | "medium" | "high" | "blocked";

export interface BuyerPain {
  pain: string;
  intensity: RiskLevel;
  emotional_trigger: string;
  content_angle: string;
}

export interface BuyerObjection {
  objection: string;
  response_strategy: string;
  safe_phrase: string;
}

export interface HookPattern {
  hook_type:
    | "pain_first"
    | "curiosity_gap"
    | "mistake_warning"
    | "before_after_soft"
    | "myth_busting"
    | "social_context"
    | "problem_solution";
  template: string;
  example: string;
  risk_level: RiskLevel;
}

export interface TrustRule {
  trust_type:
    | "honest_limitation"
    | "personal_experience"
    | "use_case_fit"
    | "comparison"
    | "evidence_reference"
    | "expectation_setting";
  rule: string;
  example_phrase: string;
}

export interface CTAPattern {
  cta_type: "soft" | "direct" | "urgent" | "educational" | "deal_based";
  template: string;
  when_to_use: string;
  avoid_when: string;
}

export interface SalesBrain {
  niche: string;
  target_audience: string[];
  buyer_pains: BuyerPain[];
  objections: BuyerObjection[];
  hook_patterns: HookPattern[];
  trust_rules: TrustRule[];
  cta_patterns: CTAPattern[];
  banned_claims: string[];
  safe_claim_guidelines: string[];
}

export interface GenerateSalesBrainRequest {
  product_category_hint?: string | null;
  target_platform: "tiktok" | "shopee" | "youtube_shorts" | "reels";
  strict_compliance: boolean;
}

export interface GenerateSalesBrainResponse {
  koc_id: string;
  sales_brain: SalesBrain | null;
  status: string;
}

export interface SalesBrainValidation {
  valid: boolean;
  issues: string[];
  risk_level: RiskLevel;
}

// ---------------------------------------------------------------------------
// Phase 5 — Script Engine
// ---------------------------------------------------------------------------

export type Platform = "tiktok" | "shopee" | "reels" | "youtube_shorts";
export type ScriptGoal = "click" | "add_to_cart" | "trust" | "educate" | "conversion";
export type SegmentRole = "hook" | "problem" | "solution" | "proof" | "demo" | "objection" | "cta";

export interface ProductEvidence {
  source_type: "user_input" | "product_page" | "review" | "image" | "manual_note";
  text: string;
  confidence: number;
}

export interface ProductInfo {
  product_name: string;
  product_category: string;
  product_url?: string | null;
  price_text?: string | null;
  key_features: string[];
  target_customer: string[];
  pain_points: string[];
  objections: string[];
  evidence: ProductEvidence[];
  user_notes?: string | null;
}

export interface GenerateScriptRequest {
  product: ProductInfo;
  duration_seconds: number;
  platform: Platform;
  script_goal: ScriptGoal;
  hook_style?: string | null;
  cta_style?: string | null;
  strict_compliance: boolean;
}

export interface ScriptSegment {
  index: number;
  role: SegmentRole;
  text: string;
  estimated_seconds: number;
  visual_hint: string;
  emotion: string;
}

export interface ReviewScript {
  title: string;
  total_estimated_seconds: number;
  segments: ScriptSegment[];
  full_script: string;
  hook: string;
  cta: string;
  compliance_notes: string[];
  missing_evidence_warnings: string[];
}

export interface ScriptScoreReport {
  hook_score: number;
  clarity_score: number;
  trust_score: number;
  cta_score: number;
  compliance_score: number;
  overall_score: number;
  issues: string[];
  suggestions: string[];
}

export interface GenerateScriptResponse {
  script: ReviewScript;
  filename: string;
}

// ---------------------------------------------------------------------------
// Phase 6 — Compliance Guard
// ---------------------------------------------------------------------------

export interface ClaimRisk {
  claim_text: string;
  risk_level: ExtendedRiskLevel;
  reason: string;
  suggested_rewrite?: string | null;
}

export interface ComplianceReport {
  passed: boolean;
  overall_risk: ExtendedRiskLevel;
  claim_risks: ClaimRisk[];
  platform_warnings: string[];
  fake_proof_warnings: string[];
  missing_evidence_warnings: string[];
  required_rewrites: string[];
  safe_script?: ReviewScript | null;
}

export interface RunComplianceRequest {
  script: ReviewScript;
  product: ProductInfo;
  platform: Platform;
  strict_mode: boolean;
}

export interface RewriteUnsafeScriptRequest {
  script: ReviewScript;
  compliance_report: ComplianceReport;
  preserve_timing: boolean;
}

// ---------------------------------------------------------------------------
// Phase 7 — KOC Test Video
// ---------------------------------------------------------------------------

export type BackgroundStyle = "studio" | "lifestyle" | "gradient" | "clean_product";
export type CaptionStyle = "tiktok" | "minimal" | "bold" | "clean";

export interface GenerateTestVideoRequest {
  script_text?: string | null;
  use_confirmed_script: boolean;
  background_style: BackgroundStyle;
  caption_style: CaptionStyle;
  duration_limit_seconds: number;
}

export interface GenerateTestVideoResponse {
  task_id: string;
  koc_id: string;
  message: string;
  estimated_time_seconds: number;
}

export interface TestVideoManifest {
  koc_id: string;
  portrait_path: string;
  voice_audio_path: string;
  script_path: string;
  caption_path: string;
  output_video_path: string;
  duration_seconds: number;
  resolution: string;
  aspect_ratio: string;
  created_at: string;
}

export interface ConfirmTestVideoRequest {
  accepted: boolean;
  note?: string | null;
}

// ── Phase 8 — KOC Package Export ─────────────────────────────────────────────

export interface ExportKOCPackageResponse {
  koc_id: string;
  package_path: string;
  zip_path: string | null;
  ready: boolean;
  missing_items: string[];
}

// ── Phase 9 — Affiliate Campaign Video Pipeline ───────────────────────────────

export type CampaignPlatform = "tiktok" | "shopee" | "reels" | "youtube_shorts";
export type CampaignGoal = "click" | "conversion" | "trust" | "education";
export type SceneRole = "hook" | "pain" | "product" | "demo" | "trust" | "objection" | "cta";

export interface CreateCampaignRequest {
  koc_id: string;
  product_name: string;
  product_url?: string | null;
  platform: CampaignPlatform;
  duration_seconds: number;
  campaign_goal: CampaignGoal;
  style_hint?: string | null;
}

export interface CampaignResponse {
  id: string;
  koc_id: string;
  product_name: string;
  platform: string;
  duration_seconds: number;
  campaign_goal: string;
  status: string;
  product_info: Record<string, unknown>;
  scene_plan: Record<string, unknown>;
  asset_paths: Record<string, unknown>;
  render_report: Record<string, unknown>;
  created_at: string;
}

export interface CampaignScene {
  index: number;
  role: SceneRole;
  duration_seconds: number;
  voice_text: string;
  visual_description: string;
  image_prompt?: string | null;
  video_prompt?: string | null;
  required_assets: string[];
  risk_notes: string[];
}

export interface CampaignScenePlan {
  campaign_id: string;
  total_duration_seconds: number;
  scenes: CampaignScene[];
  full_voiceover_script: string;
  cta_text: string;
  compliance_notes: string[];
}

export interface CampaignTaskResponse {
  task_id: string;
  status: string;
}

// ── Phase 10: Batch Generation ────────────────────────────────────────────────

export type BatchJobType = "campaign_batch" | "script_variants" | "hook_test" | "render_batch";
export type BatchJobStatus = "pending" | "running" | "completed" | "failed" | "cancelled";

export interface BatchJobProgress {
  total: number;
  done: number;
  failed: number;
  current_task: string;
}

export interface BatchJobResult {
  campaign_ids: string[];
  variant_keys: string[];
  errors: string[];
}

export interface BatchJob {
  id: string;
  koc_id: string | null;
  name: string;
  job_type: BatchJobType;
  status: BatchJobStatus;
  input_config: Record<string, unknown>;
  progress: Partial<BatchJobProgress>;
  result: Partial<BatchJobResult>;
  created_at: string;
  updated_at: string;
}

export interface CreateBatchJobRequest {
  name: string;
  job_type: BatchJobType;
  koc_id?: string | null;
  input_config?: Record<string, unknown>;
}

// ── Phase 10: Analytics ───────────────────────────────────────────────────────

export interface CampaignMetricPayload {
  koc_id?: string | null;
  views?: number | null;
  likes?: number | null;
  shares?: number | null;
  comments?: number | null;
  clicks?: number | null;
  orders?: number | null;
  revenue?: number | null;
  avg_watch_time_s?: number | null;
  completion_rate?: number | null;
  source_platform?: string | null;
  notes?: string | null;
}

export interface CampaignLatestMetrics {
  views: number | null;
  clicks: number | null;
  orders: number | null;
  ctr: number | null;
  cvr: number | null;
  revenue: number | null;
  avg_watch_time_s: number | null;
  completion_rate: number | null;
  recorded_at: string | null;
}

export interface AnalysisDiagnosis {
  status: "good" | "warning" | "critical" | "no_data";
  insights: string[];
  suggestions: string[];
}

export interface CampaignAnalysisResponse {
  campaign_id: string;
  latest_metrics: CampaignLatestMetrics | null;
  diagnosis: AnalysisDiagnosis;
}

export interface KOCSuggestionsResponse {
  koc_id: string;
  campaigns_analysed: number;
  avg_ctr: number | null;
  avg_cvr: number | null;
  avg_completion_rate: number | null;
  next_tests: string[];
}

// ── Phase 10: QA Gate ─────────────────────────────────────────────────────────

export interface QAGateDetail {
  passed: boolean;
  score: number;
  issues: string[];
  warnings: string[];
  details: Record<string, unknown>;
}

export interface QAReport {
  passed: boolean;
  score: number;
  issues: string[];
  warnings: string[];
  gates: {
    script: QAGateDetail;
    visual: QAGateDetail;
    audio: QAGateDetail;
    video: QAGateDetail;
  };
}


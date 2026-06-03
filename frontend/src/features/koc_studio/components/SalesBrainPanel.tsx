import React, { useState } from "react";
import {
  Brain,
  Sparkles,
  Loader2,
  Check,
  ChevronRight,
  Shield,
  AlertTriangle,
  Target,
  Lightbulb,
  Copy,
  ShieldCheck,
  Zap,
  Eye,
  Ban,
  BookOpen,
  Wand2,
} from "lucide-react";
import { toast } from "sonner";
import { useKOCDetail } from "../hooks/useKOCProfile";
import {
  useSalesBrain,
  useGenerateSalesBrain,
  useValidateSalesBrain,
} from "../hooks/useSalesBrain";
import type {
  SalesBrain,
  HookPattern,
  CTAPattern,
  SalesBrainValidation,
  GenerateSalesBrainRequest,
} from "../../../types/koc";

interface SalesBrainPanelProps {
  kocId: string;
  onNextPhase?: () => void;
}

const INTENSITY_BADGE: Record<string, string> = {
  low: "bg-emerald-900/30 text-emerald-300 border-emerald-500/20",
  medium: "bg-amber-900/30 text-amber-300 border-amber-500/20",
  high: "bg-red-900/30 text-red-300 border-red-500/20",
};

const HOOK_TYPE_LABELS: Record<string, string> = {
  pain_first: "🎯 Pain First",
  curiosity_gap: "❓ Curiosity Gap",
  mistake_warning: "⚠️ Mistake Warning",
  before_after_soft: "✨ Before/After",
  myth_busting: "💡 Myth Busting",
  social_context: "👥 Social Context",
  problem_solution: "🔧 Problem Solution",
};

const CTA_TYPE_LABELS: Record<string, { label: string; icon: React.ReactNode }> = {
  soft: { label: "Nhẹ nhàng", icon: <Lightbulb className="w-3.5 h-3.5" /> },
  direct: { label: "Trực tiếp", icon: <Target className="w-3.5 h-3.5" /> },
  urgent: { label: "Gấp gáp", icon: <Zap className="w-3.5 h-3.5" /> },
  educational: { label: "Giáo dục", icon: <BookOpen className="w-3.5 h-3.5" /> },
  deal_based: { label: "Ưu đãi", icon: <Sparkles className="w-3.5 h-3.5" /> },
};

const TRUST_TYPE_LABELS: Record<string, string> = {
  honest_limitation: "🔍 Honest Limitation",
  personal_experience: "💭 Personal Experience",
  use_case_fit: "✅ Use Case Fit",
  comparison: "⚖️ Comparison",
  evidence_reference: "📊 Evidence Reference",
  expectation_setting: "📋 Expectation Setting",
};

function isCompleteSalesBrain(value: unknown): value is SalesBrain {
  if (!value || typeof value !== "object") return false;
  const brain = value as Partial<SalesBrain>;
  return (
    typeof brain.niche === "string" &&
    Array.isArray(brain.target_audience) &&
    Array.isArray(brain.buyer_pains) &&
    Array.isArray(brain.objections) &&
    Array.isArray(brain.hook_patterns) &&
    Array.isArray(brain.trust_rules) &&
    Array.isArray(brain.cta_patterns) &&
    Array.isArray(brain.banned_claims) &&
    Array.isArray(brain.safe_claim_guidelines)
  );
}

export const SalesBrainPanel: React.FC<SalesBrainPanelProps> = ({ kocId, onNextPhase }) => {
  const { data: koc } = useKOCDetail(kocId);
  const { data: existingBrain, isLoading: isLoadingBrain } = useSalesBrain(kocId);
  const { mutate: generateBrain, isPending: isGenerating } = useGenerateSalesBrain(kocId);
  const { mutate: validateBrain, isPending: isValidating } = useValidateSalesBrain(kocId);

  // Generate controls state
  const [productHint, setProductHint] = useState("");
  const [platform, setPlatform] = useState<GenerateSalesBrainRequest["target_platform"]>("tiktok");
  const [strictCompliance, setStrictCompliance] = useState(true);

  // View state
  const [activeSection, setActiveSection] = useState<string>("pains");
  const [hookFilter, setHookFilter] = useState<string>("all");
  const [ctaTab, setCtaTab] = useState<string>("soft");
  const [validationResult, setValidationResult] = useState<SalesBrainValidation | null>(null);

  const rawSalesBrain = existingBrain?.sales_brain ?? koc?.sales_brain ?? null;
  const salesBrain: SalesBrain | null = isCompleteSalesBrain(rawSalesBrain) ? rawSalesBrain : null;
  const isPhase4Passed = koc?.phase_status?.phase_4 === "passed";

  // Auto-enable strict compliance for high-risk niches
  const isHighRiskNiche = ["health", "beauty", "finance", "fitness", "parenting"].includes(
    koc?.main_niche ?? ""
  );

  const handleGenerate = () => {
    generateBrain({
      product_category_hint: productHint.trim() || null,
      target_platform: platform,
      strict_compliance: strictCompliance,
    });
  };

  const handleValidate = () => {
    validateBrain(undefined, {
      onSuccess: (result) => {
        setValidationResult(result);
        if (result.valid) {
          toast.success("Sales Brain đạt chuẩn! Không có vấn đề nào.");
        } else {
          toast.warning(`Phát hiện ${result.issues.length} vấn đề cần xem xét.`);
        }
      },
    });
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    toast.success("Đã sao chép vào clipboard!");
  };

  // Loading state
  if (isLoadingBrain) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[30vh] space-y-4">
        <div className="w-10 h-10 border-4 border-purple-500 border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400">Đang tải Sales Brain...</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in p-2">

      {/* 1. Generate Sales Brain Controls */}
      <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
        <div className="flex items-center space-x-2">
          <Brain className="w-5 h-5 text-orange-400" />
          <h3 className="font-bold text-white text-base">1. Tạo Sales Brain — Bộ não bán hàng AI</h3>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed">
          Sales Brain phân tích niche của KOC để tạo chiến lược bán hàng: nắm bắt nỗi đau khách hàng, kỹ thuật hook video, phản bác nghi ngờ, xây dựng niềm tin, và kêu gọi hành động tối ưu.
        </p>

        {isHighRiskNiche && (
          <div className="flex items-start space-x-2 bg-amber-950/20 border border-amber-500/20 rounded-xl p-3">
            <AlertTriangle className="w-4 h-4 text-amber-400 mt-0.5 shrink-0" />
            <p className="text-[11px] text-amber-300/80">
              Niche <strong className="text-amber-200">{koc?.main_niche}</strong> thuộc nhóm rủi ro cao. Strict compliance sẽ được bật mặc định để tránh claim nguy hiểm.
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="flex flex-col space-y-1.5">
            <label className="text-[11px] font-semibold text-slate-400">Gợi ý ngành hàng (tùy chọn)</label>
            <input
              type="text"
              value={productHint}
              onChange={(e) => setProductHint(e.target.value)}
              placeholder="VD: kem chống nắng, tai nghe bluetooth..."
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-orange-600 transition"
            />
          </div>

          <div className="flex flex-col space-y-1.5">
            <label className="text-[11px] font-semibold text-slate-400">Nền tảng mục tiêu</label>
            <select
              value={platform}
              onChange={(e) => setPlatform(e.target.value as any)}
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:ring-2 focus:ring-orange-600 transition"
            >
              <option value="tiktok">🎵 TikTok Shop</option>
              <option value="shopee">🛒 Shopee Live / Video</option>
              <option value="reels">📸 Instagram Reels</option>
              <option value="youtube_shorts">▶️ YouTube Shorts</option>
            </select>
          </div>

          <div className="flex flex-col space-y-1.5">
            <label className="text-[11px] font-semibold text-slate-400">Tuân thủ nghiêm ngặt</label>
            <div className="flex items-center space-x-2 h-full">
              <input
                type="checkbox"
                id="strictCompliance"
                checked={strictCompliance}
                onChange={(e) => setStrictCompliance(e.target.checked)}
                className="w-4 h-4 accent-orange-600 rounded bg-slate-950 border-white/10"
              />
              <label htmlFor="strictCompliance" className="text-xs text-slate-300 select-none">
                Bật kiểm tra claim nghiêm ngặt
              </label>
            </div>
          </div>
        </div>

        <button
          onClick={handleGenerate}
          disabled={isGenerating}
          className="w-full bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-500 hover:to-amber-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-orange-600/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
        >
          {isGenerating ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>AI đang phân tích và xây dựng Sales Brain...</span>
            </>
          ) : (
            <>
              <Wand2 className="w-4 h-4" />
              <span>{salesBrain ? "Tạo lại Sales Brain" : "Tạo Sales Brain"}</span>
            </>
          )}
        </button>
      </div>

      {/* Rest of panels only shown when Sales Brain exists */}
      {salesBrain && (
        <>
          {/* Section Navigation */}
          <div className="flex flex-wrap gap-2 border-b border-white/5 pb-3">
            {[
              { id: "pains", label: "Buyer Pains", icon: Target, count: salesBrain.buyer_pains.length },
              { id: "hooks", label: "Hook Patterns", icon: Zap, count: salesBrain.hook_patterns.length },
              { id: "objections", label: "Objections", icon: Shield, count: salesBrain.objections.length },
              { id: "trust", label: "Trust Rules", icon: ShieldCheck, count: salesBrain.trust_rules.length },
              { id: "cta", label: "CTA Patterns", icon: Sparkles, count: salesBrain.cta_patterns.length },
              { id: "compliance", label: "Compliance", icon: Ban, count: salesBrain.banned_claims.length },
            ].map((section) => {
              const Icon = section.icon;
              const isActive = activeSection === section.id;
              return (
                <button
                  key={section.id}
                  onClick={() => setActiveSection(section.id)}
                  className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                    isActive
                      ? "bg-orange-600/20 text-orange-300 border border-orange-500/30"
                      : "bg-slate-950/30 text-slate-400 border border-white/5 hover:text-white hover:border-white/10"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{section.label}</span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold ${
                    isActive ? "bg-orange-500/30 text-orange-200" : "bg-slate-900 text-slate-500"
                  }`}>
                    {section.count}
                  </span>
                </button>
              );
            })}
          </div>

          {/* 2. Buyer Pain Map */}
          {activeSection === "pains" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <div className="flex items-center space-x-2">
                <Target className="w-5 h-5 text-red-400" />
                <h3 className="font-bold text-white text-base">Buyer Pain Map — Bản đồ nỗi đau khách hàng</h3>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {salesBrain.buyer_pains.map((pain, idx) => (
                  <div
                    key={idx}
                    className="bg-slate-950/40 border border-white/5 rounded-xl p-4 space-y-3 hover:border-white/10 transition"
                  >
                    <div className="flex items-start justify-between">
                      <h4 className="font-bold text-sm text-white leading-snug flex-1 pr-2">{pain.pain}</h4>
                      <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase shrink-0 ${INTENSITY_BADGE[pain.intensity]}`}>
                        {pain.intensity}
                      </span>
                    </div>
                    <div className="space-y-1.5 text-[11px]">
                      <div className="flex items-start space-x-2">
                        <span className="text-slate-500 shrink-0 w-28">🎭 Cảm xúc:</span>
                        <span className="text-slate-300">{pain.emotional_trigger}</span>
                      </div>
                      <div className="flex items-start space-x-2">
                        <span className="text-slate-500 shrink-0 w-28">📐 Góc nội dung:</span>
                        <span className="text-slate-300">{pain.content_angle}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 3. Hook Pattern Library */}
          {activeSection === "hooks" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <Zap className="w-5 h-5 text-yellow-400" />
                  <h3 className="font-bold text-white text-base">Hook Pattern Library — Thư viện kỹ thuật câu hook</h3>
                </div>
                <select
                  value={hookFilter}
                  onChange={(e) => setHookFilter(e.target.value)}
                  className="bg-slate-950/60 border border-white/10 rounded-lg px-3 py-1.5 text-[11px] text-white"
                >
                  <option value="all">Tất cả loại hook</option>
                  {Object.keys(HOOK_TYPE_LABELS).map((type) => (
                    <option key={type} value={type}>{HOOK_TYPE_LABELS[type]}</option>
                  ))}
                </select>
              </div>

              <div className="space-y-3">
                {salesBrain.hook_patterns
                  .filter((h: HookPattern) => hookFilter === "all" || h.hook_type === hookFilter)
                  .map((hook: HookPattern, idx: number) => (
                    <div
                      key={idx}
                      className="bg-slate-950/40 border border-white/5 rounded-xl p-4 hover:border-white/10 transition"
                    >
                      <div className="flex items-center justify-between mb-3">
                        <div className="flex items-center space-x-2">
                          <span className="text-xs font-bold text-white">
                            {HOOK_TYPE_LABELS[hook.hook_type] || hook.hook_type}
                          </span>
                        </div>
                        <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase ${INTENSITY_BADGE[hook.risk_level]}`}>
                          Risk: {hook.risk_level}
                        </span>
                      </div>

                      <div className="space-y-2 text-[11px]">
                        <div className="bg-slate-900/60 rounded-lg p-3 border border-white/5">
                          <span className="text-slate-500 text-[10px] font-bold uppercase tracking-wider">Template</span>
                          <p className="text-slate-200 mt-1 leading-relaxed">{hook.template}</p>
                        </div>
                        <div className="flex items-start justify-between bg-slate-900/40 rounded-lg p-3 border border-white/5">
                          <div className="flex-1">
                            <span className="text-slate-500 text-[10px] font-bold uppercase tracking-wider">Ví dụ thực tế</span>
                            <p className="text-orange-300/80 mt-1 italic leading-relaxed">"{hook.example}"</p>
                          </div>
                          <button
                            onClick={() => copyToClipboard(hook.template)}
                            className="ml-3 p-2 bg-slate-900 border border-white/10 rounded-lg text-slate-400 hover:text-white transition cursor-pointer shrink-0"
                            title="Copy template"
                          >
                            <Copy className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {/* 4. Objection Bank */}
          {activeSection === "objections" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <div className="flex items-center space-x-2">
                <Shield className="w-5 h-5 text-blue-400" />
                <h3 className="font-bold text-white text-base">Objection Bank — Kho phản bác nghi ngờ</h3>
              </div>

              <div className="space-y-3">
                {salesBrain.objections.map((obj, idx) => (
                  <div
                    key={idx}
                    className="bg-slate-950/40 border border-white/5 rounded-xl p-4 hover:border-white/10 transition"
                  >
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[11px]">
                      <div className="space-y-1">
                        <span className="text-slate-500 text-[10px] font-bold uppercase tracking-wider">Nghi ngờ</span>
                        <p className="text-red-300/80 font-semibold">{obj.objection}</p>
                      </div>
                      <div className="space-y-1">
                        <span className="text-slate-500 text-[10px] font-bold uppercase tracking-wider">Chiến lược phản bác</span>
                        <p className="text-slate-300">{obj.response_strategy}</p>
                      </div>
                      <div className="space-y-1">
                        <span className="text-slate-500 text-[10px] font-bold uppercase tracking-wider">Câu an toàn</span>
                        <p className="text-emerald-300/80 italic">"{obj.safe_phrase}"</p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 5. Trust Rules */}
          {activeSection === "trust" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <div className="flex items-center space-x-2">
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
                <h3 className="font-bold text-white text-base">Trust Rules — Quy tắc xây dựng niềm tin</h3>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {salesBrain.trust_rules.map((rule, idx) => (
                  <div
                    key={idx}
                    className="bg-slate-950/40 border border-white/5 rounded-xl p-4 space-y-3 hover:border-white/10 transition"
                  >
                    <span className="text-xs font-bold text-emerald-300">
                      {TRUST_TYPE_LABELS[rule.trust_type] || rule.trust_type}
                    </span>
                    <p className="text-[11px] text-slate-300 leading-relaxed">{rule.rule}</p>
                    <div className="bg-emerald-950/20 border border-emerald-500/10 rounded-lg p-2.5">
                      <p className="text-[11px] text-emerald-300/80 italic">"{rule.example_phrase}"</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 6. CTA Patterns */}
          {activeSection === "cta" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <div className="flex items-center space-x-2">
                <Sparkles className="w-5 h-5 text-purple-400" />
                <h3 className="font-bold text-white text-base">CTA Patterns — Mẫu kêu gọi hành động</h3>
              </div>

              {/* CTA Type Tabs */}
              <div className="flex flex-wrap gap-2">
                {Object.entries(CTA_TYPE_LABELS).map(([type, { label, icon }]) => {
                  const count = salesBrain.cta_patterns.filter((c: CTAPattern) => c.cta_type === type).length;
                  return (
                    <button
                      key={type}
                      onClick={() => setCtaTab(type)}
                      className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                        ctaTab === type
                          ? "bg-purple-600/20 text-purple-300 border border-purple-500/30"
                          : "bg-slate-950/30 text-slate-400 border border-white/5 hover:text-white"
                      }`}
                    >
                      {icon}
                      <span>{label}</span>
                      {count > 0 && (
                        <span className="text-[9px] bg-purple-900/40 text-purple-300 px-1.5 py-0.5 rounded-full">{count}</span>
                      )}
                    </button>
                  );
                })}
              </div>

              <div className="space-y-3">
                {salesBrain.cta_patterns
                  .filter((c: CTAPattern) => c.cta_type === ctaTab)
                  .map((cta: CTAPattern, idx: number) => (
                    <div
                      key={idx}
                      className="bg-slate-950/40 border border-white/5 rounded-xl p-4 hover:border-white/10 transition space-y-3"
                    >
                      <div className="flex items-start justify-between">
                        <div className="bg-purple-950/30 border border-purple-500/10 rounded-lg p-3 flex-1">
                          <p className="text-xs text-purple-200 font-semibold leading-relaxed">{cta.template}</p>
                        </div>
                        <button
                          onClick={() => copyToClipboard(cta.template)}
                          className="ml-3 p-2 bg-slate-900 border border-white/10 rounded-lg text-slate-400 hover:text-white transition cursor-pointer shrink-0"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <div className="grid grid-cols-2 gap-3 text-[11px]">
                        <div className="space-y-1">
                          <span className="text-slate-500 text-[10px] font-bold uppercase">✅ Nên dùng khi</span>
                          <p className="text-slate-300">{cta.when_to_use}</p>
                        </div>
                        <div className="space-y-1">
                          <span className="text-slate-500 text-[10px] font-bold uppercase">🚫 Tránh dùng khi</span>
                          <p className="text-slate-400">{cta.avoid_when}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                {salesBrain.cta_patterns.filter((c: CTAPattern) => c.cta_type === ctaTab).length === 0 && (
                  <div className="text-center py-6 text-slate-500 text-xs">
                    Không có CTA thuộc loại này. Thử chọn loại khác.
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 7. Compliance Preview */}
          {activeSection === "compliance" && (
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
              <div className="flex items-center space-x-2">
                <Ban className="w-5 h-5 text-red-400" />
                <h3 className="font-bold text-white text-base">Compliance — Kiểm soát nội dung & Claim</h3>
              </div>

              {/* Banned Claims */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold text-red-300 flex items-center space-x-1.5">
                  <Ban className="w-3.5 h-3.5" />
                  <span>Banned Claims — Các tuyên bố BỊ CẤM ({salesBrain.banned_claims.length})</span>
                </h4>
                <div className="space-y-2">
                  {salesBrain.banned_claims.map((claim, idx) => (
                    <div
                      key={idx}
                      className="flex items-start space-x-2 bg-red-950/15 border border-red-500/10 rounded-lg px-3 py-2"
                    >
                      <span className="text-red-400 shrink-0 mt-0.5">✕</span>
                      <p className="text-[11px] text-red-300/80">{claim}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Safe Claim Guidelines */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold text-emerald-300 flex items-center space-x-1.5">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Safe Claim Guidelines — Hướng dẫn claim an toàn ({salesBrain.safe_claim_guidelines.length})</span>
                </h4>
                <div className="space-y-2">
                  {salesBrain.safe_claim_guidelines.map((guide, idx) => (
                    <div
                      key={idx}
                      className="flex items-start space-x-2 bg-emerald-950/15 border border-emerald-500/10 rounded-lg px-3 py-2"
                    >
                      <span className="text-emerald-400 shrink-0 mt-0.5">✓</span>
                      <p className="text-[11px] text-emerald-300/80">{guide}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Validate Button */}
              <button
                onClick={handleValidate}
                disabled={isValidating}
                className="w-full bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-indigo-600/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
              >
                {isValidating ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Đang kiểm tra...</span>
                  </>
                ) : (
                  <>
                    <Eye className="w-4 h-4" />
                    <span>Kiểm tra Sales Brain</span>
                  </>
                )}
              </button>

              {/* Validation Result */}
              {validationResult && (
                <div className={`rounded-xl p-4 border space-y-3 ${
                  validationResult.valid
                    ? "bg-emerald-950/15 border-emerald-500/20"
                    : validationResult.risk_level === "high"
                    ? "bg-red-950/15 border-red-500/20"
                    : "bg-amber-950/15 border-amber-500/20"
                }`}>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      {validationResult.valid ? (
                        <Check className="w-4 h-4 text-emerald-400" />
                      ) : (
                        <AlertTriangle className="w-4 h-4 text-amber-400" />
                      )}
                      <span className={`text-xs font-bold ${
                        validationResult.valid ? "text-emerald-300" : "text-amber-300"
                      }`}>
                        {validationResult.valid ? "Sales Brain đạt chuẩn!" : `Phát hiện ${validationResult.issues.length} vấn đề`}
                      </span>
                    </div>
                    <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase ${INTENSITY_BADGE[validationResult.risk_level]}`}>
                      Risk: {validationResult.risk_level}
                    </span>
                  </div>

                  {validationResult.issues.length > 0 && (
                    <div className="space-y-1.5">
                      {validationResult.issues.map((issue, idx) => (
                        <p key={idx} className="text-[11px] text-slate-300 flex items-start space-x-2">
                          <span className="text-amber-400 shrink-0">•</span>
                          <span>{issue}</span>
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* 8. Confirmation / Next Phase */}
          {isPhase4Passed ? (
            <div className="glass-panel p-6 rounded-2xl border border-green-500/20 bg-green-950/10 flex items-center justify-between">
              <div className="flex items-center space-x-2 text-xs text-green-400 font-bold">
                <Check className="w-4 h-4" />
                <span>Sales Brain đã được xác nhận thành công! Phase 4 hoàn thành.</span>
              </div>
              <button
                onClick={onNextPhase}
                className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-green-600/20 cursor-pointer"
              >
                <span>Tiếp tục Phase 5 — Script Engine</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          ) : salesBrain ? (
            <div className="glass-panel p-4 rounded-2xl border border-white/10 flex items-center justify-between">
              <p className="text-xs text-slate-400">
                Sales Brain đã sẵn sàng. Bạn có thể kiểm tra và chỉnh sửa trước khi chuyển sang Phase tiếp theo.
              </p>
              <button
                onClick={onNextPhase}
                className="bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-500 hover:to-amber-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-orange-600/20 cursor-pointer shrink-0"
              >
                <span>Lưu & Tiếp tục Phase 5</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          ) : null}
        </>
      )}

      {/* Empty State — No Sales Brain yet */}
      {!salesBrain && !isGenerating && (
        <div className="glass-panel py-10 px-6 rounded-2xl border border-white/5 text-center flex flex-col items-center justify-center space-y-3">
          <div className="p-3 bg-orange-600/10 rounded-xl">
            <Brain className="w-8 h-8 text-orange-400" />
          </div>
          <div>
            <h4 className="font-bold text-white text-sm">Chưa có Sales Brain</h4>
            <p className="text-xs text-slate-400 mt-1 max-w-sm">
              Hãy nhấn nút "Tạo Sales Brain" ở trên để AI phân tích niche và tạo bộ não bán hàng tối ưu cho KOC.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default SalesBrainPanel;

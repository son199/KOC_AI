import { useState, useEffect } from "react";
import {
  ChevronRight,
  Loader2,
  FileText,
  Sparkles,
  Settings,
  Clock,
  AlertTriangle,
  AlertCircle,
  Brain,
  Wand2,
  RefreshCw,
  Check
} from "lucide-react";
import type {
  GenerateScriptRequest,
  Platform,
  ProductInfo,
  ReviewScript,
  ScriptGoal,
  ScriptScoreReport,
  ScriptSegment,
} from "@/types/koc";
import {
  useConfirmScript,
  useGenerateScript,
  useRegenerateSegment,
  useScoreScript,
  useLoadScript,
} from "../hooks/useScriptEngine";
import { useKOCDetail } from "../hooks/useKOCProfile";

// ─── Types ───────────────────────────────────────────────────────────────────

interface Props {
  readonly kocId: string;
  readonly onNextPhase?: () => void;
}

// ─── Constants ───────────────────────────────────────────────────────────────

const PLATFORMS: { value: Platform; label: string }[] = [
  { value: "tiktok", label: "TikTok" },
  { value: "shopee", label: "Shopee Video" },
  { value: "reels", label: "Instagram Reels" },
  { value: "youtube_shorts", label: "YouTube Shorts" },
];

const GOALS: { value: ScriptGoal; label: string }[] = [
  { value: "click", label: "🔗 Link Click" },
  { value: "add_to_cart", label: "🛒 Add to Cart" },
  { value: "trust", label: "🤝 Build Trust" },
  { value: "educate", label: "📚 Educate" },
  { value: "conversion", label: "💰 Direct Conversion" },
];

const SEGMENT_ROLE_COLORS: Record<string, string> = {
  hook: "bg-purple-950/40 text-purple-300 border border-purple-500/20",
  problem: "bg-red-950/40 text-red-300 border border-red-500/20",
  solution: "bg-blue-950/40 text-blue-300 border border-blue-500/20",
  proof: "bg-green-950/40 text-green-300 border border-green-500/20",
  demo: "bg-yellow-950/40 text-yellow-300 border border-yellow-500/20",
  objection: "bg-orange-950/40 text-orange-300 border border-orange-500/20",
  cta: "bg-pink-950/40 text-pink-300 border border-pink-500/20",
};

const SCORE_COLOR = (score: number) => {
  if (score >= 80) return "text-green-400";
  if (score >= 60) return "text-amber-400";
  return "text-red-400";
};

// ─── Empty product form ───────────────────────────────────────────────────────

const emptyProduct = (): ProductInfo => ({
  product_name: "",
  product_category: "",
  product_url: "",
  price_text: "",
  key_features: [],
  target_customer: [],
  pain_points: [],
  objections: [],
  evidence: [],
  user_notes: "",
});

// ─── Helper: parse comma-separated text to list ──────────────────────────────

const parseList = (text: string): string[] =>
  text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

// ─── Component ───────────────────────────────────────────────────────────────

export function ScriptEditorPanel({ kocId, onNextPhase }: Props) {
  const [product, setProduct] = useState<ProductInfo>(emptyProduct());
  const [featuresText, setFeaturesText] = useState("");
  const [painPointsText, setPainPointsText] = useState("");
  const [objectionsText, setObjectionsText] = useState("");

  const [platform, setPlatform] = useState<Platform>("tiktok");
  const [goal, setGoal] = useState<ScriptGoal>("click");
  const [duration, setDuration] = useState(45);
  const [strictCompliance, setStrictCompliance] = useState(true);

  const [script, setScript] = useState<ReviewScript | null>(null);
  const [scoreReport, setScoreReport] = useState<ScriptScoreReport | null>(null);
  const [regenIndex, setRegenIndex] = useState<number | null>(null);
  const [regenInstruction, setRegenInstruction] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [savedFilename, setSavedFilename] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Load KOC Profile to check if script exists
  const { data: koc } = useKOCDetail(kocId);
  const scriptPath = koc?.asset_paths?.["test_review_script"] || "";
  const scriptFilename = scriptPath.split("/").pop() || null;

  // Load the confirmed script
  const { data: loadedScript, isLoading: isLoadingLoadedScript } = useLoadScript(kocId, scriptFilename);

  const generateMutation = useGenerateScript(kocId);
  const scoreMutation = useScoreScript(kocId);
  const regenMutation = useRegenerateSegment(kocId);
  const confirmMutation = useConfirmScript(kocId);

  // Sync loaded script to local state on load
  useEffect(() => {
    if (loadedScript && !script) {
      setScript(loadedScript);
      setSavedFilename(scriptFilename);
      setConfirmed(koc?.phase_status?.phase_5 === "passed");

      // Auto score the script on load
      scoreMutation.mutate(loadedScript, {
        onSuccess: (sr) => {
          setScoreReport(sr);
        },
      });
    }
  }, [loadedScript, scriptFilename, koc, script]);

  // Load product from localStorage
  useEffect(() => {
    const saved = localStorage.getItem(`koc_product_${kocId}`);
    if (saved) {
      try {
        const parsed = JSON.parse(saved) as ProductInfo;
        setProduct(parsed);
        if (parsed.key_features) setFeaturesText(parsed.key_features.join(", "));
        if (parsed.pain_points) setPainPointsText(parsed.pain_points.join(", "));
        if (parsed.objections) setObjectionsText(parsed.objections.join(", "));
      } catch (e) {
        console.error("Failed to parse saved product info", e);
      }
    }
  }, [kocId]);

  // Build full product with parsed list fields
  const buildProduct = (): ProductInfo => ({
    ...product,
    key_features: parseList(featuresText),
    pain_points: parseList(painPointsText),
    objections: parseList(objectionsText),
  });

  const handleGenerate = async () => {
    setErrorMsg(null);
    setScript(null);
    setScoreReport(null);
    setConfirmed(false);
    const fullProduct = buildProduct();
    const req: GenerateScriptRequest = {
      product: fullProduct,
      duration_seconds: duration,
      platform,
      script_goal: goal,
      strict_compliance: strictCompliance,
    };
    try {
      localStorage.setItem(`koc_product_${kocId}`, JSON.stringify(fullProduct));
      const result = await generateMutation.mutateAsync(req);
      setScript(result.script);
      setSavedFilename(result.filename);
      // Auto-score after generation
      const sr = await scoreMutation.mutateAsync(result.script);
      setScoreReport(sr);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : JSON.stringify(e));
    }
  };

  const handleRegenSegment = async (segIndex: number) => {
    if (!script || !regenInstruction.trim()) return;
    setErrorMsg(null);
    try {
      const updated = await regenMutation.mutateAsync({
        segmentIndex: segIndex,
        script,
        instruction: regenInstruction,
      });
      setScript(updated);
      setRegenIndex(null);
      setRegenInstruction("");
      // Re-score
      const sr = await scoreMutation.mutateAsync(updated);
      setScoreReport(sr);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : JSON.stringify(e));
    }
  };

  const handleConfirm = async () => {
    if (!scoreReport || !savedFilename) return;
    setErrorMsg(null);
    try {
      localStorage.setItem(`koc_product_${kocId}`, JSON.stringify(buildProduct()));
      await confirmMutation.mutateAsync({
        scriptFilename: savedFilename,
        scoreReport,
        script: script || undefined,
      });
      setConfirmed(true);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : JSON.stringify(e));
    }
  };

  const isLoading =
    generateMutation.isPending ||
    scoreMutation.isPending ||
    regenMutation.isPending ||
    confirmMutation.isPending;

  if (isLoadingLoadedScript) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[30vh] space-y-4">
        <Loader2 className="w-10 h-10 border-4 border-purple-500 border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-medium">Đang đồng bộ dữ liệu kịch bản...</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in p-2">
      
      {/* 1. Header controls */}
      <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
        <div className="flex items-center space-x-3">
          <div className="p-2 bg-purple-600/10 border border-purple-500/20 rounded-xl">
            <FileText className="w-5 h-5 text-purple-400" />
          </div>
          <div>
            <h3 className="font-bold text-white text-base">Phase 5 — Script Engine (Trình sinh kịch bản AI)</h3>
            <p className="text-xs text-slate-400 mt-1">
              Sử dụng Gemini AI để tự động thiết kế kịch bản chi tiết dựa trên thông tin sản phẩm và cấu hình video.
            </p>
          </div>
        </div>
      </div>

      {/* 2. Product Info Form */}
      <section className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
        <div className="flex items-center justify-between border-b border-white/5 pb-3">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-purple-400" />
            <h3 className="font-bold text-white text-sm">Thông tin sản phẩm (Product Info)</h3>
          </div>
          {product.product_name && (
            <span className="text-[10px] bg-purple-950/40 text-purple-300 border border-purple-500/20 px-2 py-0.5 rounded font-bold uppercase tracking-wide">
              Đồng bộ bộ nhớ tạm
            </span>
          )}
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="product-name" className="text-[11px] font-semibold text-slate-400">Product Name *</label>
            <input
              id="product-name"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={product.product_name}
              onChange={(e) => setProduct((p) => ({ ...p, product_name: e.target.value }))}
              placeholder="Ví dụ: Kem dưỡng ẩm XYZ"
            />
          </div>
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="product-category" className="text-[11px] font-semibold text-slate-400">Product Category *</label>
            <input
              id="product-category"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={product.product_category}
              onChange={(e) => setProduct((p) => ({ ...p, product_category: e.target.value }))}
              placeholder="Ví dụ: skincare"
            />
          </div>
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="product-url" className="text-[11px] font-semibold text-slate-400">Product URL</label>
            <input
              id="product-url"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={product.product_url ?? ""}
              onChange={(e) => setProduct((p) => ({ ...p, product_url: e.target.value }))}
              placeholder="https://..."
            />
          </div>
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="product-price" className="text-[11px] font-semibold text-slate-400">Price</label>
            <input
              id="product-price"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={product.price_text ?? ""}
              onChange={(e) => setProduct((p) => ({ ...p, price_text: e.target.value }))}
              placeholder="Ví dụ: 299.000 VNĐ"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-1">
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="key-features" className="text-[11px] font-semibold text-slate-400">Key Features (phân tách bằng dấu phẩy)</label>
            <input
              id="key-features"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={featuresText}
              onChange={(e) => setFeaturesText(e.target.value)}
              placeholder="dưỡng ẩm, không nhờn, chiết xuất thiên nhiên"
            />
          </div>
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="pain-points" className="text-[11px] font-semibold text-slate-400">Pain Points (phân tách bằng dấu phẩy)</label>
            <input
              id="pain-points"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={painPointsText}
              onChange={(e) => setPainPointsText(e.target.value)}
              placeholder="da khô, bong tróc, mất nước"
            />
          </div>
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="objections" className="text-[11px] font-semibold text-slate-400">Objections (phân tách bằng dấu phẩy)</label>
            <input
              id="objections"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
              value={objectionsText}
              onChange={(e) => setObjectionsText(e.target.value)}
              placeholder="giá cao, chưa thử, ngại thay đổi"
            />
          </div>
        </div>

        <div className="flex flex-col space-y-1.5 pt-1">
          <label htmlFor="user-notes" className="text-[11px] font-semibold text-slate-400">Ghi chú bổ sung (User Notes cho AI)</label>
          <textarea
            id="user-notes"
            className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition w-full"
            rows={2}
            value={product.user_notes ?? ""}
            onChange={(e) => setProduct((p) => ({ ...p, user_notes: e.target.value }))}
            placeholder="Thêm bất kỳ thông tin bổ sung nào cho Gemini AI..."
          />
        </div>
      </section>

      {/* 3. Video Settings */}
      <section className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
        <div className="flex items-center space-x-2 border-b border-white/5 pb-3">
          <Settings className="w-4 h-4 text-purple-400" />
          <h3 className="font-bold text-white text-sm">Cấu hình kịch bản (Video Settings)</h3>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div className="flex flex-col space-y-1.5">
            <label htmlFor="platform-select" className="text-[11px] font-semibold text-slate-400">Platform</label>
            <select
              id="platform-select"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition block w-full"
              value={platform}
              onChange={(e) => setPlatform(e.target.value as Platform)}
            >
              {PLATFORMS.map((p) => (
                <option key={p.value} value={p.value} className="bg-slate-900 text-white">
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col space-y-1.5">
            <label htmlFor="goal-select" className="text-[11px] font-semibold text-slate-400">Script Goal</label>
            <select
              id="goal-select"
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition block w-full"
              value={goal}
              onChange={(e) => setGoal(e.target.value as ScriptGoal)}
            >
              {GOALS.map((g) => (
                <option key={g.value} value={g.value} className="bg-slate-900 text-white">
                  {g.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col space-y-1.5">
            <div className="flex justify-between items-center">
              <label htmlFor="duration-range" className="text-[11px] font-semibold text-slate-400">Thời lượng (Duration)</label>
              <span className="text-xs text-slate-300 font-bold">{duration}s</span>
            </div>
            <input
              id="duration-range"
              type="range"
              min={15}
              max={90}
              step={5}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="w-full h-1.5 bg-slate-950 rounded-lg appearance-none cursor-pointer accent-purple-600"
            />
          </div>

          <div className="flex items-center space-x-2 h-10">
            <input
              type="checkbox"
              id="strictCompliance"
              checked={strictCompliance}
              onChange={(e) => setStrictCompliance(e.target.checked)}
              className="w-4 h-4 accent-purple-600 rounded bg-slate-950 border-white/10 cursor-pointer"
            />
            <label htmlFor="strictCompliance" className="text-xs text-slate-300 select-none cursor-pointer">
              Strict Compliance
            </label>
          </div>
        </div>

        <button
          onClick={handleGenerate}
          disabled={isLoading || !product.product_name || !product.product_category}
          className="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-purple-600/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {generateMutation.isPending ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>AI đang viết kịch bản...</span>
            </>
          ) : (
            <>
              <Wand2 className="w-4 h-4" />
              <span>Viết kịch bản bằng AI</span>
            </>
          )}
        </button>
      </section>

      {/* Error */}
      {errorMsg && (
        <div className="bg-red-950/20 border border-red-500/20 text-red-300 rounded-xl p-4 text-xs flex items-center space-x-2 animate-fade-in">
          <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Script Output */}
      {script && (
        <section className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5 animate-fade-in">
          <div className="flex items-center justify-between border-b border-white/5 pb-3">
            <div className="flex items-center space-x-2">
              <FileText className="w-5 h-5 text-purple-400" />
              <h3 className="font-bold text-white text-base">
                {script.title || "Kịch bản AI được sinh"}
              </h3>
            </div>
            <div className="flex items-center space-x-2 bg-slate-900/80 border border-white/5 rounded-lg px-2.5 py-1 text-xs">
              <Clock className="w-3.5 h-3.5 text-slate-400" />
              <span className="text-slate-300 font-semibold">
                ~{script.total_estimated_seconds}s
              </span>
            </div>
          </div>

          {/* Compliance & evidence warnings */}
          {script.compliance_notes && script.compliance_notes.length > 0 && (
            <div className="bg-amber-950/20 border border-amber-500/20 rounded-xl p-4 text-xs text-amber-300/80 space-y-1.5">
              <div className="flex items-center space-x-2 font-bold mb-1">
                <AlertTriangle className="w-4 h-4 text-amber-400" />
                <span>Lưu ý tuân thủ (Compliance Notes):</span>
              </div>
              {script.compliance_notes.map((n, i) => (
                <p key={i} className="pl-6 relative"><span className="absolute left-1">•</span>{n}</p>
              ))}
            </div>
          )}
          {script.missing_evidence_warnings && script.missing_evidence_warnings.length > 0 && (
            <div className="bg-orange-950/20 border border-orange-500/20 rounded-xl p-4 text-xs text-orange-300/80 space-y-1.5">
              <div className="flex items-center space-x-2 font-bold mb-1">
                <AlertTriangle className="w-4 h-4 text-orange-400" />
                <span>Thiếu bằng chứng (Missing Evidence Warnings):</span>
              </div>
              {script.missing_evidence_warnings.map((w, i) => (
                <p key={i} className="pl-6 relative"><span className="absolute left-1">•</span>{w}</p>
              ))}
            </div>
          )}

          {/* Segments */}
          <div className="space-y-4">
            {script.segments.map((seg) => (
              <SegmentCard
                key={seg.index}
                segment={seg}
                isEditing={regenIndex === seg.index}
                instruction={regenInstruction}
                onEditToggle={() => {
                  setRegenIndex(regenIndex === seg.index ? null : seg.index);
                  setRegenInstruction("");
                }}
                onInstructionChange={setRegenInstruction}
                onRegen={() => handleRegenSegment(seg.index)}
                isLoading={regenMutation.isPending}
              />
            ))}
          </div>

          {/* Full script */}
          <details className="text-xs text-slate-400 mt-2 bg-slate-900/30 border border-white/5 rounded-xl p-3">
            <summary className="cursor-pointer text-slate-400 hover:text-white transition font-semibold select-none">
              Xem toàn bộ kịch bản (Full Script)
            </summary>
            <pre className="mt-3 bg-slate-950/80 border border-white/10 rounded-xl p-4 whitespace-pre-wrap text-xs text-slate-300 font-mono leading-relaxed max-h-96 overflow-y-auto">
              {script.full_script}
            </pre>
          </details>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs pt-1">
            <div className="bg-purple-950/20 border border-purple-500/10 rounded-xl p-4 space-y-1">
              <p className="font-bold text-purple-300">Mở đầu kịch bản (Hook)</p>
              <p className="text-slate-300 italic">"{script.hook}"</p>
            </div>
            <div className="bg-pink-950/20 border border-pink-500/10 rounded-xl p-4 space-y-1">
              <p className="font-bold text-pink-300">Kêu gọi hành động (CTA)</p>
              <p className="text-slate-300 italic">"{script.cta}"</p>
            </div>
          </div>
        </section>
      )}

      {/* Score Report */}
      {scoreReport && (
        <section className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
          <div className="flex items-center space-x-2 border-b border-white/5 pb-3">
            <Brain className="w-5 h-5 text-purple-400" />
            <h3 className="font-bold text-white text-base">Đánh giá chất lượng kịch bản (Script Score)</h3>
          </div>
          
          <div className="grid grid-cols-3 md:grid-cols-6 gap-3 text-center text-sm">
            {(
              [
                ["Hook", scoreReport.hook_score],
                ["Clarity", scoreReport.clarity_score],
                ["Trust", scoreReport.trust_score],
                ["CTA", scoreReport.cta_score],
                ["Compliance", scoreReport.compliance_score],
                ["Overall", scoreReport.overall_score],
              ] as [string, number][]
            ).map(([label, score]) => (
              <div key={label} className="bg-slate-950/40 border border-white/5 rounded-xl p-3 hover:border-white/10 transition">
                <p className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">{label}</p>
                <p className={`text-xl font-bold mt-1 ${SCORE_COLOR(score)}`}>{score}</p>
              </div>
            ))}
          </div>

          {scoreReport.issues && scoreReport.issues.length > 0 && (
            <div className="bg-red-950/15 border border-red-500/10 text-red-300/80 rounded-xl p-4 text-xs space-y-1 animate-fade-in">
              <p className="font-bold text-red-400 flex items-center gap-1">
                <AlertCircle className="w-3.5 h-3.5" />
                <span>Các vấn đề cần cải thiện (Issues):</span>
              </p>
              {scoreReport.issues.map((issue) => (
                <p key={issue} className="pl-4 relative"><span className="absolute left-0">•</span>{issue}</p>
              ))}
            </div>
          )}
          {scoreReport.suggestions && scoreReport.suggestions.length > 0 && (
            <div className="bg-indigo-950/15 border border-indigo-500/10 text-indigo-300/80 rounded-xl p-4 text-xs space-y-1 animate-fade-in">
              <p className="font-bold text-indigo-400 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Gợi ý từ AI (Suggestions):</span>
              </p>
              {scoreReport.suggestions.map((suggestion) => (
                <p key={suggestion} className="pl-4 relative"><span className="absolute left-0">•</span>{suggestion}</p>
              ))}
            </div>
          )}

          {!confirmed && scoreReport.overall_score >= 60 && savedFilename && (
            <button
              onClick={handleConfirm}
              disabled={confirmMutation.isPending}
              className="w-full bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-green-600/20 cursor-pointer flex items-center justify-center space-x-2"
            >
              {confirmMutation.isPending ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Đang xác nhận...</span>
                </>
              ) : (
                <>
                  <Check className="w-4 h-4" />
                  <span>Xác nhận kịch bản (Hoàn thành Phase 5)</span>
                </>
              )}
            </button>
          )}

          {confirmed && (
            <div className="mt-4 flex flex-col sm:flex-row sm:items-center justify-between border-t border-white/5 pt-4 gap-4 animate-fade-in">
              <p className="text-green-400 font-bold text-sm flex items-center gap-1.5">
                <Check className="w-4 h-4 text-green-400" />
                <span>Phase 5 đã hoàn thành — Kịch bản đã được xác nhận!</span>
              </p>
              {onNextPhase && (
                <button
                  onClick={onNextPhase}
                  className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-green-600/20 cursor-pointer self-end sm:self-auto"
                >
                  <span>Tiếp tục Phase 6 — Compliance Guard</span>
                  <ChevronRight className="w-4 h-4" />
                </button>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

// ─── Segment Card ─────────────────────────────────────────────────────────────

function SegmentCard({
  segment,
  isEditing,
  instruction,
  onEditToggle,
  onInstructionChange,
  onRegen,
  isLoading,
}: {
  readonly segment: ScriptSegment;
  readonly isEditing: boolean;
  readonly instruction: string;
  readonly onEditToggle: () => void;
  readonly onInstructionChange: (v: string) => void;
  readonly onRegen: () => void;
  readonly isLoading: boolean;
}) {
  const colorClass = SEGMENT_ROLE_COLORS[segment.role] ?? "bg-slate-900 text-slate-300 border border-white/10";
  return (
    <div className="bg-slate-950/40 border border-white/5 rounded-xl p-4 hover:border-purple-500/20 hover:border transition duration-200 space-y-3">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <span className={`text-[9px] font-bold uppercase px-2 py-0.5 rounded ${colorClass}`}>
            #{segment.index + 1} {segment.role.toUpperCase()}
          </span>
          <span className="text-[10px] text-slate-400 bg-slate-900/60 border border-white/5 px-1.5 py-0.5 rounded flex items-center gap-1">
            <Clock className="w-3 h-3 text-slate-500" />
            {segment.estimated_seconds}s
          </span>
          <span className="text-[10px] text-slate-400 italic">Tone: {segment.emotion}</span>
        </div>
        <button
          onClick={onEditToggle}
          className="text-xs text-purple-400 hover:text-purple-300 transition font-semibold cursor-pointer flex items-center gap-1 bg-purple-500/10 hover:bg-purple-500/20 border border-purple-500/20 rounded-lg px-2.5 py-1"
        >
          {isEditing ? "Hủy" : (
            <>
              <RefreshCw className="w-3 h-3" />
              <span>Viết lại đoạn này</span>
            </>
          )}
        </button>
      </div>
      <p className="text-xs text-white leading-relaxed bg-slate-950/30 p-3 rounded-lg border border-white/5">{segment.text}</p>
      <p className="text-[10px] text-slate-400 flex items-center gap-1.5">🎬 <span className="font-semibold text-slate-300">Visual Hint:</span> {segment.visual_hint}</p>
      
      {isEditing && (
        <div className="mt-3 flex gap-2 animate-fade-in">
          <input
            className="flex-1 bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
            placeholder="Mô tả yêu cầu chỉnh sửa (Ví dụ: 'Vui vẻ hơn', 'Nhấn mạnh tính năng dưỡng ẩm'...)"
            value={instruction}
            onChange={(e) => onInstructionChange(e.target.value)}
          />
          <button
            onClick={onRegen}
            disabled={isLoading || !instruction.trim()}
            className="px-4 py-2 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-bold rounded-xl transition cursor-pointer flex items-center gap-1 shadow-lg shadow-purple-600/20"
          >
            {isLoading ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <span>Gửi</span>
            )}
          </button>
        </div>
      )}
    </div>
  );
}

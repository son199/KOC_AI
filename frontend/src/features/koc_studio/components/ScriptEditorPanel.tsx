import { useState } from "react";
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
} from "../hooks/useScriptEngine";

// ─── Types ───────────────────────────────────────────────────────────────────

interface Props {
  readonly kocId: string;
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
  hook: "bg-purple-100 text-purple-800",
  problem: "bg-red-100 text-red-800",
  solution: "bg-blue-100 text-blue-800",
  proof: "bg-green-100 text-green-800",
  demo: "bg-yellow-100 text-yellow-800",
  objection: "bg-orange-100 text-orange-800",
  cta: "bg-pink-100 text-pink-800",
};

const SCORE_COLOR = (score: number) => {
  if (score >= 80) return "text-green-600";
  if (score >= 60) return "text-yellow-600";
  return "text-red-600";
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

export function ScriptEditorPanel({ kocId }: Props) {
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

  const generateMutation = useGenerateScript(kocId);
  const scoreMutation = useScoreScript(kocId);
  const regenMutation = useRegenerateSegment(kocId);
  const confirmMutation = useConfirmScript(kocId);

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
    const req: GenerateScriptRequest = {
      product: buildProduct(),
      duration_seconds: duration,
      platform,
      script_goal: goal,
      strict_compliance: strictCompliance,
    };
    try {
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
      await confirmMutation.mutateAsync({
        scriptFilename: savedFilename,
        scoreReport,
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

  return (
    <div className="space-y-6 p-4">
      <h2 className="text-xl font-semibold text-gray-800">Phase 5 — Script Engine</h2>

      {/* Product Info Form */}
      <section className="bg-white rounded-xl border p-4 space-y-3 shadow-sm">
        <h3 className="font-semibold text-gray-700">Product Info</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label htmlFor="product-name" className="text-sm text-gray-600">Product Name *</label>
            <input
              id="product-name"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
              value={product.product_name}
              onChange={(e) => setProduct((p) => ({ ...p, product_name: e.target.value }))}
              placeholder="e.g. Kem dưỡng ẩm XYZ"
            />
          </div>
          <div>
            <label htmlFor="product-category" className="text-sm text-gray-600">Product Category *</label>
            <input
              id="product-category"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
              value={product.product_category}
              onChange={(e) => setProduct((p) => ({ ...p, product_category: e.target.value }))}
              placeholder="e.g. skincare"
            />
          </div>
          <div>
            <label htmlFor="product-url" className="text-sm text-gray-600">Product URL</label>
            <input
              id="product-url"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
              value={product.product_url ?? ""}
              onChange={(e) => setProduct((p) => ({ ...p, product_url: e.target.value }))}
              placeholder="https://..."
            />
          </div>
          <div>
            <label htmlFor="product-price" className="text-sm text-gray-600">Price</label>
            <input
              id="product-price"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
              value={product.price_text ?? ""}
              onChange={(e) => setProduct((p) => ({ ...p, price_text: e.target.value }))}
              placeholder="e.g. 299.000 VNĐ"
            />
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label htmlFor="key-features" className="text-sm text-gray-600">Key Features (comma-separated)</label>
            <input
              id="key-features"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
              value={featuresText}
              onChange={(e) => setFeaturesText(e.target.value)}
              placeholder="dưỡng ẩm, không nhờn, chiết xuất thiên nhiên"
            />
          </div>
          <div>
            <label htmlFor="pain-points" className="text-sm text-gray-600">Pain Points (comma-separated)</label>
            <input
              id="pain-points"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
              value={painPointsText}
              onChange={(e) => setPainPointsText(e.target.value)}
              placeholder="da khô, bong tróc, mất nước"
            />
          </div>
          <div>
            <label htmlFor="objections" className="text-sm text-gray-600">Objections (comma-separated)</label>
            <input
              id="objections"
              className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
              value={objectionsText}
              onChange={(e) => setObjectionsText(e.target.value)}
              placeholder="giá cao, chưa thử, ngại thay đổi"
            />
          </div>
        </div>
        <div>
          <label htmlFor="user-notes" className="text-sm text-gray-600">User Notes (optional context for Gemini)</label>
          <textarea
            id="user-notes"
            className="w-full mt-1 border rounded-lg px-3 py-2 text-sm"
            rows={2}
            value={product.user_notes ?? ""}
            onChange={(e) => setProduct((p) => ({ ...p, user_notes: e.target.value }))}
            placeholder="Thêm bất kỳ thông tin bổ sung nào..."
          />
        </div>
      </section>

      {/* Video Settings */}
      <section className="bg-white rounded-xl border p-4 space-y-3 shadow-sm">
        <h3 className="font-semibold text-gray-700">Video Settings</h3>
        <div className="flex flex-wrap gap-4 items-end">
          <div>
            <label htmlFor="platform-select" className="text-sm text-gray-600">Platform</label>
            <select
              id="platform-select"
              className="block mt-1 border rounded-lg px-3 py-2 text-sm"
              value={platform}
              onChange={(e) => setPlatform(e.target.value as Platform)}
            >
              {PLATFORMS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="goal-select" className="text-sm text-gray-600">Script Goal</label>
            <select
              id="goal-select"
              className="block mt-1 border rounded-lg px-3 py-2 text-sm"
              value={goal}
              onChange={(e) => setGoal(e.target.value as ScriptGoal)}
            >
              {GOALS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="duration-range" className="text-sm text-gray-600">Duration (seconds)</label>
            <input
              id="duration-range"
              type="range"
              min={15}
              max={90}
              step={5}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="block mt-1 w-36"
            />
            <span className="text-xs text-gray-500">{duration}s</span>
          </div>
          <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer">
            <input
              type="checkbox"
              checked={strictCompliance}
              onChange={(e) => setStrictCompliance(e.target.checked)}
              className="rounded"
            />
            <span>Strict Compliance</span>
          </label>
        </div>
        <button
          onClick={handleGenerate}
          disabled={isLoading || !product.product_name || !product.product_category}
          className="mt-2 px-5 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {generateMutation.isPending ? "⏳ Generating..." : "✨ Generate Script"}
        </button>
      </section>

      {/* Error */}
      {errorMsg && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-4 py-3 text-sm">
          {errorMsg}
        </div>
      )}

      {/* Script Output */}
      {script && (
        <section className="bg-white rounded-xl border p-4 space-y-4 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-gray-700">
              📄 {script.title}
              <span className="ml-2 text-sm font-normal text-gray-500">
                ~{script.total_estimated_seconds}s
              </span>
            </h3>
          </div>

          {/* Compliance & evidence warnings */}
          {script.compliance_notes.length > 0 && (
            <div className="bg-yellow-50 border border-yellow-200 rounded-lg px-3 py-2 text-xs text-yellow-800 space-y-1">
              <p className="font-medium">Compliance Notes:</p>
              {script.compliance_notes.map((n) => (
                <p key={n}>• {n}</p>
              ))}
            </div>
          )}
          {script.missing_evidence_warnings.length > 0 && (
            <div className="bg-orange-50 border border-orange-200 rounded-lg px-3 py-2 text-xs text-orange-800 space-y-1">
              <p className="font-medium">Missing Evidence Warnings:</p>
              {script.missing_evidence_warnings.map((w) => (
                <p key={w}>• {w}</p>
              ))}
            </div>
          )}

          {/* Segments */}
          <div className="space-y-2">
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
          <details className="text-sm">
            <summary className="cursor-pointer text-gray-500 hover:text-gray-700">
              Full Script Text
            </summary>
            <pre className="mt-2 bg-gray-50 border rounded-lg p-3 whitespace-pre-wrap text-xs text-gray-700">
              {script.full_script}
            </pre>
          </details>

          <div className="grid grid-cols-2 gap-2 text-sm text-gray-700">
            <div className="bg-purple-50 rounded-lg p-2">
              <p className="font-medium text-purple-700">Hook</p>
              <p>{script.hook}</p>
            </div>
            <div className="bg-pink-50 rounded-lg p-2">
              <p className="font-medium text-pink-700">CTA</p>
              <p>{script.cta}</p>
            </div>
          </div>
        </section>
      )}

      {/* Score Report */}
      {scoreReport && (
        <section className="bg-white rounded-xl border p-4 shadow-sm">
          <h3 className="font-semibold text-gray-700 mb-3">📊 Script Score</h3>
          <div className="grid grid-cols-3 md:grid-cols-6 gap-2 text-center text-sm mb-3">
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
              <div key={label} className="rounded-lg border p-2">
                <p className="text-xs text-gray-500">{label}</p>
                <p className={`text-xl font-bold ${SCORE_COLOR(score)}`}>{score}</p>
              </div>
            ))}
          </div>
          {scoreReport.issues.length > 0 && (
            <div className="bg-red-50 rounded-lg p-3 mb-2 text-xs text-red-700 space-y-1">
              <p className="font-medium">Issues:</p>
              {scoreReport.issues.map((issue) => (
                <p key={issue}>• {issue}</p>
              ))}
            </div>
          )}
          {scoreReport.suggestions.length > 0 && (
            <div className="bg-blue-50 rounded-lg p-3 text-xs text-blue-700 space-y-1">
              <p className="font-medium">Suggestions:</p>
              {scoreReport.suggestions.map((suggestion) => (
                <p key={suggestion}>• {suggestion}</p>
              ))}
            </div>
          )}

          {!confirmed && scoreReport.overall_score >= 60 && savedFilename && (
            <button
              onClick={handleConfirm}
              disabled={confirmMutation.isPending}
              className="mt-3 px-5 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50"
            >
              {confirmMutation.isPending ? "⏳ Confirming..." : "✅ Confirm Script (Complete Phase 5)"}
            </button>
          )}
          {confirmed && (
            <p className="mt-3 text-green-600 font-medium text-sm">
              ✅ Phase 5 completed — Script confirmed!
            </p>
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
  const colorClass = SEGMENT_ROLE_COLORS[segment.role] ?? "bg-gray-100 text-gray-700";
  return (
    <div className="border rounded-lg p-3 space-y-1">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${colorClass}`}>
            #{segment.index + 1} {segment.role.toUpperCase()}
          </span>
          <span className="text-xs text-gray-400">{segment.estimated_seconds}s</span>
          <span className="text-xs text-gray-400 italic">{segment.emotion}</span>
        </div>
        <button
          onClick={onEditToggle}
          className="text-xs text-blue-500 hover:underline"
        >
          {isEditing ? "Cancel" : "✏️ Regen"}
        </button>
      </div>
      <p className="text-sm text-gray-800">{segment.text}</p>
      <p className="text-xs text-gray-400">🎬 {segment.visual_hint}</p>
      {isEditing && (
        <div className="mt-2 flex gap-2">
          <input
            className="flex-1 border rounded-lg px-3 py-1.5 text-sm"
            placeholder="Instruction for Gemini (e.g. 'Make it funnier', 'Add product feature mention')"
            value={instruction}
            onChange={(e) => onInstructionChange(e.target.value)}
          />
          <button
            onClick={onRegen}
            disabled={isLoading || !instruction.trim()}
            className="px-3 py-1.5 bg-blue-500 text-white text-sm rounded-lg hover:bg-blue-600 disabled:opacity-50"
          >
            {isLoading ? "..." : "Go"}
          </button>
        </div>
      )}
    </div>
  );
}

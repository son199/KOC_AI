import { useEffect, useRef, useState } from "react";
import type { KOCProfileResponse, BackgroundStyle, CaptionStyle } from "@/types/koc";
import {
  buildTestVideoUrl,
  useConfirmTestVideo,
  useGenerateTestVideo,
  useTestVideoManifest,
  useVideoTaskStatus,
} from "../hooks/useVideoPreview";

interface Props {
  readonly kocId: string;
  readonly koc: KOCProfileResponse;
  readonly onNextPhase?: () => void;
}

const BACKGROUND_STYLES: { value: BackgroundStyle; label: string }[] = [
  { value: "studio", label: "Studio (blurred bg)" },
  { value: "gradient", label: "Gradient tối" },
  { value: "lifestyle", label: "Lifestyle" },
  { value: "clean_product", label: "Clean product" },
];

const CAPTION_STYLES: { value: CaptionStyle; label: string }[] = [
  { value: "tiktok", label: "TikTok (bold trắng)" },
  { value: "minimal", label: "Minimal" },
  { value: "bold", label: "Bold vàng" },
  { value: "clean", label: "Clean" },
];

const PHASE_LABELS: Record<string, string> = {
  phase_2: "Visual Identity",
  phase_3: "Voice Identity",
  phase_5: "Script Engine",
  phase_6: "Compliance Guard",
};

// ── Readiness Checklist ──────────────────────────────────────────────────────

function ReadinessChecklist({
  phaseStatus,
}: {
  readonly phaseStatus: Record<string, string>;
}) {
  const required = Object.keys(PHASE_LABELS);
  return (
    <div className="mb-6">
      <h3 className="text-sm font-semibold text-gray-700 mb-2">
        Kiểm tra điều kiện
      </h3>
      <ul className="space-y-1">
        {required.map((phase) => {
          const passed = phaseStatus[phase] === "passed";
          return (
            <li key={phase} className="flex items-center gap-2 text-sm">
              {passed ? (
                <span className="text-green-500">✓</span>
              ) : (
                <span className="text-red-400">✗</span>
              )}
              <span className={passed ? "text-green-700" : "text-red-500"}>
                {PHASE_LABELS[phase]}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// ── Render progress bar ──────────────────────────────────────────────────────

function FakeProgressBar({ active }: { readonly active: boolean }) {
  const [progress, setProgress] = useState(0);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!active) {
      setProgress(0);
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }
    setProgress(0);
    let current = 0;
    intervalRef.current = setInterval(() => {
      current = Math.min(current + Math.random() * 2, 90);
      setProgress(current);
    }, 1500);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [active]);

  if (!active) return null;

  return (
    <div className="my-4">
      <div className="flex justify-between text-xs text-gray-500 mb-1">
        <span>Đang render video...</span>
        <span>{progress.toFixed(0)}%</span>
      </div>
      <div className="w-full bg-gray-200 rounded-full h-2">
        <div
          className="bg-indigo-500 h-2 rounded-full transition-all duration-1000"
          style={{ width: `${progress}%` }}
        />
      </div>
      <p className="text-xs text-gray-400 mt-1">Ước tính ~2 phút</p>
    </div>
  );
}

// ── Main Component ───────────────────────────────────────────────────────────

export function VideoPreviewPanel({ kocId, koc, onNextPhase }: Props) {
  const phaseStatus = koc.phase_status ?? {};
  const phase7Passed = phaseStatus["phase_7"] === "passed";

  const prerequisitesMet = ["phase_2", "phase_3", "phase_5", "phase_6"].every(
    (p) => phaseStatus[p] === "passed",
  );

  // ── Form state ────────────────────────────────────────────────────────────
  const [backgroundStyle, setBackgroundStyle] =
    useState<BackgroundStyle>("studio");
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>("tiktok");
  const [durationLimit, setDurationLimit] = useState(45);

  // ── Task polling state ────────────────────────────────────────────────────
  const [taskId, setTaskId] = useState<string | null>(null);
  const [renderError, setRenderError] = useState<string | null>(null);
  const [renderSuccess, setRenderSuccess] = useState(false);

  // ── Hooks ─────────────────────────────────────────────────────────────────
  const generateMutation = useGenerateTestVideo(kocId);
  const confirmMutation = useConfirmTestVideo(kocId);

  const taskQuery = useVideoTaskStatus(kocId, taskId);
  const manifestQuery = useTestVideoManifest(
    kocId,
    renderSuccess || !!koc.asset_paths?.["koc_test_video"],
  );

  // ── React to task status ──────────────────────────────────────────────────
  useEffect(() => {
    const data = taskQuery.data;
    if (!data) return;
    if (data.status === "SUCCESS") {
      setRenderSuccess(true);
      setTaskId(null);
      manifestQuery.refetch();
    } else if (data.status === "FAILURE") {
      setRenderError(data.error ?? "Render thất bại");
      setTaskId(null);
    }
  }, [taskQuery.data]);

  // ── Handlers ─────────────────────────────────────────────────────────────
  const handleGenerate = () => {
    setRenderError(null);
    setRenderSuccess(false);
    generateMutation.mutate(
      {
        use_confirmed_script: true,
        background_style: backgroundStyle,
        caption_style: captionStyle,
        duration_limit_seconds: durationLimit,
      },
      {
        onSuccess: (res) => setTaskId(res.task_id),
        onError: (e) =>
          setRenderError(
            e instanceof Error ? e.message : JSON.stringify(e),
          ),
      },
    );
  };

  const handleConfirm = () => {
    confirmMutation.mutate(
      { accepted: true, note: null },
      {
        onError: (e) =>
          setRenderError(
            e instanceof Error ? e.message : JSON.stringify(e),
          ),
      },
    );
  };

  const isPolling = !!taskId && !renderSuccess;
  const hasVideo = !!koc.asset_paths?.["koc_test_video"];

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-6 p-4">
      <h2 className="text-lg font-semibold text-gray-800">
        Phase 7 — KOC Test Video
      </h2>

      {/* Prerequisites */}
      <ReadinessChecklist phaseStatus={phaseStatus} />

      {!prerequisitesMet && (
        <div className="rounded-md bg-yellow-50 border border-yellow-200 p-3 text-sm text-yellow-700">
          Hoàn thành Phase 2, 3, 5, 6 trước khi tạo test video.
        </div>
      )}

      {/* Settings */}
      <div className="grid grid-cols-2 gap-4">
        {/* Background style */}
        <div>
          <label htmlFor="bg-style-select" className="block text-sm font-medium text-gray-700 mb-1">
            Nền video
          </label>
          <select
            id="bg-style-select"
            value={backgroundStyle}
            onChange={(e) => setBackgroundStyle(e.target.value as BackgroundStyle)}
            disabled={!prerequisitesMet || isPolling}
            className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm disabled:opacity-50"
          >
            {BACKGROUND_STYLES.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Caption style */}
        <div>
          <label htmlFor="caption-style-select" className="block text-sm font-medium text-gray-700 mb-1">
            Kiểu caption
          </label>
          <select
            id="caption-style-select"
            value={captionStyle}
            onChange={(e) => setCaptionStyle(e.target.value as CaptionStyle)}
            disabled={!prerequisitesMet || isPolling}
            className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm disabled:opacity-50"
          >
            {CAPTION_STYLES.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Duration */}
        <div className="col-span-2">
          <label htmlFor="duration-range" className="block text-sm font-medium text-gray-700 mb-1">
            Giới hạn thời lượng: <span className="font-bold">{durationLimit}s</span>
          </label>
          <input
            id="duration-range"
            type="range"
            min={15}
            max={90}
            step={5}
            value={durationLimit}
            onChange={(e) => setDurationLimit(Number(e.target.value))}
            disabled={!prerequisitesMet || isPolling}
            className="w-full disabled:opacity-50"
          />
          <div className="flex justify-between text-xs text-gray-400 mt-0.5">
            <span>15s</span>
            <span>90s</span>
          </div>
        </div>
      </div>

      {/* Generate button */}
      <button
        type="button"
        onClick={handleGenerate}
        disabled={!prerequisitesMet || isPolling || generateMutation.isPending}
        className="w-full rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white
                   hover:bg-indigo-700 disabled:opacity-50 transition-colors"
      >
        {generateMutation.isPending
          ? "Đang gửi yêu cầu..."
          : isPolling
            ? "Đang render..."
            : "Render KOC Test Video"}
      </button>

      {/* Progress */}
      <FakeProgressBar active={isPolling} />

      {/* Error */}
      {renderError && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {renderError}
        </div>
      )}

      {/* Video player */}
      {hasVideo && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-gray-700">Preview video</h3>
          <div className="flex justify-center">
            <video
              controls
              className="rounded-xl shadow-md"
              style={{ maxHeight: 500, aspectRatio: "9/16", background: "#000" }}
              src={buildTestVideoUrl(kocId)}
              key={kocId}
            >
              Trình duyệt của bạn không hỗ trợ video.
            </video>
          </div>
          <a
            href={buildTestVideoUrl(kocId)}
            download="koc_test_video.mp4"
            className="block text-center text-sm text-indigo-600 underline"
          >
            Tải xuống MP4
          </a>
        </div>
      )}

      {/* Manifest info */}
      {manifestQuery.data && (
        <div className="rounded-md bg-gray-50 border border-gray-200 p-3 text-xs text-gray-600 space-y-0.5">
          <p>
            <span className="font-medium">Thời lượng:</span>{" "}
            {manifestQuery.data.duration_seconds.toFixed(1)}s
          </p>
          <p>
            <span className="font-medium">Độ phân giải:</span>{" "}
            {manifestQuery.data.resolution}
          </p>
          <p>
            <span className="font-medium">Caption:</span>{" "}
            {manifestQuery.data.caption_path.split(/[/\\]/).at(-1)}
          </p>
        </div>
      )}

      {/* Confirm */}
      {hasVideo && !phase7Passed && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={confirmMutation.isPending}
          className="w-full rounded bg-green-600 px-4 py-2 text-sm font-medium text-white
                     hover:bg-green-700 disabled:opacity-50 transition-colors"
        >
          {confirmMutation.isPending
            ? "Đang xác nhận..."
            : "KOC này đã sẵn sàng — Xác nhận Phase 7"}
        </button>
      )}

      {/* Phase 7 passed badge */}
      {phase7Passed && (
        <div className="rounded-md bg-green-50 border border-green-200 p-4 text-sm text-green-700 font-medium flex items-center justify-between">
          <span>✓ Phase 7 đã hoàn thành — KOC Test Video sẵn sàng</span>
          {onNextPhase && (
            <button
              type="button"
              onClick={onNextPhase}
              className="bg-green-600 hover:bg-green-700 text-white rounded-lg px-4 py-1.5 text-xs font-bold transition cursor-pointer"
            >
              Tiếp tục Phase 8 — KOC Package Export
            </button>
          )}
        </div>
      )}
    </div>
  );
}

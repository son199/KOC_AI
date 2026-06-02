import { useState } from "react";
import type { KOCProfileResponse } from "@/types/koc";
import {
  buildPackageJsonUrl,
  buildPackageZipUrl,
  useBuildPackage,
  useMarkPackageReady,
  usePackageReadiness,
} from "../hooks/usePackageExport";

interface Props {
  readonly kocId: string;
  readonly koc: KOCProfileResponse;
}

// ── Phase display config ─────────────────────────────────────────────────────

const ALL_PHASES: { key: string; label: string }[] = [
  { key: "phase_2", label: "Visual Identity" },
  { key: "phase_3", label: "Voice Identity" },
  { key: "phase_4", label: "Sales Brain" },
  { key: "phase_5", label: "Script Engine" },
  { key: "phase_6", label: "Compliance Guard" },
  { key: "phase_7", label: "KOC Test Video" },
];

const REQUIRED_ASSETS: { key: string; label: string }[] = [
  { key: "main_koc_reference", label: "Ảnh KOC tham chiếu" },
  { key: "sample_voice", label: "Giọng nói mẫu" },
  { key: "sales_brain", label: "Sales Brain JSON" },
  { key: "test_review_script", label: "Script Review đã xác nhận" },
  { key: "koc_test_video", label: "Test Video MP4" },
];

// ── Sub-components ────────────────────────────────────────────────────────────

function PhaseChecklist({
  phaseStatus,
}: {
  readonly phaseStatus: Record<string, string>;
}) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 mb-2">Trạng thái Phase</h3>
      <ul className="space-y-1">
        {ALL_PHASES.map(({ key, label }) => {
          const passed = phaseStatus[key] === "passed";
          return (
            <li key={key} className="flex items-center gap-2 text-sm">
              <span className={passed ? "text-green-500" : "text-red-400"}>
                {passed ? "✓" : "✗"}
              </span>
              <span className={passed ? "text-green-700" : "text-red-500"}>
                {label}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function AssetChecklist({
  assetPaths,
}: {
  readonly assetPaths: Record<string, string>;
}) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 mb-2">Asset cần thiết</h3>
      <ul className="space-y-1">
        {REQUIRED_ASSETS.map(({ key, label }) => {
          const present = !!assetPaths[key];
          return (
            <li key={key} className="flex items-center gap-2 text-sm">
              <span className={present ? "text-green-500" : "text-red-400"}>
                {present ? "✓" : "✗"}
              </span>
              <span className={present ? "text-green-700" : "text-red-500"}>
                {label}
              </span>
              {present && (
                <span className="text-xs text-gray-400 truncate max-w-[140px]">
                  {assetPaths[key]}
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// ── Mark-ready button with extracted label logic ──────────────────────────────

function MarkReadyButton({
  isReady,
  isPending,
  onClick,
}: {
  readonly isReady: boolean;
  readonly isPending: boolean;
  readonly onClick: () => void;
}) {
  let label: string;
  if (isPending) {
    label = "Đang xác nhận...";
  } else if (isReady) {
    label = "Đánh dấu KOC sẵn sàng xuất — Hoàn thành Phase 8";
  } else {
    label = "Chưa đủ điều kiện để đánh dấu sẵn sàng";
  }
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!isReady || isPending}
      className="w-full rounded bg-green-600 px-4 py-2 text-sm font-medium text-white
                 hover:bg-green-700 disabled:opacity-50 transition-colors"
    >
      {label}
    </button>
  );
}

// ── Main Component ────────────────────────────────────────────────────────────

export function FinalReadinessPanel({ kocId, koc }: Props) {
  const phaseStatus = koc.phase_status ?? {};
  const assetPaths = koc.asset_paths ?? {};
  const phase8Passed = phaseStatus["phase_8"] === "passed";

  const [buildError, setBuildError] = useState<string | null>(null);
  const [markError, setMarkError] = useState<string | null>(null);
  const [builtSuccess, setBuiltSuccess] = useState(false);

  const readinessQuery = usePackageReadiness(kocId);
  const buildMutation = useBuildPackage(kocId);
  const markReadyMutation = useMarkPackageReady(kocId);

  const readiness = readinessQuery.data;
  const isReady = readiness?.ready ?? false;
  const missingItems = readiness?.missing_items ?? [];

  const handleBuild = () => {
    setBuildError(null);
    setBuiltSuccess(false);
    buildMutation.mutate(undefined, {
      onSuccess: () => {
        setBuiltSuccess(true);
        readinessQuery.refetch();
      },
      onError: (e) =>
        setBuildError(e instanceof Error ? e.message : JSON.stringify(e)),
    });
  };

  const handleMarkReady = () => {
    setMarkError(null);
    markReadyMutation.mutate(undefined, {
      onError: (e) =>
        setMarkError(e instanceof Error ? e.message : JSON.stringify(e)),
    });
  };

  return (
    <div className="space-y-6 p-4">
      <h2 className="text-lg font-semibold text-gray-800">
        Phase 8 — KOC Package Export
      </h2>

      {/* Phase + asset checklists */}
      <div className="grid grid-cols-2 gap-6">
        <PhaseChecklist phaseStatus={phaseStatus} />
        <AssetChecklist assetPaths={assetPaths} />
      </div>

      {/* Missing items from server-side validation */}
      {readiness && missingItems.length > 0 && (
        <div className="rounded-md bg-yellow-50 border border-yellow-200 p-3">
          <p className="text-sm font-medium text-yellow-800 mb-1">
            Còn thiếu ({missingItems.length} mục):
          </p>
          <ul className="text-xs text-yellow-700 space-y-0.5 list-disc list-inside">
            {missingItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Build package button */}
      <button
        type="button"
        onClick={handleBuild}
        disabled={buildMutation.isPending}
        className="w-full rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white
                   hover:bg-indigo-700 disabled:opacity-50 transition-colors"
      >
        {buildMutation.isPending ? "Đang build package..." : "Build KOC Package JSON"}
      </button>

      {buildError && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {buildError}
        </div>
      )}

      {builtSuccess && (
        <div className="rounded-md bg-green-50 border border-green-200 p-3 text-sm text-green-700">
          ✓ Package JSON đã được build thành công.
        </div>
      )}

      {/* Download buttons */}
      {builtSuccess || readiness?.package_path ? (
        <div className="flex gap-3">
          <a
            href={buildPackageJsonUrl(kocId)}
            download={`koc_${kocId}_package.json`}
            className="flex-1 rounded border border-indigo-300 px-4 py-2 text-sm font-medium
                       text-indigo-700 text-center hover:bg-indigo-50 transition-colors"
          >
            Tải JSON
          </a>
          <a
            href={buildPackageZipUrl(kocId)}
            download={`koc_${kocId}_export.zip`}
            className="flex-1 rounded border border-indigo-300 px-4 py-2 text-sm font-medium
                       text-indigo-700 text-center hover:bg-indigo-50 transition-colors"
          >
            Tải ZIP (toàn bộ)
          </a>
        </div>
      ) : null}

      {/* Mark ready */}
      {!phase8Passed && (
        <MarkReadyButton
          isReady={isReady}
          isPending={markReadyMutation.isPending}
          onClick={handleMarkReady}
        />
      )}

      {markError && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {markError}
        </div>
      )}

      {/* Phase 8 passed badge */}
      {phase8Passed && (
        <div className="rounded-md bg-green-50 border border-green-300 p-4 text-center space-y-1">
          <p className="text-lg font-bold text-green-700">KOC đã hoàn thiện</p>
          <p className="text-sm text-green-600">
            Tất cả 8 phases đã passed. KOC sẵn sàng triển khai.
          </p>
        </div>
      )}
    </div>
  );
}

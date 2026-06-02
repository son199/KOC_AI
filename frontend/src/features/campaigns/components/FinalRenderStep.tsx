import type { CampaignResponse } from "../../../types/koc";
import { buildFinalVideoUrl } from "../hooks/useCampaign";

function buildReportRows(report: Record<string, unknown>): [string, string][] {
  const rows: [string, string][] = [];
  const durSec = report.duration_seconds;
  if (durSec != null) rows.push(["Duration", `${(durSec as number).toFixed(1)}s`]);
  if (typeof report.resolution === "string") rows.push(["Resolution", report.resolution]);
  if (report.clips_count != null) rows.push(["Clips", `${report.clips_count as number}`]);
  if (typeof report.encoder === "string") rows.push(["Encoder", report.encoder]);
  return rows;
}

interface FinalRenderStepProps {
  readonly campaign: CampaignResponse | null | undefined;
  readonly isRendering: boolean;
  readonly renderError: string | null;
  readonly onRender: () => void;
}

export function FinalRenderStep({
  campaign,
  isRendering,
  renderError,
  onRender,
}: FinalRenderStepProps) {
  const isCompleted = campaign?.status === "completed";
  const hasVideo = !!campaign?.asset_paths?.final_video;
  const renderReport = campaign?.render_report ?? {};

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-gray-800">Final Render</h3>
        {isCompleted && (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-green-100 text-green-700 text-xs font-semibold">
            ✓ Completed
          </span>
        )}
      </div>

      {renderError && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {renderError}
        </div>
      )}

      {/* Render button */}
      {!isCompleted && (
        <button
          type="button"
          onClick={onRender}
          disabled={isRendering}
          className="w-full py-3 bg-indigo-600 text-white font-semibold rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
        >
          {isRendering ? "Rendering…" : "Render Final Video"}
        </button>
      )}

      {/* Render report */}
      {isCompleted && Object.keys(renderReport).length > 0 && (
        <div className="rounded-lg border border-gray-200 divide-y divide-gray-100">
          {buildReportRows(renderReport).map(([label, value]) => (
              <div key={String(label)} className="flex justify-between px-4 py-2.5 text-sm">
                <span className="text-gray-500">{label}</span>
                <span className="font-medium text-gray-800">{value}</span>
              </div>
            ))}
        </div>
      )}

      {/* Warnings */}
      {Array.isArray(renderReport.warnings) && (renderReport.warnings as string[]).length > 0 && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 space-y-1">
          <p className="text-xs font-medium text-amber-600 uppercase">Warnings</p>
          {(renderReport.warnings as string[]).map((w) => (
            <p key={w} className="text-xs text-amber-700">{w}</p>
          ))}
        </div>
      )}

      {/* Download button */}
      {hasVideo && campaign && (
        <a
          href={buildFinalVideoUrl(campaign.id)}
          download={`campaign_${campaign.id}_final.mp4`}
          className="flex items-center justify-center gap-2 w-full py-3 bg-green-600 text-white font-semibold rounded-lg hover:bg-green-700 text-sm"
        >
          ↓ Download Final Video
        </a>
      )}
    </div>
  );
}

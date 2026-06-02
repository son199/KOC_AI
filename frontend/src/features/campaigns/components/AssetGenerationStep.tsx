import type { CampaignResponse } from "../../../types/koc";

type AssetStage = "images" | "clips" | "audio";

interface StageConfig {
  key: AssetStage;
  label: string;
  description: string;
  requiredStatus: string;
  doneStatus: string[];
}

const STAGES: readonly StageConfig[] = [
  {
    key: "images",
    label: "Scene Images",
    description: "Generate one image per scene using Google Flow.",
    requiredStatus: "scene_planned",
    doneStatus: ["images_generated", "images_partial", "clips_generated", "clips_partial", "audio_done", "completed"],
  },
  {
    key: "clips",
    label: "Scene Video Clips",
    description: "Convert each scene image to a short video clip using Grok.",
    requiredStatus: "images_generated",
    doneStatus: ["clips_generated", "clips_partial", "audio_done", "completed"],
  },
  {
    key: "audio",
    label: "Voiceover & Subtitles",
    description: "Generate campaign voiceover and SRT subtitles.",
    requiredStatus: "clips_generated",
    doneStatus: ["audio_done", "completed"],
  },
];

type StepStatus = "pending" | "running" | "success" | "failed";

function resolveStepStatus(
  stage: StageConfig,
  campaignStatus: string,
  isRunning: boolean,
): StepStatus {
  if (stage.doneStatus.includes(campaignStatus)) return "success";
  if (isRunning) return "running";
  if (campaignStatus === stage.requiredStatus) return "pending";
  if (campaignStatus.includes("partial") && stage.key === "images") return "failed";
  return "pending";
}

const STATUS_ICON: Record<StepStatus, string> = {
  pending: "○",
  running: "⟳",
  success: "✓",
  failed: "✗",
};

const STATUS_CLASS: Record<StepStatus, string> = {
  pending: "text-gray-400",
  running: "text-blue-500 animate-spin",
  success: "text-green-600",
  failed: "text-red-500",
};

interface AssetGenerationStepProps {
  readonly campaign: CampaignResponse | null | undefined;
  readonly runningStage: AssetStage | null;
  readonly stageError: string | null;
  readonly onGenerate: (stage: AssetStage) => void;
}

export function AssetGenerationStep({
  campaign,
  runningStage,
  stageError,
  onGenerate,
}: AssetGenerationStepProps) {
  const campaignStatus = campaign?.status ?? "";

  return (
    <div className="space-y-5">
      <h3 className="text-base font-semibold text-gray-800">Asset Generation</h3>

      {stageError && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {stageError}
        </div>
      )}

      <div className="space-y-4">
        {STAGES.map((stage) => {
          const isRunning = runningStage === stage.key;
          const stepStatus = resolveStepStatus(stage, campaignStatus, isRunning);
          const canStart =
            stepStatus === "pending" || stepStatus === "failed";

          return (
            <div
              key={stage.key}
              className="flex items-start gap-4 border border-gray-200 rounded-lg p-4"
            >
              <span
                className={`mt-0.5 text-xl font-bold ${STATUS_CLASS[stepStatus]}`}
                aria-label={stepStatus}
              >
                {STATUS_ICON[stepStatus]}
              </span>
              <div className="flex-1">
                <p className="text-sm font-semibold text-gray-800">{stage.label}</p>
                <p className="text-xs text-gray-500 mt-0.5">{stage.description}</p>
              </div>
              {canStart && (
                <button
                  type="button"
                  onClick={() => onGenerate(stage.key)}
                  disabled={runningStage !== null}
                  className="px-3 py-1.5 bg-indigo-600 text-white text-xs font-medium rounded-lg hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed whitespace-nowrap"
                >
                  {isRunning ? "Running…" : "Start"}
                </button>
              )}
            </div>
          );
        })}
      </div>

      {/* Asset path summary */}
      {campaign?.asset_paths && Object.keys(campaign.asset_paths).length > 0 && (
        <details>
          <summary className="cursor-pointer text-xs font-medium text-gray-500 hover:text-gray-700">
            Asset paths ▾
          </summary>
          <pre className="mt-2 p-3 bg-gray-50 rounded-lg text-xs text-gray-600 overflow-auto max-h-40">
            {JSON.stringify(campaign.asset_paths, null, 2)}
          </pre>
        </details>
      )}
    </div>
  );
}

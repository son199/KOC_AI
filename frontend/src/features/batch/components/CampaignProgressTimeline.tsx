import type { BatchJob } from "../../../types/koc";

interface Props {
  readonly job: BatchJob;
}

const STEP_ROLES: Array<{ key: string; label: string }> = [
  { key: "pending", label: "Queued" },
  { key: "running", label: "Processing" },
  { key: "completed", label: "Done" },
];

type StepState = "done" | "active" | "upcoming";

function getStepState(job: BatchJob, stepKey: string): StepState {
  if (stepKey === "pending") {
    return job.status === "pending" ? "active" : "done";
  }
  if (stepKey === "running") {
    if (job.status === "running") return "active";
    if (job.status === "completed" || job.status === "failed" || job.status === "cancelled") {
      return "done";
    }
    return "upcoming";
  }
  // completed step
  if (job.status === "completed") return "active";
  if (job.status === "failed") return "active";
  return "upcoming";
}

const STEP_CLASSES: Record<StepState, string> = {
  done: "bg-green-500 border-green-500 text-white",
  active: "bg-blue-500 border-blue-500 text-white ring-2 ring-blue-200",
  upcoming: "bg-white border-gray-300 text-gray-400",
};

const LINE_CLASSES: Record<StepState, string> = {
  done: "bg-green-400",
  active: "bg-blue-300",
  upcoming: "bg-gray-200",
};

export default function CampaignProgressTimeline({ job }: Props) {
  const progress = job.progress;
  const total = progress.total ?? 0;
  const done = progress.done ?? 0;
  const failed = progress.failed ?? 0;
  const currentTask = progress.current_task ?? "";

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <h3 className="text-sm font-semibold text-gray-700 mb-4 truncate">
        {job.name}
      </h3>

      {/* Step dots */}
      <div className="flex items-center mb-4">
        {STEP_ROLES.map((step, idx) => {
          const state = getStepState(job, step.key);
          const isLast = idx === STEP_ROLES.length - 1;
          const lineState =
            idx < STEP_ROLES.length - 1 ? getStepState(job, STEP_ROLES[idx + 1].key) : "upcoming";
          return (
            <div key={step.key} className="flex items-center flex-1 last:flex-none">
              <div className="flex flex-col items-center">
                <div
                  className={`w-8 h-8 rounded-full border-2 flex items-center justify-center text-xs font-bold transition-all ${STEP_CLASSES[state]}`}
                >
                  {state === "done" ? "✓" : idx + 1}
                </div>
                <span className="text-[10px] text-gray-500 mt-1 text-center">{step.label}</span>
              </div>
              {!isLast && (
                <div
                  className={`flex-1 h-0.5 mb-4 mx-1 transition-all ${LINE_CLASSES[lineState]}`}
                />
              )}
            </div>
          );
        })}
      </div>

      {/* Progress stats */}
      {total > 0 && (
        <div className="text-xs text-gray-500 space-y-1">
          <div className="flex justify-between">
            <span>Tasks completed</span>
            <span className="font-medium text-gray-700">
              {done}/{total}
            </span>
          </div>
          {failed > 0 && (
            <div className="flex justify-between text-red-500">
              <span>Failed</span>
              <span className="font-medium">{failed}</span>
            </div>
          )}
          {currentTask && (
            <p className="text-[10px] text-gray-400 truncate" title={currentTask}>
              Current: {currentTask}
            </p>
          )}
        </div>
      )}

      {/* Result summary */}
      {job.status === "failed" && job.result.errors && job.result.errors.length > 0 && (
        <div className="mt-2 text-xs text-red-600 bg-red-50 rounded p-2 space-y-0.5">
          {job.result.errors.slice(0, 3).map((err) => (
            <p key={err} className="truncate" title={err}>
              • {err}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

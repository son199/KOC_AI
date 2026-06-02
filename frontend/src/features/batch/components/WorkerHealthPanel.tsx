import type { BatchJob, BatchJobStatus } from "../../../types/koc";

interface Props {
  readonly jobs: BatchJob[];
}

const STATUS_COLOR: Record<BatchJobStatus, string> = {
  pending: "bg-yellow-400",
  running: "bg-blue-500",
  completed: "bg-green-500",
  failed: "bg-red-500",
  cancelled: "bg-gray-400",
};

interface WorkerRow {
  type: string;
  total: number;
  active: number;
  statusBreakdown: Partial<Record<BatchJobStatus, number>>;
}

function buildWorkerRows(jobs: BatchJob[]): WorkerRow[] {
  const byType = new Map<string, BatchJob[]>();
  for (const job of jobs) {
    const list = byType.get(job.job_type) ?? [];
    list.push(job);
    byType.set(job.job_type, list);
  }

  return Array.from(byType.entries()).map(([type, typeJobs]) => {
    const breakdown: Partial<Record<BatchJobStatus, number>> = {};
    for (const job of typeJobs) {
      breakdown[job.status] = (breakdown[job.status] ?? 0) + 1;
    }
    return {
      type,
      total: typeJobs.length,
      active: typeJobs.filter((j) => j.status === "running").length,
      statusBreakdown: breakdown,
    };
  });
}

const ALL_STATUSES: BatchJobStatus[] = [
  "pending",
  "running",
  "completed",
  "failed",
  "cancelled",
];

export default function WorkerHealthPanel({ jobs }: Props) {
  const rows = buildWorkerRows(jobs);

  if (rows.length === 0) {
    return (
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <h3 className="text-sm font-semibold text-gray-700 mb-2">Worker Health</h3>
        <p className="text-gray-400 text-sm">No jobs yet.</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <h3 className="text-sm font-semibold text-gray-700 mb-4">Worker Health by Type</h3>
      <div className="space-y-3">
        {rows.map((row) => (
          <div key={row.type}>
            <div className="flex justify-between items-center mb-1">
              <span className="text-xs font-medium text-gray-600">{row.type}</span>
              <span className="text-xs text-gray-400">
                {row.active} active / {row.total} total
              </span>
            </div>
            <div className="flex h-2 rounded overflow-hidden">
              {ALL_STATUSES.map((st) => {
                const count = row.statusBreakdown[st] ?? 0;
                if (count === 0) return null;
                const pct = (count / row.total) * 100;
                return (
                  <div
                    key={st}
                    title={`${st}: ${count}`}
                    className={`${STATUS_COLOR[st]} transition-all`}
                    style={{ width: `${pct}%` }}
                  />
                );
              })}
            </div>
            <div className="flex gap-3 mt-1 flex-wrap">
              {ALL_STATUSES.map((st) => {
                const count = row.statusBreakdown[st] ?? 0;
                if (count === 0) return null;
                return (
                  <span key={st} className="text-[10px] text-gray-500 flex items-center gap-0.5">
                    <span className={`inline-block w-2 h-2 rounded-full ${STATUS_COLOR[st]}`} />
                    {st} ({count})
                  </span>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

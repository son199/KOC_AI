import type { BatchJob, BatchJobStatus } from "../../../types/koc";

interface Props {
  readonly jobs: BatchJob[];
  readonly onCancel: (jobId: string) => void;
  readonly onDelete: (jobId: string) => void;
  readonly isCancelling: boolean;
  readonly isDeleting: boolean;
}

const STATUS_BADGE: Record<BatchJobStatus, string> = {
  pending: "bg-yellow-100 text-yellow-800",
  running: "bg-blue-100 text-blue-800",
  completed: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
  cancelled: "bg-gray-100 text-gray-500",
};

const STATUS_ICON: Record<BatchJobStatus, string> = {
  pending: "○",
  running: "⟳",
  completed: "✓",
  failed: "✗",
  cancelled: "–",
};

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function ProgressBar({ done, total }: { readonly done: number; readonly total: number }) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 bg-gray-200 rounded-full h-1.5">
        <div
          className="bg-blue-500 h-1.5 rounded-full transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-gray-500 whitespace-nowrap">
        {done}/{total}
      </span>
    </div>
  );
}

export default function ActiveTaskTable({
  jobs,
  onCancel,
  onDelete,
  isCancelling,
  isDeleting,
}: Props) {
  if (jobs.length === 0) {
    return (
      <p className="text-center text-gray-400 py-12">No batch jobs found.</p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-gray-200">
      <table className="min-w-full text-sm">
        <thead className="bg-gray-50 text-gray-600 uppercase text-xs">
          <tr>
            <th className="px-4 py-3 text-left">Name</th>
            <th className="px-4 py-3 text-left">Type</th>
            <th className="px-4 py-3 text-left">Status</th>
            <th className="px-4 py-3 text-left">Progress</th>
            <th className="px-4 py-3 text-left">Created</th>
            <th className="px-4 py-3 text-left">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100 bg-white">
          {jobs.map((job) => {
            const progress = job.progress;
            const total = progress.total ?? 0;
            const done = progress.done ?? 0;

            return (
              <tr key={job.id} className="hover:bg-gray-50 transition-colors">
                <td className="px-4 py-3 font-medium text-gray-800 max-w-xs truncate">
                  {job.name}
                </td>
                <td className="px-4 py-3 text-gray-500">{job.job_type}</td>
                <td className="px-4 py-3">
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${STATUS_BADGE[job.status]}`}
                  >
                    {STATUS_ICON[job.status]} {job.status}
                  </span>
                </td>
                <td className="px-4 py-3 min-w-[120px]">
                  {job.status === "running" && total > 0 ? (
                    <ProgressBar done={done} total={total} />
                  ) : (
                    <span className="text-gray-400">
                      {job.status === "completed" ? `${total} done` : "—"}
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-gray-400 whitespace-nowrap">
                  {formatDate(job.created_at)}
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    {(job.status === "pending" || job.status === "running") && (
                      <button
                        onClick={() => onCancel(job.id)}
                        disabled={isCancelling}
                        className="text-xs px-2 py-1 rounded border border-yellow-300 text-yellow-700 hover:bg-yellow-50 disabled:opacity-50"
                      >
                        Cancel
                      </button>
                    )}
                    {job.status !== "running" && (
                      <button
                        onClick={() => onDelete(job.id)}
                        disabled={isDeleting}
                        className="text-xs px-2 py-1 rounded border border-red-300 text-red-600 hover:bg-red-50 disabled:opacity-50"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

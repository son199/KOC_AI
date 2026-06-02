import type { BatchJob, BatchJobStatus } from "../../../types/koc";

interface Props {
  readonly jobs: BatchJob[];
}

const STATUS_COLORS: Record<BatchJobStatus, string> = {
  pending: "bg-yellow-50 text-yellow-800 border-yellow-200",
  running: "bg-blue-50 text-blue-800 border-blue-200",
  completed: "bg-green-50 text-green-800 border-green-200",
  failed: "bg-red-50 text-red-800 border-red-200",
  cancelled: "bg-gray-50 text-gray-500 border-gray-200",
};

function countByStatus(jobs: BatchJob[], status: BatchJobStatus): number {
  return jobs.filter((j) => j.status === status).length;
}

function calcSuccessRate(jobs: BatchJob[]): string {
  const terminal = jobs.filter(
    (j) => j.status === "completed" || j.status === "failed"
  );
  if (terminal.length === 0) return "—";
  const rate = (countByStatus(jobs, "completed") / terminal.length) * 100;
  return `${rate.toFixed(0)}%`;
}

export default function QueueOverviewCards({ jobs }: Props) {
  const cards: Array<{ label: string; value: string | number; color: string }> = [
    { label: "Total Jobs", value: jobs.length, color: "bg-white" },
    {
      label: "Running",
      value: countByStatus(jobs, "running"),
      color: STATUS_COLORS.running,
    },
    {
      label: "Pending",
      value: countByStatus(jobs, "pending"),
      color: STATUS_COLORS.pending,
    },
    {
      label: "Completed",
      value: countByStatus(jobs, "completed"),
      color: STATUS_COLORS.completed,
    },
    {
      label: "Failed",
      value: countByStatus(jobs, "failed"),
      color: STATUS_COLORS.failed,
    },
    {
      label: "Success Rate",
      value: calcSuccessRate(jobs),
      color: "bg-white",
    },
  ];

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
      {cards.map((card) => (
        <div
          key={card.label}
          className={`rounded-lg border p-4 flex flex-col gap-1 ${card.color}`}
        >
          <span className="text-2xl font-bold">{card.value}</span>
          <span className="text-xs text-gray-500">{card.label}</span>
        </div>
      ))}
    </div>
  );
}

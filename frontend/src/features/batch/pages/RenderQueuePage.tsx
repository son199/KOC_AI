import { useState } from "react";
import { toast } from "sonner";
import QueueOverviewCards from "../components/QueueOverviewCards";
import ActiveTaskTable from "../components/ActiveTaskTable";
import CampaignProgressTimeline from "../components/CampaignProgressTimeline";
import WorkerHealthPanel from "../components/WorkerHealthPanel";
import {
  useBatchJobs,
  useCreateBatchJob,
  useCancelBatchJob,
  useDeleteBatchJob,
} from "../hooks/useBatchQueue";
import type { BatchJob, BatchJobType, CreateBatchJobRequest } from "../../../types/koc";

const JOB_TYPES: Array<{ value: BatchJobType; label: string }> = [
  { value: "campaign_batch", label: "Campaign Batch" },
  { value: "script_variants", label: "Script Variants" },
  { value: "hook_test", label: "Hook Test" },
  { value: "render_batch", label: "Render Batch" },
];

function NewJobForm({ onSubmit, isLoading }: {
  readonly onSubmit: (req: CreateBatchJobRequest) => void;
  readonly isLoading: boolean;
}) {
  const [name, setName] = useState("");
  const [jobType, setJobType] = useState<BatchJobType>("campaign_batch");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      toast.error("Job name is required");
      return;
    }
    onSubmit({ name: name.trim(), job_type: jobType });
    setName("");
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="flex flex-col sm:flex-row gap-2 items-end"
    >
      <div className="flex-1">
        <label htmlFor="batch-job-name" className="block text-xs text-gray-600 mb-1">
          Job Name
        </label>
        <input
          id="batch-job-name"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Summer Sale Batch"
          className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
        />
      </div>
      <div>
        <label htmlFor="batch-job-type" className="block text-xs text-gray-600 mb-1">
          Type
        </label>
        <select
          id="batch-job-type"
          value={jobType}
          onChange={(e) => setJobType(e.target.value as BatchJobType)}
          className="border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
        >
          {JOB_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </div>
      <button
        type="submit"
        disabled={isLoading}
        className="px-4 py-2 bg-blue-600 text-white text-sm rounded-md hover:bg-blue-700 disabled:opacity-50 transition-colors"
      >
        {isLoading ? "Creating…" : "Create Job"}
      </button>
    </form>
  );
}

export default function RenderQueuePage() {
  const { data: jobs = [], isLoading, isError } = useBatchJobs();
  const createJob = useCreateBatchJob();
  const cancelJob = useCancelBatchJob();
  const deleteJob = useDeleteBatchJob();

  const runningJobs = jobs.filter((j: BatchJob) => j.status === "running");

  function handleCreate(req: CreateBatchJobRequest) {
    createJob.mutate(req, {
      onSuccess: (data) => toast.success(`Job "${data.name}" created`),
      onError: (err) =>
        toast.error(
          `Failed to create job: ${err instanceof Error ? err.message : JSON.stringify(err)}`
        ),
    });
  }

  function handleCancel(jobId: string) {
    cancelJob.mutate(jobId, {
      onSuccess: () => toast.success("Job cancelled"),
      onError: (err) =>
        toast.error(
          `Cancel failed: ${err instanceof Error ? err.message : JSON.stringify(err)}`
        ),
    });
  }

  function handleDelete(jobId: string) {
    deleteJob.mutate(jobId, {
      onSuccess: () => toast.success("Job deleted"),
      onError: (err) =>
        toast.error(
          `Delete failed: ${err instanceof Error ? err.message : JSON.stringify(err)}`
        ),
    });
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Render Queue</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Monitor and manage batch generation jobs
          </p>
        </div>
      </div>

      {/* Create new job */}
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">New Batch Job</h2>
        <NewJobForm onSubmit={handleCreate} isLoading={createJob.isPending} />
      </div>

      {/* Overview cards */}
      {!isLoading && <QueueOverviewCards jobs={jobs} />}

      {isLoading && (
        <p className="text-center text-gray-400 py-12">Loading queue…</p>
      )}

      {isError && (
        <p className="text-center text-red-500 py-12">
          Failed to load batch jobs. Please try again.
        </p>
      )}

      {!isLoading && !isError && (
        <>
          {/* Active running timelines */}
          {runningJobs.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold text-gray-700 mb-3">
                Active Jobs ({runningJobs.length})
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {runningJobs.map((job: BatchJob) => (
                  <CampaignProgressTimeline key={job.id} job={job} />
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Job table */}
            <div className="lg:col-span-2">
              <h2 className="text-sm font-semibold text-gray-700 mb-3">All Jobs</h2>
              <ActiveTaskTable
                jobs={jobs}
                onCancel={handleCancel}
                onDelete={handleDelete}
                isCancelling={cancelJob.isPending}
                isDeleting={deleteJob.isPending}
              />
            </div>

            {/* Worker health panel */}
            <div>
              <WorkerHealthPanel jobs={jobs} />
            </div>
          </div>
        </>
      )}
    </div>
  );
}

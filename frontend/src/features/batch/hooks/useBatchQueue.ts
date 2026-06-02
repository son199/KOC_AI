import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../../../lib/api";
import type { BatchJob, CreateBatchJobRequest } from "../../../types/koc";

// ── Query keys ────────────────────────────────────────────────────────────────

const BATCH_KEYS = {
  all: ["batch"] as const,
  job: (id: string) => ["batch", id] as const,
  progress: (id: string) => ["batch", id, "progress"] as const,
};

// ── Terminal batch statuses ───────────────────────────────────────────────────

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled"]);

// ── Hooks ─────────────────────────────────────────────────────────────────────

export function useBatchJobs(limit = 50, offset = 0) {
  return useQuery({
    queryKey: [...BATCH_KEYS.all, limit, offset],
    queryFn: async () => {
      const res = await api.get<BatchJob[]>("/api/v1/batch/", {
        params: { limit, offset },
      });
      return res.data;
    },
    refetchInterval: 5_000,
    staleTime: 4_000,
  });
}

export function useBatchJob(jobId: string | null) {
  return useQuery({
    queryKey: BATCH_KEYS.job(jobId ?? ""),
    queryFn: async () => {
      const res = await api.get<BatchJob>(`/api/v1/batch/${jobId}`);
      return res.data;
    },
    enabled: !!jobId,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return 3_000;
      return TERMINAL_STATUSES.has(data.status) ? false : 3_000;
    },
    staleTime: 0,
  });
}

export function useCreateBatchJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CreateBatchJobRequest) => {
      const res = await api.post<BatchJob>("/api/v1/batch/", payload);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: BATCH_KEYS.all });
    },
  });
}

export function useCancelBatchJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (jobId: string) => {
      const res = await api.post<BatchJob>(`/api/v1/batch/${jobId}/cancel`);
      return res.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: BATCH_KEYS.all });
      queryClient.invalidateQueries({ queryKey: BATCH_KEYS.job(data.id) });
    },
  });
}

export function useDeleteBatchJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (jobId: string) => {
      await api.delete(`/api/v1/batch/${jobId}`);
      return jobId;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: BATCH_KEYS.all });
    },
  });
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import type {
  GenerateTestVideoRequest,
  GenerateTestVideoResponse,
  TaskStatusResponse,
  TestVideoManifest,
  ConfirmTestVideoRequest,
  KOCProfileResponse,
} from "@/types/koc";

// ── Generate test video ───────────────────────────────────────────────────

export function useGenerateTestVideo(kocId: string) {
  return useMutation({
    mutationFn: (body: GenerateTestVideoRequest) =>
      api
        .post<GenerateTestVideoResponse>(
          `/api/v1/videos/${kocId}/generate-test-video`,
          body,
        )
        .then((r) => r.data),
  });
}

// ── Poll Celery task status ──────────────────────────────────────────────

export function useVideoTaskStatus(kocId: string, taskId: string | null) {
  return useQuery<TaskStatusResponse>({
    queryKey: ["video-task-status", kocId, taskId],
    queryFn: () =>
      api
        .get<TaskStatusResponse>(
          `/api/v1/videos/${kocId}/status/${taskId}`,
        )
        .then((r) => r.data),
    enabled: !!taskId && !!kocId,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return 3000;
      if (data.status === "SUCCESS" || data.status === "FAILURE") return false;
      return 3000;
    },
    staleTime: 0,
  });
}

// ── Test video manifest ──────────────────────────────────────────────────

export function useTestVideoManifest(kocId: string, enabled: boolean) {
  return useQuery<TestVideoManifest>({
    queryKey: ["test-video-manifest", kocId],
    queryFn: () =>
      api
        .get<TestVideoManifest>(`/api/v1/videos/${kocId}/manifest`)
        .then((r) => r.data),
    enabled: enabled && !!kocId,
    staleTime: 10_000,
  });
}

// ── Confirm test video ───────────────────────────────────────────────────

export function useConfirmTestVideo(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ConfirmTestVideoRequest) =>
      api
        .post<KOCProfileResponse>(
          `/api/v1/videos/${kocId}/confirm-test-video`,
          body,
        )
        .then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
      queryClient.invalidateQueries({ queryKey: ["test-video-manifest", kocId] });
    },
  });
}

// ── Video streaming URL ──────────────────────────────────────────────────

export function buildTestVideoUrl(kocId: string): string {
  return `/api/v1/videos/${kocId}/test-video`;
}

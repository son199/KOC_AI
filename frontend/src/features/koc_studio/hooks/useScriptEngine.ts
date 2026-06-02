import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import type {
  GenerateScriptRequest,
  GenerateScriptResponse,
  ReviewScript,
  ScriptScoreReport,
} from "@/types/koc";

const SCRIPT_KEY = (kocId: string) => ["scripts", kocId];

// --- Generate ---

export function useGenerateScript(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: GenerateScriptRequest) =>
      api.post<GenerateScriptResponse>(`/kocs/${kocId}/scripts/generate`, request).then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: SCRIPT_KEY(kocId) });
    },
  });
}

// --- Score ---

export function useScoreScript(kocId: string) {
  return useMutation({
    mutationFn: (script: ReviewScript) =>
      api.post<ScriptScoreReport>(`/kocs/${kocId}/scripts/score`, script).then((r) => r.data),
  });
}

// --- List scripts ---

export function useScriptList(kocId: string) {
  return useQuery({
    queryKey: [...SCRIPT_KEY(kocId), "list"],
    queryFn: () => api.get<{ filename: string; size_bytes: number; created_at: number }[]>(
      `/kocs/${kocId}/scripts/list`
    ),
  });
}

// --- Load specific script ---

export function useLoadScript(kocId: string, filename: string | null) {
  return useQuery({
    queryKey: [...SCRIPT_KEY(kocId), "load", filename],
    queryFn: () => api.get<ReviewScript>(`/kocs/${kocId}/scripts/load/${filename}`),
    enabled: !!filename,
  });
}

// --- Regenerate segment ---

export function useRegenerateSegment(kocId: string) {
  return useMutation({
    mutationFn: ({
      segmentIndex,
      script,
      instruction,
    }: {
      segmentIndex: number;
      script: ReviewScript;
      instruction: string;
    }) =>
      api.post<ReviewScript>(
        `/kocs/${kocId}/scripts/segment/${segmentIndex}/regen`,
        { script, instruction }
      ).then((r) => r.data),
  });
}

// --- Confirm script ---

export function useConfirmScript(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      scriptFilename,
      scoreReport,
    }: {
      scriptFilename: string;
      scoreReport: ScriptScoreReport;
    }) =>
      api.post(`/kocs/${kocId}/scripts/confirm`, {
        script_filename: scriptFilename,
        score_report: scoreReport,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
    },
  });
}

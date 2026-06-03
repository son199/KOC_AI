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
      api.post<GenerateScriptResponse>(`/api/v1/scripts/${kocId}/generate`, request, { timeout: 120000 }).then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: SCRIPT_KEY(kocId) });
    },
  });
}

// --- Score ---

export function useScoreScript(kocId: string) {
  return useMutation({
    mutationFn: (script: ReviewScript) =>
      api.post<ScriptScoreReport>(`/api/v1/scripts/${kocId}/score`, script, { timeout: 120000 }).then((r) => r.data),
  });
}

// --- List scripts ---

export function useScriptList(kocId: string) {
  return useQuery({
    queryKey: [...SCRIPT_KEY(kocId), "list"],
    queryFn: () => api.get<{ filename: string; size_bytes: number; created_at: number }[]>(
      `/api/v1/scripts/${kocId}/list`
    ).then((r) => r.data),
  });
}

// --- Load specific script ---

export function useLoadScript(kocId: string, filename: string | null) {
  return useQuery({
    queryKey: [...SCRIPT_KEY(kocId), "load", filename],
    queryFn: () => api.get<ReviewScript>(`/api/v1/scripts/${kocId}/load/${filename}`).then((r) => r.data),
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
        `/api/v1/scripts/${kocId}/segment/${segmentIndex}/regen`,
        { script, instruction },
        { timeout: 120000 }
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
      script,
    }: {
      scriptFilename: string;
      scoreReport: ScriptScoreReport;
      script?: ReviewScript;
    }) =>
      api.post(`/api/v1/scripts/${kocId}/confirm`, {
        script_filename: scriptFilename,
        score_report: scoreReport,
        script,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
    },
  });
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import type {
  ComplianceReport,
  RunComplianceRequest,
  RewriteUnsafeScriptRequest,
  ReviewScript,
} from "@/types/koc";

const COMPLIANCE_KEY = (kocId: string) => ["compliance", kocId];

// --- Run Compliance Check ---
export function useRunCompliance(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation<ComplianceReport, Error, RunComplianceRequest>({
    mutationFn: (body) =>
      api
        .post<ComplianceReport>(`/api/v1/compliance/${kocId}/check`, body, { timeout: 120000 })
        .then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: COMPLIANCE_KEY(kocId) });
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
      queryClient.invalidateQueries({ queryKey: ["kocs", kocId] });
    },
  });
}

// --- Rewrite Unsafe Script ---
export function useRewriteUnsafeScript(kocId: string) {
  return useMutation<ReviewScript, Error, RewriteUnsafeScriptRequest>({
    mutationFn: (body) =>
      api
        .post<ReviewScript>(`/api/v1/compliance/${kocId}/rewrite`, body, { timeout: 120000 })
        .then((r) => r.data),
  });
}

// --- Load Latest Report ---
export function useLatestComplianceReport(kocId: string, enabled = true) {
  return useQuery<ComplianceReport>({
    queryKey: COMPLIANCE_KEY(kocId),
    queryFn: () =>
      api
        .get<ComplianceReport>(`/api/v1/compliance/${kocId}/latest-report`)
        .then((r) => r.data),
    enabled: enabled && !!kocId,
    retry: false,
    staleTime: 5000,
  });
}

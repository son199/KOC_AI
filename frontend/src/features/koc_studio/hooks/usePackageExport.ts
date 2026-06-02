import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import type { ExportKOCPackageResponse } from "@/types/koc";

const BASE = (kocId: string) => `/api/v1/packages/${kocId}`;

// ── Readiness check ──────────────────────────────────────────────────────────

export function usePackageReadiness(kocId: string, enabled = true) {
  return useQuery<ExportKOCPackageResponse>({
    queryKey: ["package-readiness", kocId],
    queryFn: () => api.get<ExportKOCPackageResponse>(`${BASE(kocId)}/readiness`).then((r) => r.data),
    enabled,
    staleTime: 5_000,
  });
}

// ── Build package ─────────────────────────────────────────────────────────────

export function useBuildPackage(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation<ExportKOCPackageResponse, Error>({
    mutationFn: () => api.post<ExportKOCPackageResponse>(`${BASE(kocId)}/build`).then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["package-readiness", kocId] });
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
    },
  });
}

// ── Mark ready ────────────────────────────────────────────────────────────────

export function useMarkPackageReady(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation<ExportKOCPackageResponse, Error>({
    mutationFn: () => api.post<ExportKOCPackageResponse>(`${BASE(kocId)}/mark-ready`).then((r) => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["package-readiness", kocId] });
      queryClient.invalidateQueries({ queryKey: ["koc", kocId] });
    },
  });
}

// ── Download URLs ─────────────────────────────────────────────────────────────

export function buildPackageJsonUrl(kocId: string): string {
  return `${BASE(kocId)}/download-json`;
}

export function buildPackageZipUrl(kocId: string): string {
  return `${BASE(kocId)}/download-zip`;
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import type {
  CampaignResponse,
  CampaignScenePlan,
  CampaignTaskResponse,
  CreateCampaignRequest,
} from "../../../types/koc";

const api = axios.create({
  baseURL: (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL || "http://localhost:8001",
  timeout: 60_000,
});

// ── URL helpers ───────────────────────────────────────────────────────────────

export function buildFinalVideoUrl(campaignId: string): string {
  const base =
    (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_URL ||
    "http://localhost:8001";
  return `${base}/api/v1/campaigns/${campaignId}/download`;
}

// ── Query keys ────────────────────────────────────────────────────────────────

const CAMPAIGN_KEYS = {
  status: (id: string) => ["campaign", id, "status"] as const,
};

// ── Create campaign ───────────────────────────────────────────────────────────

export function useCreateCampaign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateCampaignRequest) =>
      api.post<CampaignResponse>("/api/v1/campaigns/", body).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["campaign"] });
    },
  });
}

// ── Upload product image ──────────────────────────────────────────────────────

export function useUploadProductImage(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api
        .post<{ product_image_path: string }>(
          `/api/v1/campaigns/${campaignId}/upload-product-image`,
          fd,
          { headers: { "Content-Type": "multipart/form-data" } }
        )
        .then((r) => r.data);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Ingest product ────────────────────────────────────────────────────────────

export function useIngestProduct(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<{ product_info: Record<string, unknown> }>(
          `/api/v1/campaigns/${campaignId}/ingest-product`
        )
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Plan scenes ───────────────────────────────────────────────────────────────

export function usePlanScenes(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<CampaignScenePlan>(`/api/v1/campaigns/${campaignId}/plan-scenes`)
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Generate images ───────────────────────────────────────────────────────────

export function useGenerateImages(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<CampaignTaskResponse>(`/api/v1/campaigns/${campaignId}/generate-images`)
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Generate clips ────────────────────────────────────────────────────────────

export function useGenerateClips(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<CampaignTaskResponse>(`/api/v1/campaigns/${campaignId}/generate-clips`)
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Generate audio ────────────────────────────────────────────────────────────

export function useGenerateAudio(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<{ voiceover_path: string; subtitle_path: string }>(
          `/api/v1/campaigns/${campaignId}/generate-audio`
        )
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Render final ──────────────────────────────────────────────────────────────

export function useRenderFinal(campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api
        .post<{ final_video_path: string }>(`/api/v1/campaigns/${campaignId}/render-final`)
        .then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CAMPAIGN_KEYS.status(campaignId) });
    },
  });
}

// ── Campaign status (polling) ─────────────────────────────────────────────────

export function useCampaignStatus(campaignId: string, enabled = true) {
  return useQuery<CampaignResponse>({
    queryKey: CAMPAIGN_KEYS.status(campaignId),
    queryFn: () =>
      api.get<CampaignResponse>(`/api/v1/campaigns/${campaignId}/status`).then((r) => r.data),
    enabled: !!campaignId && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      const terminal = ["completed", "failed"];
      return status && terminal.includes(status) ? false : 4000;
    },
    staleTime: 0,
  });
}

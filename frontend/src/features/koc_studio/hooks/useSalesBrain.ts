import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import api from "../../../lib/api";
import {
  GenerateSalesBrainRequest,
  GenerateSalesBrainResponse,
  SalesBrainValidation,
} from "../../../types/koc";

export function useSalesBrain(kocId: string) {
  return useQuery<GenerateSalesBrainResponse>({
    queryKey: ["sales-brain", kocId],
    queryFn: async () => {
      const res = await api.get(`/api/v1/sales-brain/${kocId}`);
      return res.data;
    },
    enabled: !!kocId,
    staleTime: 60000, // 1 minute cache
    retry: false, // Don't retry 404s
  });
}

export function useGenerateSalesBrain(kocId: string) {
  const queryClient = useQueryClient();

  return useMutation<GenerateSalesBrainResponse, Error, GenerateSalesBrainRequest>({
    mutationFn: async (payload) => {
      const res = await api.post(`/api/v1/sales-brain/${kocId}/generate`, payload);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sales-brain", kocId] });
      queryClient.invalidateQueries({ queryKey: ["kocs", kocId] });
      toast.success("Sales Brain đã được tạo thành công!");
    },
    onError: (err) => {
      toast.error(err.message || "Không thể tạo Sales Brain.");
    },
  });
}

export function useValidateSalesBrain(kocId: string) {
  return useMutation<SalesBrainValidation, Error>({
    mutationFn: async () => {
      const res = await api.post(`/api/v1/sales-brain/${kocId}/validate`);
      return res.data;
    },
    onError: (err) => {
      toast.error(err.message || "Không thể kiểm tra Sales Brain.");
    },
  });
}

export function useUpdateSalesBrain(kocId: string) {
  const queryClient = useQueryClient();

  return useMutation<GenerateSalesBrainResponse, Error, Record<string, unknown>>({
    mutationFn: async (partialData) => {
      const res = await api.patch(`/api/v1/sales-brain/${kocId}`, partialData);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sales-brain", kocId] });
      toast.success("Sales Brain đã được cập nhật!");
    },
    onError: (err) => {
      toast.error(err.message || "Cập nhật Sales Brain thất bại.");
    },
  });
}

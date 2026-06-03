import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import api from "../../../lib/api";
import { TaskStatusResponse } from "../../../types/koc";

export interface AssetFile {
  filename: string;
  url: string;
  size_bytes: number;
  created_at: number;
}

export function useTaskStatus(kocId: string, taskId: string | null) {
  return useQuery({
    queryKey: ["task-status", taskId],
    queryFn: async () => {
      const res = await api.get<TaskStatusResponse>(
        `/api/v1/visual/${kocId}/status/${taskId}`
      );
      return res.data;
    },
    enabled: !!taskId,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return 3000;
      if (data.status === "SUCCESS" || data.status === "FAILURE") {
        return false;
      }
      return 3000; // Poll every 3 seconds while PENDING/STARTED
    },
    staleTime: 0
  });
}

export function useKOCAssets(kocId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["koc-assets", kocId],
    queryFn: async () => {
      const res = await api.get<AssetFile[]>(`/api/v1/visual/${kocId}/assets`);
      return res.data;
    },
    enabled: enabled && !!kocId,
    refetchInterval: enabled ? 3000 : false,
    staleTime: 0
  });
}

export function useSelectMainVisual(kocId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (filename: string) => {
      const res = await api.post(`/api/v1/visual/${kocId}/select-main`, {
        selected_filename: filename
      });
      return res.data;
    },
    onSuccess: () => {
      // Invalidate both standard lists and specific detail profiles
      queryClient.invalidateQueries({ queryKey: ["kocs"] });
      queryClient.invalidateQueries({ queryKey: ["kocs", kocId] });
      queryClient.invalidateQueries({ queryKey: ["koc-assets", kocId] });
      toast.success("Đã xác nhận chọn ảnh chân dung chính thành công!");
    },
    onError: (error: any) => {
      toast.error(error.message || "Lỗi xảy ra khi chọn ảnh đại diện.");
    }
  });
}

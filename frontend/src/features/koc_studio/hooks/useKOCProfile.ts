import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { kocApi } from "../../../lib/api";
import { KOCProfileCreate } from "../../../types/koc";

export function useKOCList(params?: { skip?: number; limit?: number }) {
  return useQuery({
    queryKey: ["kocs", params],
    queryFn: async () => {
      const res = await kocApi.list(params);
      return res.data;
    },
    staleTime: 30000
  });
}

export function useKOCDetail(id: string) {
  return useQuery({
    queryKey: ["kocs", id],
    queryFn: async () => {
      const res = await kocApi.get(id);
      return res.data;
    },
    enabled: !!id,
    staleTime: 60000
  });
}

export function useCreateKOC() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (data: KOCProfileCreate) => {
      const res = await kocApi.create(data);
      return res.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["kocs"] });
      toast.success("Hồ sơ KOC đã được tạo thành công!");
      navigate(`/kocs/${data.id}`);
    },
    onError: (error: any) => {
      toast.error(error.message || "Không thể tạo hồ sơ KOC. Vui lòng kiểm tra lại.");
    }
  });
}

export function useUpdateKOC(id: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: Partial<KOCProfileCreate>) => {
      const res = await kocApi.update(id, data);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["kocs"] });
      queryClient.invalidateQueries({ queryKey: ["kocs", id] });
      toast.success("Hồ sơ KOC đã được cập nhật thành công!");
    },
    onError: (error: any) => {
      toast.error(error.message || "Không thể cập nhật hồ sơ KOC.");
    }
  });
}

export function useDeleteKOC() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (id: string) => {
      const res = await kocApi.delete(id);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["kocs"] });
      toast.success("Xóa hồ sơ KOC thành công!");
      navigate("/kocs");
    },
    onError: (error: any) => {
      toast.error(error.message || "Lỗi xảy ra khi xóa hồ sơ KOC.");
    }
  });
}

export function useReadinessCheck(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ["kocs", id, "readiness"],
    queryFn: async () => {
      const res = await kocApi.checkReadiness(id);
      return res.data;
    },
    enabled: enabled && !!id,
    refetchInterval: 5000
  });
}

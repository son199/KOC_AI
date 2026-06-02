import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import api from "../../../lib/api";
import { VoicePreset, VoiceAsset, TaskStatusResponse } from "../../../types/koc";

export function useVoicePresets() {
  return useQuery<VoicePreset[]>({
    queryKey: ["voice-presets"],
    queryFn: async () => {
      const res = await api.get("/api/v1/voice/presets");
      return res.data;
    },
    staleTime: 600000 // 10 minutes cache
  });
}

export function useVoiceTaskStatus(kocId: string, taskId: string | null) {
  return useQuery<TaskStatusResponse>({
    queryKey: ["voice-task", kocId, taskId],
    queryFn: async () => {
      const res = await api.get(`/api/v1/voice/${kocId}/status/${taskId}`);
      return res.data;
    },
    enabled: !!kocId && !!taskId,
    refetchInterval: (query) => {
      const data = query.state.data as TaskStatusResponse | undefined;
      if (data && (data.status === "SUCCESS" || data.status === "FAILURE")) {
        return false;
      }
      return 3000; // poll every 3s
    }
  });
}

export function useKOCVoiceAssets(kocId: string) {
  return useQuery<VoiceAsset[]>({
    queryKey: ["voice-assets", kocId],
    queryFn: async () => {
      const res = await api.get(`/api/v1/voice/${kocId}/assets`);
      return res.data;
    },
    enabled: !!kocId,
    staleTime: 10000
  });
}

export function useGenerateVoiceSample(kocId: string) {
  return useMutation({
    mutationFn: async (payload: {
      voice_config: {
        voice_id: string;
        voice_name: string;
        gender: string;
        tone: string;
        speed: number;
        pitch: number;
        emotion: string;
        stability: number;
      };
      speaking_style?: {
        tone: string;
        pace: string;
        sentence_style: string;
        use_slang: boolean;
        cta_style: string;
        trust_style: string;
      };
      sample_script?: string;
    }) => {
      const res = await api.post(`/api/v1/voice/${kocId}/generate-sample`, payload);
      return res.data;
    },
    onError: (err: any) => {
      toast.error(err.message || "Không thể yêu cầu vẽ thử giọng nói.");
    }
  });
}

export function useConfirmVoice(kocId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: {
      selected_sample_filename: string;
      voice_config: {
        voice_id: string;
        voice_name: string;
        gender: string;
        tone: string;
        speed: number;
        pitch: number;
        emotion: string;
        stability: number;
      };
      speaking_style: {
        tone: string;
        pace: string;
        sentence_style: string;
        use_slang: boolean;
        cta_style: string;
        trust_style: string;
      };
    }) => {
      const res = await api.post(`/api/v1/voice/${kocId}/confirm`, payload);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["kocs", kocId] });
      queryClient.invalidateQueries({ queryKey: ["voice-assets", kocId] });
      toast.success("Giọng nói đại diện của KOC đã được khóa thành công!");
    },
    onError: (err: any) => {
      toast.error(err.message || "Khóa giọng nói KOC thất bại.");
    }
  });
}

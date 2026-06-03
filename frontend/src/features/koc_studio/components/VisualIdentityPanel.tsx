import React, { useState, useEffect } from "react";
import { Image, Sparkles, Loader2, Check, Eye, ChevronRight, X, Shield, AlertTriangle, Dna } from "lucide-react";
import { toast } from "sonner";
import api from "../../../lib/api";
import { useTaskStatus, useKOCAssets, useSelectMainVisual } from "../hooks/useTaskStatus";

interface CharacterDNASummary {
  koc_id: string;
  version: string;
  embedding_status: "ready" | "not_extracted" | "corrupted";
  face_embedding_dim: number | null;
  skin_tone?: { hex?: string; description?: string };
  hair?: { color?: string; length?: string; style?: string; prompt_descriptor?: string };
  face_reference_path: string;
  dna_ready: boolean;
}

interface VisualIdentityPanelProps {
  kocId: string;
  onNextPhase?: () => void;
}

export const VisualIdentityPanel: React.FC<VisualIdentityPanelProps> = ({ kocId, onNextPhase }) => {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [count, setCount] = useState<number>(4);
  const [styleHint, setStyleHint] = useState<string>("");
  const [progress, setProgress] = useState<number>(0);
  const [previewModal, setPreviewModal] = useState<string | null>(null);
  const [isTriggering, setIsTriggering] = useState<boolean>(false);
  const [dna, setDna] = useState<CharacterDNASummary | null>(null);
  const [isDnaLoading, setIsDnaLoading] = useState<boolean>(false);

  // TanStack Query Hook integration
  const { data: taskData } = useTaskStatus(kocId, taskId);
  const { data: assets, refetch: refetchAssets, isLoading: isAssetsLoading } = useKOCAssets(kocId, true);
  const { mutate: selectMain, isPending: isSelecting } = useSelectMainVisual(kocId);

  // Load Character DNA
  useEffect(() => {
    setIsDnaLoading(true);
    api.get(`/api/v1/visual/${kocId}/character-dna`)
      .then((res) => setDna(res.data))
      .catch(() => setDna(null))
      .finally(() => setIsDnaLoading(false));
  }, [kocId]);

  // Fake animated progress bar effect (ticks from 0 to 90% in 60s)
  useEffect(() => {
    let timer: NodeJS.Timeout;
    if (taskId && taskData?.status !== "SUCCESS" && taskData?.status !== "FAILURE") {
      setProgress(0);
      timer = setInterval(() => {
        setProgress((prev) => {
          if (prev >= 90) return 90;
          return prev + 1.5;
        });
      }, 1000);
    }
    return () => clearInterval(timer);
  }, [taskId, taskData]);

  // Handle successful Celery generation response
  useEffect(() => {
    if (taskData?.status === "SUCCESS") {
      setProgress(100);
      toast.success("AI đã vẽ các chân dung KOC hoàn chỉnh!");
      refetchAssets();
      setTaskId(null); // Stop polling status
    } else if (taskData?.status === "FAILURE") {
      toast.error(taskData.error || "Gặp sự cố không mong đợi khi vẽ ảnh.");
      setTaskId(null);
    }
  }, [taskData, refetchAssets]);

  useEffect(() => {
    if (taskId && assets && assets.length > 0) {
      setProgress(100);
      setTaskId(null);
      toast.success("AI đã vẽ xong và đồng bộ ảnh chân dung!");
    }
  }, [assets, taskId]);

  const handleGenerate = async () => {
    setIsTriggering(true);
    try {
      const res = await api.post(`/api/v1/visual/${kocId}/generate`, {
        count: count,
        style_hint: styleHint || undefined
      });
      setTaskId(res.data.task_id);
      setProgress(0);
      toast.info("Đã gửi kịch bản phác họa. AI đang khởi tạo máy chủ vẽ tranh...");
    } catch (e: any) {
      toast.error(e.message || "Gửi yêu cầu vẽ chân dung thất bại.");
    } finally {
      setIsTriggering(false);
    }
  };

  const handleConfirmMain = (filename: string) => {
    selectMain(filename);
  };

  // Check which file is selected as main from existing database assets
  const confirmedMainFile = assets?.find(asset => asset.filename === "portrait.png") 
    ? "portrait.png" 
    : null;

  const isTaskRunning = taskId !== null && taskData?.status !== "SUCCESS" && taskData?.status !== "FAILURE";

  return (
    <div className="space-y-8 animate-fade-in">

      {/* 0. Character DNA Card */}
      <div className="glass-panel p-5 rounded-2xl border border-indigo-500/20 bg-indigo-950/10">
        <div className="flex items-center space-x-2 mb-3">
          <Dna className="w-4 h-4 text-indigo-400" />
          <h3 className="font-bold text-white text-sm">Character DNA</h3>
          {isDnaLoading && <Loader2 className="w-3 h-3 animate-spin text-indigo-400" />}
        </div>
        {dna?.dna_ready ? (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="flex flex-col space-y-1">
              <span className="text-slate-500 uppercase tracking-widest text-[9px]">Trạng thái</span>
              <span className="flex items-center space-x-1 text-green-400 font-semibold">
                <Shield className="w-3 h-3" />
                <span>Đã lock ({dna.face_embedding_dim}D)</span>
              </span>
            </div>
            {dna.skin_tone?.description && (
              <div className="flex flex-col space-y-1">
                <span className="text-slate-500 uppercase tracking-widest text-[9px]">Tông da</span>
                <span className="flex items-center space-x-1.5 text-slate-300">
                  {dna.skin_tone.hex && (
                    <span
                      className="w-3 h-3 rounded-full border border-white/20 inline-block flex-shrink-0"
                      style={{ backgroundColor: dna.skin_tone.hex }}
                    />
                  )}
                  <span>{dna.skin_tone.description}</span>
                </span>
              </div>
            )}
            {dna.hair && (
              <div className="flex flex-col space-y-1 col-span-2">
                <span className="text-slate-500 uppercase tracking-widest text-[9px]">Tóc (Locked)</span>
                <span className="text-slate-300 line-clamp-2">
                  {dna.hair.prompt_descriptor || [dna.hair.color, dna.hair.length, dna.hair.style].filter(Boolean).join(", ")}
                </span>
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-slate-500 italic">
            {isDnaLoading ? "Đang tải DNA..." : "Character DNA chưa sẵn sàng — xác nhận ảnh face anchor ở Phase 2A để tạo DNA."}
          </p>
        )}
      </div>

      {/* 1. Control / Trigger Section */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-purple-400" />
            <h3 className="font-bold text-white text-base">Phác họa Chân dung KOC</h3>
          </div>
          <p className="text-xs text-slate-400">Google Labs FX (ImageFX Flow) sẽ vẽ chân dung chân thực mô phỏng nhân vật.</p>
          
          <div className="flex flex-col space-y-1">
            <label className="text-xs font-semibold text-slate-300">Gợi ý phong cách thêm (Style Hint - Tùy chọn)</label>
            <input
              type="text"
              value={styleHint}
              onChange={(e) => setStyleHint(e.target.value)}
              placeholder="VD: Chụp cận mặt, phong cách nghệ thuật, makeup tự nhiên..."
              disabled={isTaskRunning || isTriggering}
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
            />
          </div>
        </div>

        <div className="glass-panel p-6 rounded-2xl border border-white/10 flex flex-col justify-between space-y-4">
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-2">Số lượng biến thể chân dung</label>
            <div className="flex items-center space-x-2">
              {[1, 2, 4, 8].map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => setCount(num)}
                  disabled={isTaskRunning || isTriggering}
                  className={`flex-grow py-2 rounded-xl text-xs font-semibold border transition ${
                    count === num
                      ? "bg-purple-600 border-purple-500 text-white shadow-md"
                      : "bg-slate-950/40 border-white/10 text-slate-400 hover:border-white/20"
                  }`}
                >
                  {num} ảnh
                </button>
              ))}
            </div>
          </div>

          <button
            onClick={handleGenerate}
            disabled={isTaskRunning || isTriggering}
            className="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-purple-600/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
          >
            {isTriggering || isTaskRunning ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Đang xử lý...</span>
              </>
            ) : (
              <>
                <span>Vẽ chân dung KOC</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* 2. Progress monitor panel */}
      {isTaskRunning && (
        <div className="glass-panel p-6 rounded-2xl border border-purple-500/20 bg-purple-950/10 space-y-4 animate-pulse">
          <div className="flex items-center justify-between text-xs font-bold">
            <span className="text-purple-400 flex items-center space-x-1.5">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>AI đang vẽ chân dung và tối ưu hóa khuôn mặt...</span>
            </span>
            <span className="text-slate-400">Tiến độ ước tính: {Math.round(progress)}%</span>
          </div>
          <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden">
            <div
              className="bg-gradient-to-r from-purple-500 to-indigo-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
          <p className="text-[10px] text-slate-400 italic">Quá trình này mất khoảng 1-2 phút tùy số lượng ảnh do Playwright phải tương tác với Google Labs FX thật.</p>
        </div>
      )}

      {/* 3. Visual Gallery & Asset Confirmation */}
      {isAssetsLoading ? (
        <div className="text-center py-8">
          <Loader2 className="w-8 h-8 animate-spin text-purple-500 mx-auto mb-2" />
          <p className="text-xs text-slate-400">Đang đồng bộ thư viện ảnh...</p>
        </div>
      ) : assets && assets.length > 0 ? (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h4 className="font-bold text-sm text-slate-200">Thư viện chân dung KOC ảo ({assets.length} ảnh)</h4>
            <span className="text-[10px] text-slate-400">Di chuột vào ảnh để xác nhận ảnh Master chính</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
            {assets.map((asset) => {
              const isConfirmed = confirmedMainFile !== null && asset.filename === "portrait.png";
              // Face score nếu có trong asset metadata
              const faceScore: number | undefined = (asset as any).face_score;
              const scoreColor = faceScore === undefined
                ? ""
                : faceScore >= 0.90
                  ? "bg-green-500"
                  : faceScore >= 0.85
                    ? "bg-yellow-500"
                    : "bg-red-500";
              return (
                <div
                  key={asset.filename}
                  className={`group relative rounded-xl overflow-hidden aspect-square border-2 transition ${
                    isConfirmed 
                      ? "border-green-500 shadow-lg shadow-green-500/10" 
                      : "border-white/5 hover:border-purple-500/50"
                  }`}
                >
                  <img
                    src={`${api.defaults.baseURL}/api/v1/visual/${kocId}/assets/${asset.filename}`}
                    alt="KOC portrait variation"
                    className="w-full h-full object-cover transition duration-300 group-hover:scale-105"
                  />

                  {/* Hover Overlay */}
                  <div className="absolute inset-0 bg-slate-950/80 opacity-0 group-hover:opacity-100 transition flex flex-col items-center justify-center p-3 text-center space-y-2">
                    <button
                      onClick={() => setPreviewModal(asset.filename)}
                      className="p-2 bg-slate-900/80 hover:bg-slate-800 text-white rounded-lg border border-white/10 text-xs flex items-center space-x-1.5 cursor-pointer"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Xem to</span>
                    </button>

                    <button
                      onClick={() => handleConfirmMain(asset.filename)}
                      disabled={isSelecting}
                      className="w-full bg-purple-600 hover:bg-purple-500 text-white py-1.5 rounded-lg text-[10px] font-bold flex items-center justify-center space-x-1 cursor-pointer disabled:opacity-50"
                    >
                      {isSelecting ? (
                        <Loader2 className="w-3 h-3 animate-spin" />
                      ) : (
                        <>
                          <Check className="w-3 h-3" />
                          <span>Chọn làm ảnh Master</span>
                        </>
                      )}
                    </button>
                  </div>

                  {isConfirmed && (
                    <span className="absolute top-2 right-2 bg-green-500 text-white p-1 rounded-full text-xs shadow-md">
                      <Check className="w-3.5 h-3.5" />
                    </span>
                  )}

                  {/* Face similarity score badge */}
                  {faceScore !== undefined && (
                    <span className={`absolute top-2 left-2 ${scoreColor} text-white text-[9px] font-bold px-1.5 py-0.5 rounded-full shadow`}>
                      {faceScore >= 0.90 ? (
                        <span className="flex items-center space-x-0.5"><Shield className="w-2.5 h-2.5" /><span>{(faceScore * 100).toFixed(0)}%</span></span>
                      ) : faceScore >= 0.85 ? (
                        <span className="flex items-center space-x-0.5"><AlertTriangle className="w-2.5 h-2.5" /><span>{(faceScore * 100).toFixed(0)}%</span></span>
                      ) : (
                        <span>{(faceScore * 100).toFixed(0)}%</span>
                      )}
                    </span>
                  )}
                </div>
              );
            })}
          </div>

          {/* Action section to continue */}
          {confirmedMainFile && (
            <div className="pt-4 border-t border-white/5 flex justify-between items-center">
              <div className="flex items-center space-x-2 text-xs text-green-400 font-bold">
                <Check className="w-4 h-4" />
                <span>Đã thiết lập Ảnh đại diện Master thành công!</span>
              </div>
              <button
                onClick={onNextPhase}
                className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-green-600/20 cursor-pointer"
              >
                <span>Tiếp tục Phase 3</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}

        </div>
      ) : (
        /* Empty State */
        <div className="glass-panel py-12 px-6 rounded-2xl border border-white/5 text-center flex flex-col items-center justify-center space-y-3">
          <div className="p-3 bg-purple-600/10 rounded-xl">
            <Image className="w-8 h-8 text-purple-400" />
          </div>
          <div>
            <h4 className="font-bold text-white text-sm">Chưa có chân dung KOC</h4>
            <p className="text-xs text-slate-400 mt-1 max-w-sm">Vui lòng ấn "Vẽ chân dung KOC" để ra lệnh cho AI sinh ảnh hàng loạt qua Google Labs FX.</p>
          </div>
        </div>
      )}

      {/* Full Image Preview Modal */}
      {previewModal && (
        <div className="fixed inset-0 bg-black/90 z-50 flex items-center justify-center p-4 animate-fade-in">
          <div className="relative max-w-3xl w-full max-h-[85vh] overflow-hidden glass-panel rounded-2xl border border-white/15 p-4 flex flex-col">
            <button
              onClick={() => setPreviewModal(null)}
              className="absolute top-4 right-4 bg-slate-900/80 border border-white/10 text-white p-2 rounded-xl hover:bg-slate-800 transition cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
            <div className="w-full flex-grow flex items-center justify-center overflow-hidden rounded-xl bg-slate-950 mt-8">
              <img
                src={`${api.defaults.baseURL}/api/v1/visual/${kocId}/assets/${previewModal}`}
                alt="Full preview"
                className="max-w-full max-h-[60vh] object-contain"
              />
            </div>
            <div className="mt-4 flex justify-between items-center text-xs">
              <span className="text-slate-400 font-medium">Filename: {previewModal}</span>
              <button
                onClick={() => {
                  handleConfirmMain(previewModal);
                  setPreviewModal(null);
                }}
                className="bg-purple-600 hover:bg-purple-500 text-white px-4 py-2 rounded-xl font-bold flex items-center space-x-1 cursor-pointer"
              >
                <Check className="w-3.5 h-3.5" />
                <span>Chọn làm ảnh chính</span>
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};
export default VisualIdentityPanel;

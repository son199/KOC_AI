import React, { useState, useEffect } from "react";
import {
  Shield,
  ShieldCheck,
  AlertTriangle,
  Ban,
  Loader2,
  Eye,
  Check,
  ChevronRight,
  RefreshCw,
  AlertCircle
} from "lucide-react";
import { toast } from "sonner";
import { useLoadScript } from "../hooks/useScriptEngine";
import {
  useRunCompliance,
  useRewriteUnsafeScript,
  useLatestComplianceReport
} from "../hooks/useCompliance";
import type { KOCProfileResponse, ReviewScript, ProductInfo } from "@/types/koc";

interface Props {
  readonly kocId: string;
  readonly koc: KOCProfileResponse;
  readonly onNextPhase?: () => void;
}

const RISK_BADGES: Record<string, string> = {
  low: "bg-green-950/40 text-green-300 border-green-500/30",
  medium: "bg-amber-950/40 text-amber-300 border-amber-500/30",
  high: "bg-orange-950/40 text-orange-300 border-orange-500/30",
  blocked: "bg-red-950/40 text-red-300 border-red-500/30"
};

export const ComplianceEditor: React.FC<Props> = ({ kocId, koc, onNextPhase }) => {
  const [strictMode, setStrictMode] = useState(true);
  const [activeScript, setActiveScript] = useState<ReviewScript | null>(null);
  const [isRewritten, setIsRewritten] = useState(false);
  const [isRewritingLoop, setIsRewritingLoop] = useState(false);

  // Get script filename from asset paths
  const scriptPath = koc.asset_paths?.["test_review_script"] || "";
  const scriptFilename = scriptPath.split("/").pop() || null;

  // Load the confirmed script
  const { data: originalScript, isLoading: isLoadingScript } = useLoadScript(kocId, scriptFilename);

  // Load latest compliance report from server
  const { data: latestReport, isLoading: isLoadingReport, refetch: refetchReport } = useLatestComplianceReport(kocId);

  // Mutations
  const runCheck = useRunCompliance(kocId);
  const rewriteScript = useRewriteUnsafeScript(kocId);

  // Sync activeScript with original script when loaded
  useEffect(() => {
    if (originalScript && !isRewritten) {
      setActiveScript(originalScript);
    }
  }, [originalScript, isRewritten]);

  const handleRunCheck = () => {
    if (!activeScript) {
      toast.error("Không có script để kiểm tra.");
      return;
    }

    // Try to load product info from localStorage or fallback
    const savedProduct = localStorage.getItem(`koc_product_${kocId}`);
    let product: ProductInfo;
    try {
      product = savedProduct ? JSON.parse(savedProduct) : {
        product_name: koc.main_niche,
        product_category: koc.main_niche,
        key_features: [],
        target_customer: [],
        pain_points: [],
        objections: [],
        evidence: []
      };
    } catch {
      product = {
        product_name: koc.main_niche,
        product_category: koc.main_niche,
        key_features: [],
        target_customer: [],
        pain_points: [],
        objections: [],
        evidence: []
      };
    }

    runCheck.mutate(
      {
        script: activeScript,
        product,
        platform: (activeScript as any).platform || "tiktok",
        strict_mode: strictMode
      },
      {
        onSuccess: (res) => {
          refetchReport();
          if (res.passed) {
            toast.success("Kiểm tra Compliance thành công! Script đã an toàn.");
            setIsRewritten(false);
          } else {
            toast.warning(`Phát hiện cảnh báo rủi ro ở mức độ: ${res.overall_risk.toUpperCase()}`);
          }
        },
        onError: (err) => {
          toast.error(err.message || "Kiểm tra Compliance thất bại.");
        }
      }
    );
  };

  const handleRewrite = async () => {
    if (!latestReport || !activeScript) return;

    setIsRewritingLoop(true);
    let currentScript = activeScript;
    let currentReport = latestReport;
    let attempts = 0;
    const maxAttempts = 3;
    let pass = false;

    // Try to load product info from localStorage or fallback
    const savedProduct = localStorage.getItem(`koc_product_${kocId}`);
    let product: ProductInfo;
    try {
      product = savedProduct ? JSON.parse(savedProduct) : {
        product_name: koc.main_niche,
        product_category: koc.main_niche,
        key_features: [],
        target_customer: [],
        pain_points: [],
        objections: [],
        evidence: []
      };
    } catch {
      product = {
        product_name: koc.main_niche,
        product_category: koc.main_niche,
        key_features: [],
        target_customer: [],
        pain_points: [],
        objections: [],
        evidence: []
      };
    }

    try {
      while (attempts < maxAttempts) {
        attempts++;
        toast.info(`Đang sửa kịch bản bằng AI & quét kiểm tra lại (Lần ${attempts}/${maxAttempts})...`, { id: "rewrite-status" });
        
        // 1. Rewrite script using the current report
        const rewrittenScript = await rewriteScript.mutateAsync({
          script: currentScript,
          compliance_report: currentReport,
          preserve_timing: true
        });

        currentScript = rewrittenScript;
        setActiveScript(rewrittenScript);
        setIsRewritten(true);

        // 2. Immediately run compliance check on the rewritten script
        const checkResult = await runCheck.mutateAsync({
          script: rewrittenScript,
          product,
          platform: (rewrittenScript as any).platform || "tiktok",
          strict_mode: strictMode
        });

        // Refetch latest report to update UI
        await refetchReport();
        currentReport = checkResult;

        if (checkResult.passed) {
          pass = true;
          break;
        }
      }

      if (pass) {
        toast.success("Tự động viết lại kịch bản thành công! Script đã hoàn toàn đạt chuẩn chính sách.", { id: "rewrite-status" });
        setIsRewritten(false);
      } else {
        toast.warning(`Hệ thống đã viết lại ${maxAttempts} lần nhưng vẫn phát hiện cảnh báo ở mức độ: ${currentReport.overall_risk.toUpperCase()}. Bạn có thể chỉnh sửa thủ công hoặc thử lại!`, { id: "rewrite-status" });
      }
    } catch (err: any) {
      toast.error(err.message || "Tự động sửa kịch bản thất bại.", { id: "rewrite-status" });
    } finally {
      setIsRewritingLoop(false);
    }
  };

  const handleRestoreOriginal = () => {
    if (originalScript) {
      setActiveScript(originalScript);
      setIsRewritten(false);
      toast.info("Đã khôi phục script gốc.");
    }
  };

  const isPhase6Passed = koc.phase_status?.phase_6 === "passed";

  if (!scriptFilename) {
    return (
      <div className="glass-panel py-10 px-6 rounded-2xl border border-white/5 text-center flex flex-col items-center justify-center space-y-3">
        <div className="p-3 bg-red-950/20 rounded-xl border border-red-500/10">
          <AlertCircle className="w-8 h-8 text-red-400" />
        </div>
        <div>
          <h4 className="font-bold text-white text-sm">Chưa có Script được xác nhận</h4>
          <p className="text-xs text-slate-400 mt-1 max-w-sm">
            Vui lòng hoàn thành <strong>Phase 5 — Script Engine</strong> và xác nhận kịch bản trước khi thực hiện kiểm tra compliance.
          </p>
        </div>
      </div>
    );
  }

  if (isLoadingScript || isLoadingReport) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[30vh] space-y-4">
        <Loader2 className="w-10 h-10 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400">Đang đồng bộ dữ liệu compliance...</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in p-2">
      {/* 1. Header controls */}
      <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
        <div className="flex items-center space-x-2">
          <Shield className="w-5 h-5 text-indigo-400" />
          <h3 className="font-bold text-white text-base">Phase 6 — Compliance Guard (Kiểm soát Claim & Policy)</h3>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed">
          AI quét toàn bộ kịch bản để phát hiện các claim y tế/tài chính bị cấm, các bằng chứng giả (fake proof) hoặc từ ngữ quảng cáo sai sự thật. Đảm bảo nội dung video tuân thủ đúng policy của các nền tảng (TikTok Shop, Shopee Live, Reels).
        </p>

        <div className="flex items-center justify-between border-t border-white/5 pt-4">
          <div className="flex items-center space-x-2 cursor-pointer">
            <input
              type="checkbox"
              id="strictMode"
              checked={strictMode}
              onChange={(e) => setStrictMode(e.target.checked)}
              className="w-4 h-4 accent-indigo-600 rounded bg-slate-950 border-white/10"
            />
            <label htmlFor="strictMode" className="text-xs text-slate-300 select-none">
              Chế độ kiểm tra nghiêm ngặt (Strict Compliance)
            </label>
          </div>

          <div className="flex items-center space-x-3">
            {isRewritten && (
              <button
                onClick={handleRestoreOriginal}
                className="bg-slate-950/60 hover:bg-slate-900 border border-white/10 text-slate-300 rounded-xl px-4 py-2 text-xs font-bold transition flex items-center space-x-1.5 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Dùng script gốc</span>
              </button>
            )}
            <button
              onClick={handleRunCheck}
              disabled={runCheck.isPending || isRewritingLoop}
              className={`rounded-xl px-5 py-2 text-xs font-bold tracking-wide transition shadow-lg flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50 ${
                isRewritten
                  ? "bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500 text-white shadow-purple-600/30 animate-pulse border border-purple-400/30"
                  : "bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white shadow-indigo-600/20"
              }`}
            >
              {runCheck.isPending || isRewritingLoop ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Đang phân tích kịch bản...</span>
                </>
              ) : (
                <>
                  <Eye className="w-3.5 h-3.5" />
                  <span>Kiểm tra Compliance</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* 2. Compliance check output */}
      {latestReport && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Main Status & Quick Stats */}
          <div className="md:col-span-1 glass-panel p-6 rounded-2xl border border-white/10 flex flex-col justify-between space-y-6">
            <div className="space-y-4">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Trạng thái tổng quan</span>
              <div className={`p-4 rounded-xl border flex flex-col items-center justify-center text-center space-y-2 ${
                latestReport.passed 
                  ? "bg-green-950/15 border-green-500/20" 
                  : "bg-red-950/15 border-red-500/20"
              }`}>
                {latestReport.passed ? (
                  <>
                    <ShieldCheck className="w-10 h-10 text-green-400" />
                    <span className="text-sm font-bold text-green-300">ĐẠT CHUẨN POLICY</span>
                  </>
                ) : (
                  <>
                    <Ban className="w-10 h-10 text-red-400" />
                    <span className="text-sm font-bold text-red-300">CÓ CLAIM NGUY HIỂM</span>
                  </>
                )}
              </div>
            </div>

            <div className="space-y-3">
              <div className="flex justify-between items-center text-xs">
                <span className="text-slate-400">Mức độ rủi ro (Risk):</span>
                <span className={`px-2.5 py-0.5 rounded-full border text-[10px] font-bold uppercase ${RISK_BADGES[latestReport.overall_risk] || RISK_BADGES.low}`}>
                  {latestReport.overall_risk}
                </span>
              </div>
              <div className="flex justify-between items-center text-xs border-t border-white/5 pt-2">
                <span className="text-slate-400">Claims phát hiện:</span>
                <span className="font-semibold text-white">{latestReport.claim_risks.length}</span>
              </div>
              <div className="flex justify-between items-center text-xs border-t border-white/5 pt-2">
                <span className="text-slate-400">Cảnh báo platform:</span>
                <span className="font-semibold text-white">{latestReport.platform_warnings.length}</span>
              </div>
            </div>

            {!latestReport.passed && (
              <button
                onClick={handleRewrite}
                disabled={rewriteScript.isPending || runCheck.isPending || isRewritingLoop}
                className="w-full bg-slate-900 border border-white/10 hover:bg-slate-800 text-white rounded-xl py-2.5 text-xs font-bold transition flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
              >
                {rewriteScript.isPending || runCheck.isPending || isRewritingLoop ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Đang tự động sửa & kiểm tra...</span>
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-4 h-4 text-purple-400" />
                    <span>Tự động viết lại Script an toàn</span>
                  </>
                )}
              </button>
            )}
          </div>

          {/* Details / Issue Breakdown */}
          <div className="md:col-span-2 space-y-6">
            {/* Claim risks map */}
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Phân tích Claim & Cảnh báo từ ngữ</span>
              
              {latestReport.claim_risks.length === 0 ? (
                <div className="text-center py-6 text-slate-500 text-xs">
                  Không phát hiện cụm từ vi phạm chính sách hoặc claim rủi ro cao.
                </div>
              ) : (
                <div className="space-y-3 max-h-[300px] overflow-y-auto pr-1">
                  {latestReport.claim_risks.map((c, idx) => (
                    <div key={idx} className="bg-slate-950/40 border border-white/5 rounded-xl p-3.5 space-y-2 hover:border-white/10 transition">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-red-400 italic">"{c.claim_text}"</span>
                        <span className={`px-2 py-0.5 rounded-full border text-[9px] font-bold uppercase ${RISK_BADGES[c.risk_level] || RISK_BADGES.low}`}>
                          {c.risk_level}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-300">{c.reason}</p>
                      {c.suggested_rewrite && (
                        <div className="bg-green-950/20 border border-green-500/10 rounded-lg p-2 mt-1">
                          <p className="text-[10px] text-green-300/80 leading-relaxed">
                            💡 Gợi ý sửa: <span className="font-semibold text-green-200">"{c.suggested_rewrite}"</span>
                          </p>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Other warnings */}
            {(latestReport.platform_warnings.length > 0 || latestReport.missing_evidence_warnings.length > 0) && (
              <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Cảnh báo chính sách & Bằng chứng</span>
                <div className="space-y-2">
                  {latestReport.platform_warnings.map((w, idx) => (
                    <div key={`p-${idx}`} className="flex items-start space-x-2 bg-amber-950/15 border border-amber-500/10 rounded-lg px-3 py-2">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                      <p className="text-[11px] text-amber-300/80">{w}</p>
                    </div>
                  ))}
                  {latestReport.missing_evidence_warnings.map((w, idx) => (
                    <div key={`m-${idx}`} className="flex items-start space-x-2 bg-red-950/15 border border-red-500/10 rounded-lg px-3 py-2">
                      <Ban className="w-3.5 h-3.5 text-red-400 shrink-0 mt-0.5" />
                      <p className="text-[11px] text-red-300/80">{w}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 3. Script Editor Preview panel */}
      {activeScript && (
        <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4 animate-fade-in">
          <div className="flex items-center justify-between border-b border-white/5 pb-3">
            <span className="text-xs font-bold text-white flex items-center gap-1.5">
              <span>Kịch bản review đang hiển thị:</span>
              {isRewritten ? (
                <span className="text-purple-400 font-bold bg-purple-950/40 border border-purple-500/20 px-2 py-0.5 rounded text-[10px]">
                  [AI REWRITTEN - CHƯA KIỂM TRA]
                </span>
              ) : (
                <span className="text-slate-400 font-bold bg-slate-900 border border-white/5 px-2 py-0.5 rounded text-[10px]">
                  [ĐẠT CHUẨN & ĐÃ LƯU]
                </span>
              )}
            </span>
            <span className="text-[11px] text-slate-500 font-medium">~{activeScript.total_estimated_seconds}s</span>
          </div>

          {isRewritten && (
            <div className="bg-indigo-950/30 border border-indigo-500/20 rounded-xl p-4 text-xs text-indigo-300 space-y-2 animate-pulse">
              <div className="flex items-center space-x-2 font-bold">
                <AlertTriangle className="w-4 h-4 text-indigo-400" />
                <span>Kịch bản đã được tự động viết lại bằng AI</span>
              </div>
              <p className="leading-relaxed text-[11px] text-slate-300">
                Hệ thống đã tự động thay thế các cụm từ rủi ro cao/quảng cáo quá đà. Vui lòng bấm vào nút 
                <strong className="text-purple-300 mx-1">"Kiểm tra Compliance"</strong> 
                màu tím nhấp nháy ở trên để chạy quét lại và xác minh lại kịch bản mới này.
              </p>
              <p className="text-[10px] text-indigo-400 font-semibold">
                * Khi quét đạt chuẩn (Passed), script mới sẽ tự động lưu và cho phép bạn chuyển tiếp sang bước sản xuất video.
              </p>
            </div>
          )}

          <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
            {activeScript.segments.map((seg, idx) => (
              <div key={idx} className="border border-white/5 bg-slate-950/30 rounded-xl p-3 flex justify-between gap-4">
                <div className="space-y-1.5 flex-1">
                  <div className="flex items-center space-x-2">
                    <span className="text-[9px] font-bold uppercase px-2 py-0.5 rounded bg-slate-900 border border-white/10 text-slate-400">
                      #{seg.index + 1} {seg.role}
                    </span>
                    <span className="text-[10px] text-slate-500">{seg.estimated_seconds}s</span>
                    <span className="text-[10px] text-slate-500 italic">Emotion: {seg.emotion}</span>
                  </div>
                  <p className="text-xs text-white leading-relaxed">{seg.text}</p>
                  <p className="text-[10px] text-slate-500">🎬 Visual: {seg.visual_hint}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 4. Wizard control button (Tiếp tục Phase 7) */}
      {isPhase6Passed && (
        <div className="glass-panel p-6 rounded-2xl border border-green-500/20 bg-green-950/10 flex items-center justify-between">
          <div className="flex items-center space-x-2 text-xs text-green-400 font-bold">
            <Check className="w-4 h-4" />
            <span>Kịch bản đã hoàn toàn hợp lệ và an toàn! Phase 6 hoàn thành.</span>
          </div>
          <button
            onClick={onNextPhase}
            className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-green-600/20 cursor-pointer"
          >
            <span>Tiếp tục Phase 7 — KOC Test Video</span>
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
};

export default ComplianceEditor;

import React, { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  ChevronLeft,
  User,
  Image,
  Mic,
  Brain,
  ShieldAlert,
  Sparkles,
  CheckCircle2,
  FileText,
  ShieldCheck,
  Film,
  Package
} from "lucide-react";

import { useKOCDetail } from "../hooks/useKOCProfile";
import { toast } from "sonner";
import { VisualIdentityPanel } from "../components/VisualIdentityPanel";
import { VoiceIdentityPanel } from "../components/VoiceIdentityPanel";
import { SalesBrainPanel } from "../components/SalesBrainPanel";
import { ScriptEditorPanel } from "../components/ScriptEditorPanel";
import { ComplianceEditor } from "../components/ComplianceEditor";
import { VideoPreviewPanel } from "../components/VideoPreviewPanel";
import { FinalReadinessPanel } from "../components/FinalReadinessPanel";

export const KOCDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  
  const { data: koc, isLoading, isError } = useKOCDetail(id || "");
  const [activeTab, setActiveTab] = useState<
    | "profile"
    | "visual"
    | "voice"
    | "sales-brain"
    | "script-engine"
    | "compliance-guard"
    | "video-preview"
    | "final-readiness"
  >("profile");

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] space-y-4">
        <div className="w-10 h-10 border-4 border-purple-500 border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400">Đang đồng bộ hồ sơ KOC...</p>
      </div>
    );
  }

  if (isError || !koc) {
    return (
      <div className="glass-panel p-8 rounded-2xl text-center border border-red-500/20 max-w-lg mx-auto space-y-4">
        <ShieldAlert className="w-10 h-10 text-red-500 mx-auto" />
        <div>
          <h3 className="font-bold text-white">Lỗi tải dữ liệu KOC</h3>
          <p className="text-xs text-slate-400 mt-1">Không tìm thấy KOC này hoặc máy chủ gặp sự cố.</p>
        </div>
        <Link to="/kocs" className="text-purple-400 hover:underline text-xs inline-block">← Quay về danh sách</Link>
      </div>
    );
  }

  const handleNextPhase = (
    nextTab:
      | "visual"
      | "voice"
      | "sales-brain"
      | "script-engine"
      | "compliance-guard"
      | "video-preview"
      | "final-readiness"
  ) => {
    setActiveTab(nextTab);
    toast.success(`Chuyển tiếp thành công sang thiết lập tiếp theo!`);
  };

  return (
    <div className="space-y-6 animate-fade-in p-2">
      {/* Header bar */}
      <div className="flex items-center space-x-3">
        <button
          onClick={() => navigate("/kocs")}
          className="p-2 bg-slate-950/60 border border-white/10 rounded-xl hover:bg-slate-900 transition text-slate-400 hover:text-white cursor-pointer"
        >
          <ChevronLeft className="w-4.5 h-4.5" />
        </button>
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-2xl font-bold tracking-tight text-white">{koc.name}</h1>
            <span className="bg-purple-900/30 border border-purple-500/20 text-purple-300 text-[10px] px-2 py-0.5 rounded font-bold uppercase">
              {koc.market}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">ID: {koc.id}</p>
        </div>
      </div>

      {/* Tabs navigation bar */}
      <div className="flex border-b border-white/5 space-x-4 overflow-x-auto pb-1">
        {[
          { id: "profile", label: "1. Core Profile", icon: User },
          { id: "visual", label: "2. Visual Identity", icon: Image, status: koc.phase_status?.phase_2 },
          { id: "voice", label: "3. Voice Identity", icon: Mic, status: koc.phase_status?.phase_3 },
          { id: "sales-brain", label: "4. Sales Brain", icon: Brain, status: koc.phase_status?.phase_4 },
          { id: "script-engine", label: "5. Script Engine", icon: FileText, status: koc.phase_status?.phase_5 },
          { id: "compliance-guard", label: "6. Compliance Guard", icon: ShieldCheck, status: koc.phase_status?.phase_6 },
          { id: "video-preview", label: "7. Test Video", icon: Film, status: koc.phase_status?.phase_7 },
          { id: "final-readiness", label: "8. Package Export", icon: Package, status: koc.phase_status?.phase_8 }
        ].map((tab) => {
          const TabIcon = tab.icon;
          const isActive = activeTab === tab.id;
          const isPassed = tab.status === "passed";
          
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex items-center space-x-2 py-3 px-1 border-b-2 text-xs font-bold transition cursor-pointer ${
                isActive
                  ? "border-purple-500 text-white"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <TabIcon className="w-4 h-4" />
              <span>{tab.label}</span>
              {isPassed && <CheckCircle2 className="w-3.5 h-3.5 text-green-400 fill-green-950/30" />}
            </button>
          );
        })}
      </div>

      {/* Active tab content panels */}
      <div className="pt-2">
        {activeTab === "profile" && (
          <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-6">
            <div className="flex items-center space-x-2">
              <Sparkles className="w-5 h-5 text-purple-400" />
              <h3 className="font-bold text-white text-base">Hồ sơ KOC Core Identity</h3>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
              <div className="space-y-4">
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Thị trường</span>
                  <span className="font-semibold text-white">{koc.market}</span>
                </div>
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Giới tính</span>
                  <span className="font-semibold text-white capitalize">{koc.gender}</span>
                </div>
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Độ tuổi</span>
                  <span className="font-semibold text-white">{koc.age_range} tuổi</span>
                </div>
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Lĩnh vực chính (Niche)</span>
                  <span className="font-semibold text-white capitalize">{koc.main_niche}</span>
                </div>
              </div>

              <div className="space-y-4">
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Trình độ chuyên môn</span>
                  <span className="font-semibold text-white capitalize">{koc.expertise_level}</span>
                </div>
                <div className="flex justify-between border-b border-white/5 py-2">
                  <span className="text-slate-400">Phong cách nội dung</span>
                  <span className="font-semibold text-white capitalize">{koc.content_style}</span>
                </div>
                <div className="flex flex-col space-y-2 py-2">
                  <span className="text-slate-400">Khán giả mục tiêu</span>
                  <div className="flex flex-wrap gap-1.5">
                    {koc.audience?.map((item, idx) => (
                      <span key={idx} className="bg-slate-900 border border-white/10 text-xs px-2.5 py-0.5 rounded text-slate-300 font-semibold">{item}</span>
                    ))}
                  </div>
                </div>
                <div className="flex flex-col space-y-2 py-2">
                  <span className="text-slate-400">Tính cách cố định</span>
                  <div className="flex flex-wrap gap-1.5">
                    {koc.personality?.map((item, idx) => (
                      <span key={idx} className="bg-slate-900 border border-white/10 text-xs px-2.5 py-0.5 rounded text-slate-300 font-semibold">{item}</span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "visual" && (
          <VisualIdentityPanel kocId={koc.id} onNextPhase={() => handleNextPhase("voice")} />
        )}

        {activeTab === "voice" && (
          <VoiceIdentityPanel kocId={koc.id} onNextPhase={() => handleNextPhase("sales-brain")} />
        )}

        {activeTab === "sales-brain" && (
          <SalesBrainPanel kocId={koc.id} onNextPhase={() => handleNextPhase("script-engine")} />
        )}

        {activeTab === "script-engine" && (
          <ScriptEditorPanel kocId={koc.id} onNextPhase={() => handleNextPhase("compliance-guard")} />
        )}

        {activeTab === "compliance-guard" && (
          <ComplianceEditor kocId={koc.id} koc={koc} onNextPhase={() => handleNextPhase("video-preview")} />
        )}

        {activeTab === "video-preview" && (
          <VideoPreviewPanel kocId={koc.id} koc={koc} onNextPhase={() => handleNextPhase("final-readiness")} />
        )}

        {activeTab === "final-readiness" && (
          <FinalReadinessPanel kocId={koc.id} koc={koc} />
        )}
      </div>
    </div>
  );
};
export default KOCDetailPage;

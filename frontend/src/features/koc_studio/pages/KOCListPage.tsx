import React from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Users, Globe, Sparkles } from "lucide-react";
import { useKOCList } from "../hooks/useKOCProfile";

export const KOCListPage: React.FC = () => {
  const navigate = useNavigate();
  const { data: kocs, isLoading, isError } = useKOCList();

  const calculateCompletion = (phaseStatus?: Record<string, string> | null) => {
    const total = 8;
    const passed = Object.values(phaseStatus || {}).filter((status) => status === "passed").length;
    return Math.round((passed / total) * 100);
  };

  return (
    <div className="space-y-8 animate-fade-in p-6">
      
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white flex items-center space-x-2">
            <span>KOC Identity Studio</span>
            <Sparkles className="w-5 h-5 text-purple-400 animate-pulse" />
          </h1>
          <p className="text-sm text-slate-400 mt-1">Danh sách chân dung KOC ảo hoạt động bán hàng tiếp thị.</p>
        </div>
        <button
          onClick={() => navigate("/kocs/new")}
          className="bg-purple-600 hover:bg-purple-500 text-white rounded-xl px-5 py-3 text-sm font-bold flex items-center space-x-2 transition shadow-lg shadow-purple-600/20 cursor-pointer self-start"
        >
          <Plus className="w-4 h-4" />
          <span>Tạo KOC Mới</span>
        </button>
      </div>

      {/* Loading Skeleton */}
      {isLoading && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {[1, 2, 3].map((idx) => (
            <div key={idx} className="glass-card rounded-2xl p-6 h-56 border border-white/5 animate-pulse flex flex-col justify-between">
              <div className="space-y-3">
                <div className="h-5 w-1/2 bg-white/10 rounded-md" />
                <div className="h-4 w-3/4 bg-white/5 rounded-md" />
              </div>
              <div className="h-8 w-full bg-white/10 rounded-xl" />
            </div>
          ))}
        </div>
      )}

      {/* Error state */}
      {isError && (
        <div className="glass-panel p-8 rounded-2xl text-center text-red-400">
          <p className="font-semibold">Không thể kết nối đến máy chủ API.</p>
          <p className="text-xs text-slate-500 mt-1">Vui lòng đảm bảo backend FastAPI đang chạy trên cổng 8000.</p>
        </div>
      )}

      {/* Empty state */}
      {!isLoading && !isError && (!kocs || kocs.length === 0) && (
        <div className="glass-panel py-16 px-8 rounded-3xl text-center max-w-lg mx-auto flex flex-col items-center justify-center space-y-4 border border-white/5">
          <div className="p-4 bg-purple-600/10 rounded-2xl border border-purple-500/20">
            <Users className="w-10 h-10 text-purple-400" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">Chưa có KOC nào</h3>
            <p className="text-sm text-slate-400 mt-1 max-w-sm">Hãy khởi tạo KOC ảo đầu tiên để bắt đầu sinh kịch bản và làm video review sản phẩm.</p>
          </div>
          <button
            onClick={() => navigate("/kocs/new")}
            className="bg-purple-600/20 hover:bg-purple-600/30 text-purple-300 border border-purple-500/30 px-5 py-2.5 rounded-xl text-xs font-semibold transition cursor-pointer"
          >
            Tạo KOC Đầu Tiên
          </button>
        </div>
      )}

      {/* KOC Grid list */}
      {!isLoading && !isError && kocs && kocs.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {kocs.map((koc) => {
            const pct = calculateCompletion(koc.phase_status);
            return (
              <div
                key={koc.id}
                onClick={() => navigate(`/kocs/${koc.id}`)}
                className="glass-card rounded-2xl p-6 border border-white/5 cursor-pointer flex flex-col justify-between h-56 group"
              >
                <div>
                  <div className="flex justify-between items-start">
                    <h3 className="font-bold text-lg text-white group-hover:text-purple-400 transition truncate pr-4">
                      {koc.name}
                    </h3>
                    <span className="bg-slate-900 border border-white/10 text-xs px-2.5 py-1 rounded-md text-slate-400 font-semibold flex items-center space-x-1">
                      <Globe className="w-3.5 h-3.5" />
                      <span>{koc.market}</span>
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-2 font-medium flex items-center space-x-1">
                    <span className="capitalize">{koc.gender === "female" ? "👩 Nữ" : koc.gender === "male" ? "👨 Nam" : "👤 Khác"}</span>
                    <span className="text-slate-600">•</span>
                    <span>{koc.age_range} tuổi</span>
                  </p>
                  
                  <div className="flex flex-wrap gap-1.5 mt-3">
                    <span className="bg-purple-900/35 text-purple-300 text-[10px] px-2 py-0.5 rounded-md font-semibold border border-purple-500/10">
                      {koc.main_niche}
                    </span>
                    <span className="bg-indigo-900/35 text-indigo-300 text-[10px] px-2 py-0.5 rounded-md font-semibold border border-indigo-500/10">
                      {koc.content_style}
                    </span>
                  </div>
                </div>

                {/* Progress bar info */}
                <div className="space-y-2 mt-4 pt-4 border-t border-white/5">
                  <div className="flex justify-between text-[10px] font-bold">
                    <span className="text-slate-400">Tiến trình thiết lập (Completion)</span>
                    <span className="text-purple-400">{pct}%</span>
                  </div>
                  <div className="w-full bg-slate-950 rounded-full h-1.5 overflow-hidden">
                    <div
                      className="bg-gradient-to-r from-purple-500 to-indigo-500 h-full rounded-full transition-all duration-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

    </div>
  );
};
export default KOCListPage;

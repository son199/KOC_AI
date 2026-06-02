import React from "react";
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { Users, PlusCircle, Video, Radio, Settings, LogOut, CheckSquare } from "lucide-react";

import { KOCListPage } from "./features/koc_studio/pages/KOCListPage";
import { KOCProfileForm } from "./features/koc_studio/components/KOCProfileForm";
import { KOCDetailPage } from "./features/koc_studio/pages/KOCDetailPage";

const queryClient = new QueryClient();

// Sidebar Navigation Layout
const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();
  
  const navItems = [
    { path: "/kocs", label: "KOC Identity", icon: Users },
    { path: "/kocs/new", label: "Tạo KOC mới", icon: PlusCircle },
    { path: "/storyboards", label: "Kịch bản review", icon: CheckSquare },
    { path: "/videos", label: "Video thành phẩm", icon: Video },
    { path: "/analytics", label: "Số liệu báo cáo", icon: Radio },
  ];

  return (
    <div className="flex min-h-screen bg-[#020617] text-white">
      {/* 240px Sidebar */}
      <aside className="w-64 bg-[#090d1f] border-r border-white/5 flex flex-col justify-between p-4 flex-shrink-0">
        <div className="space-y-8">
          <div className="flex items-center space-x-3.5 px-3.5 py-4 border-b border-white/5">
            <div className="w-9 h-9 rounded-xl bg-purple-600 flex items-center justify-center font-black text-lg text-white shadow-lg shadow-purple-600/30">
              K
            </div>
            <div>
              <h2 className="text-sm font-extrabold tracking-wide uppercase">KOC Studio</h2>
              <p className="text-[10px] text-slate-500 font-bold uppercase">Affiliate Video AI</p>
            </div>
          </div>

          <nav className="space-y-1">
            {navItems.map((item) => {
              const isActive = item.path === "/kocs"
                ? (location.pathname === "/kocs" || (location.pathname.startsWith("/kocs/") && location.pathname !== "/kocs/new"))
                : location.pathname.startsWith(item.path);
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-xs font-semibold tracking-wide transition ${
                    isActive
                      ? "bg-purple-600 text-white shadow-md shadow-purple-600/10"
                      : "text-slate-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  <item.icon className={`w-4.5 h-4.5 ${isActive ? "text-white" : "text-slate-400"}`} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="space-y-4 pt-4 border-t border-white/5">
          <button className="flex items-center space-x-3 px-4 py-3 rounded-xl text-xs font-semibold text-slate-400 hover:bg-white/5 hover:text-white w-full text-left transition">
            <Settings className="w-4.5 h-4.5 text-slate-400" />
            <span>Cài đặt hệ thống</span>
          </button>
          <button className="flex items-center space-x-3 px-4 py-3 rounded-xl text-xs font-semibold text-red-400 hover:bg-red-500/10 w-full text-left transition">
            <LogOut className="w-4.5 h-4.5 text-red-400" />
            <span>Đăng xuất</span>
          </button>
        </div>
      </aside>

      {/* Main page container */}
      <main className="flex-grow p-8 overflow-y-auto">
        {children}
      </main>
    </div>
  );
};

// Create placeholders for other pages to avoid routing crash
const PlaceholderPage: React.FC<{ title: string }> = ({ title }) => (
  <div className="glass-panel p-8 rounded-2xl border border-white/10 text-center space-y-3">
    <h2 className="text-xl font-bold">{title}</h2>
    <p className="text-sm text-slate-400">Trang này đang được phát triển theo lộ trình của Phase kế tiếp.</p>
  </div>
);

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <Toaster position="top-right" richColors />
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/kocs" replace />} />
            <Route path="/kocs" element={<KOCListPage />} />
            <Route path="/kocs/new" element={<KOCProfileForm />} />
            <Route path="/kocs/:id" element={<KOCDetailPage />} />
            <Route path="/storyboards" element={<PlaceholderPage title="Quản lý kịch bản Review" />} />
            <Route path="/videos" element={<PlaceholderPage title="Thư viện Video sản xuất" />} />
            <Route path="/analytics" element={<PlaceholderPage title="Báo cáo số liệu hiệu suất" />} />
            <Route path="*" element={<Navigate to="/kocs" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
};
export default App;

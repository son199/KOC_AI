import React, { useState, useEffect } from "react";
import { Mic, Sparkles, Loader2, Check, Play, Volume2, ChevronRight, Wand2 } from "lucide-react";
import { toast } from "sonner";
import api from "../../../lib/api";
import { useKOCDetail } from "../hooks/useKOCProfile";
import {
  useVoicePresets,
  useVoiceTaskStatus,
  useKOCVoiceAssets,
  useGenerateVoiceSample,
  useConfirmVoice
} from "../hooks/useVoiceIdentity";

interface VoiceIdentityPanelProps {
  kocId: string;
  onNextPhase?: () => void;
}

export const VoiceIdentityPanel: React.FC<VoiceIdentityPanelProps> = ({ kocId, onNextPhase }) => {
  const { data: koc } = useKOCDetail(kocId);
  const { data: presets } = useVoicePresets();
  const { data: assets, refetch: refetchAssets, isLoading: isAssetsLoading } = useKOCVoiceAssets(kocId);

  // States
  const [taskId, setTaskId] = useState<string | null>(null);
  const [selectedPresetId, setSelectedPresetId] = useState<string>("female_young_warm");
  const [speed, setSpeed] = useState<number>(1.0);
  const [pitch, setPitch] = useState<number>(0);
  const [emotion, setEmotion] = useState<string>("friendly");
  const [stability, setStability] = useState<number>(0.75);

  // Speaking Style States
  const [tone, setTone] = useState<string>("friendly_expert");
  const [pace, setPace] = useState<string>("medium");
  const [sentenceStyle, setSentenceStyle] = useState<string>("conversational");
  const [ctaStyle, setCtaStyle] = useState<string>("friendly_invite");
  const [trustStyle, setTrustStyle] = useState<string>("honest_review");
  const [useSlang, setUseSlang] = useState<boolean>(false);

  // Script State
  const [sampleScript, setSampleScript] = useState<string>("");
  const [progress, setProgress] = useState<number>(0);
  const [currentlyPlaying, setCurrentlyPlaying] = useState<string | null>(null);
  const [audioElement, setAudioElement] = useState<HTMLAudioElement | null>(null);

  // API Mutations
  const { mutate: generateSample, isPending: isGenerating } = useGenerateVoiceSample(kocId);
  const { mutate: confirmVoice, isPending: isConfirming } = useConfirmVoice(kocId);
  const { data: taskData } = useVoiceTaskStatus(kocId, taskId);

  // Effect to automatically configure presets when selected
  useEffect(() => {
    if (presets) {
      const preset = presets.find((p) => p.id === selectedPresetId);
      if (preset) {
        setSpeed(preset.default_speed);
        setPitch(preset.default_pitch);
      }
    }
  }, [selectedPresetId, presets]);

  // Fake animated progress bar effect (ticks from 0 to 90% in 30s)
  useEffect(() => {
    let timer: NodeJS.Timeout;
    if (taskId && taskData?.status !== "SUCCESS" && taskData?.status !== "FAILURE") {
      setProgress(0);
      timer = setInterval(() => {
        setProgress((prev) => {
          if (prev >= 90) return 90;
          return prev + 3;
        });
      }, 1000);
    }
    return () => clearInterval(timer);
  }, [taskId, taskData]);

  // Handle Celery background task response
  useEffect(() => {
    if (taskData?.status === "SUCCESS") {
      setProgress(100);
      toast.success("AI đã hoàn thành tổng hợp giọng nói!");
      refetchAssets();
      if (taskData.result && taskData.result.voice_test_script) {
        setSampleScript(taskData.result.voice_test_script);
      }
      setTaskId(null);
    } else if (taskData?.status === "FAILURE") {
      toast.error(taskData.error || "Gặp sự cố khi tổng hợp giọng nói.");
      setTaskId(null);
    }
  }, [taskData, refetchAssets]);

  // Suggest speaking style based on KOC identity
  const handleAISuggestStyle = () => {
    if (!koc) return;
    
    // Simple heuristic-driven auto-generation based on niche & content style
    if (koc.main_niche === "tech") {
      setTone("friendly_expert");
      setPace("medium");
      setSentenceStyle("educational");
      setCtaStyle("expert_recommendation");
      setTrustStyle("evidence_based");
    } else if (koc.main_niche === "beauty" || koc.main_niche === "fashion") {
      setTone("energetic_friend");
      setPace("medium_fast");
      setSentenceStyle("story_driven");
      setCtaStyle("friendly_invite");
      setTrustStyle("personal_experience");
      setUseSlang(true);
    } else {
      setTone("honest_reviewer");
      setPace("medium");
      setSentenceStyle("conversational");
      setCtaStyle("soft_direct");
      setTrustStyle("honest_review");
    }
    toast.success("Đã phân tích KOC Profile và cập nhật Speaking Style phù hợp nhất!");
  };

  // Suggest sample script
  const handleAISuggestScript = () => {
    if (!koc) return;
    const name = koc.name;
    const niche = koc.main_niche;
    
    let defaultScript = `Chào mọi người, mình là ${name} đây. Hôm nay mình sẽ bật mí một món đồ cực hot thuộc ngành ${niche} mà ai cũng hỏi nha.`;
    if (koc.market === "VN") {
      defaultScript = `Chào mọi người, mình là ${name} đây. Hôm nay mình sẽ review chi tiết và bật mí một em bảo bối cực kỳ xịn sò thuộc ngành ${niche} nha!`;
    } else if (koc.market === "TH") {
      defaultScript = `สวัสดีค่ะทุกคน ${name} เองนะคะ วันนี้จะมารีวิวไอเทมเด็ดกลุ่ม ${niche} ที่ทุกคนถามถึงกันเยอะมากค่ะ`;
    } else if (koc.market === "ID") {
      defaultScript = `Halo semuanya, aku ${name}. Hari ini aku mau review produk ${niche} yang lagi viral banget ini.`;
    }

    setSampleScript(defaultScript);
    toast.success("Đã sinh kịch bản thử giọng tương thích thị trường!");
  };

  const handleTriggerGenerate = () => {
    if (!presets) return;
    const preset = presets.find((p) => p.id === selectedPresetId);
    if (!preset) return;

    const payload = {
      voice_config: {
        voice_id: preset.id,
        voice_name: preset.name,
        gender: preset.gender,
        tone: preset.tone as any,
        speed,
        pitch,
        emotion,
        stability
      },
      speaking_style: {
        tone,
        pace: pace as any,
        sentence_style: sentenceStyle,
        use_slang: useSlang,
        cta_style: ctaStyle,
        trust_style: trustStyle
      },
      sample_script: sampleScript || undefined
    };

    generateSample(payload, {
      onSuccess: (data) => {
        setTaskId(data.task_id);
        setProgress(0);
        toast.info("Đã gửi yêu cầu thu âm. AI đang tổng hợp qua máy chủ OmniVoice...");
      }
    });
  };

  const handlePlayAudio = (filename: string) => {
    if (currentlyPlaying === filename && audioElement) {
      audioElement.pause();
      setCurrentlyPlaying(null);
      return;
    }

    if (audioElement) {
      audioElement.pause();
    }

    const url = `${api.defaults.baseURL}/api/v1/voice/${kocId}/assets/${filename}`;
    const audio = new Audio(url);
    audio.play();
    setCurrentlyPlaying(filename);
    setAudioElement(audio);

    audio.onended = () => {
      setCurrentlyPlaying(null);
    };
  };

  const handleConfirmMainVoice = (filename: string) => {
    if (!presets) return;
    const preset = presets.find((p) => p.id === selectedPresetId);
    if (!preset) return;

    const payload = {
      selected_sample_filename: filename,
      voice_config: {
        voice_id: preset.id,
        voice_name: preset.name,
        gender: preset.gender,
        tone: preset.tone as any,
        speed,
        pitch,
        emotion,
        stability
      },
      speaking_style: {
        tone,
        pace: pace as any,
        sentence_style: sentenceStyle,
        use_slang: useSlang,
        cta_style: ctaStyle,
        trust_style: trustStyle
      }
    };

    confirmVoice(payload);
  };

  const isTaskRunning = taskId !== null && taskData?.status !== "SUCCESS" && taskData?.status !== "FAILURE";
  const confirmedVoiceFile = koc?.asset_paths?.sample_voice || null;
  const isPhase2Passed = koc?.phase_status?.phase_2 === "passed";

  if (!isPhase2Passed) {
    return (
      <div className="glass-panel p-8 rounded-2xl text-center border border-amber-500/20 max-w-lg mx-auto space-y-4">
        <div className="p-3.5 bg-amber-500/10 rounded-full w-14 h-14 flex items-center justify-center mx-auto">
          <Mic className="w-7 h-7 text-amber-400 animate-pulse" />
        </div>
        <div>
          <h3 className="font-bold text-white text-base">Yêu cầu hoàn thành Phase 2 trước</h3>
          <p className="text-xs text-slate-400 mt-2">Vui lòng khởi tạo và xác nhận chân dung (Visual Identity) cho KOC này trước khi thiết lập giọng nói cố định.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in p-2">
      
      {/* 1. Voice Preset selector catalog */}
      <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
        <div className="flex items-center space-x-2">
          <Volume2 className="w-5 h-5 text-purple-400" />
          <h3 className="font-bold text-white text-base">1. Lựa chọn Giọng nói Preset</h3>
        </div>
        <p className="text-xs text-slate-400">Chọn giọng nói cơ bản tương thích với giới tính và tính cách của KOC ảo.</p>
        
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
          {presets?.map((preset) => (
            <button
              key={preset.id}
              onClick={() => setSelectedPresetId(preset.id)}
              className={`text-left p-4 rounded-xl border transition flex flex-col justify-between h-36 ${
                selectedPresetId === preset.id
                  ? "bg-purple-600/25 border-purple-500 shadow-md shadow-purple-500/15"
                  : "bg-slate-950/40 border-white/10 text-slate-400 hover:border-white/20"
              }`}
            >
              <div>
                <span className="text-[10px] uppercase tracking-wider bg-slate-900 border border-white/10 px-2 py-0.5 rounded text-purple-300 font-bold block w-fit mb-2">
                  {preset.tone} • {preset.gender}
                </span>
                <h4 className="font-bold text-sm text-white mt-1">{preset.name}</h4>
              </div>
              <div className="text-[10px] text-slate-500 font-semibold capitalize">
                Niche: {preset.suitable_niches.join(", ")}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* 2. Fine tuning controls & Speaking Style */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        
        {/* Tuning controls */}
        <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
          <div className="flex items-center space-x-2">
            <Mic className="w-5 h-5 text-indigo-400" />
            <h3 className="font-bold text-white text-base">2. Tinh chỉnh Tần số Giọng (OmniVoice)</h3>
          </div>
          
          <div className="space-y-4">
            {/* Speed slider */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs font-semibold">
                <span className="text-slate-300">Tốc độ đọc (Speed)</span>
                <span className="text-purple-400">{speed.toFixed(2)}x</span>
              </div>
              <input
                type="range"
                min="0.75"
                max="1.25"
                step="0.05"
                value={speed}
                onChange={(e) => setSpeed(parseFloat(e.target.value))}
                className="w-full accent-purple-600 bg-slate-950 rounded-xl"
              />
            </div>

            {/* Pitch slider */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs font-semibold">
                <span className="text-slate-300">Cao độ giọng (Pitch)</span>
                <span className="text-purple-400">{pitch > 0 ? `+${pitch}` : pitch}</span>
              </div>
              <input
                type="range"
                min="-5"
                max="5"
                step="1"
                value={pitch}
                onChange={(e) => setPitch(parseInt(e.target.value))}
                className="w-full accent-purple-600 bg-slate-950 rounded-xl"
              />
            </div>

            {/* Emotion Selector */}
            <div className="flex flex-col space-y-1">
              <label className="text-xs font-semibold text-slate-300">Cảm xúc hội thoại</label>
              <select
                value={emotion}
                onChange={(e) => setEmotion(e.target.value)}
                className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
              >
                <option value="friendly">Friendly (Thân thiện)</option>
                <option value="excited">Excited (Năng lượng, hào hứng)</option>
                <option value="calm">Calm (Điềm tĩnh, ấm áp)</option>
                <option value="expert">Expert (Chuyên nghiệp)</option>
                <option value="sincere">Sincere (Chân thành)</option>
              </select>
            </div>

            {/* Stability slider */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs font-semibold">
                <span className="text-slate-300">Độ ổn định giọng (Stability)</span>
                <span className="text-purple-400">{Math.round(stability * 100)}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={stability}
                onChange={(e) => setStability(parseFloat(e.target.value))}
                className="w-full accent-purple-600 bg-slate-950 rounded-xl"
              />
            </div>
          </div>
        </div>

        {/* Speaking Style Builder */}
        <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Sparkles className="w-5 h-5 text-indigo-400" />
              <h3 className="font-bold text-white text-base">3. Phong cách phát âm nói chuyện</h3>
            </div>
            <button
              onClick={handleAISuggestStyle}
              className="text-[10px] font-bold text-purple-400 bg-purple-950/40 hover:bg-purple-950/60 border border-purple-800/30 px-3 py-1.5 rounded-lg flex items-center space-x-1 transition cursor-pointer"
            >
              <Wand2 className="w-3 h-3" />
              <span>AI Đề xuất style</span>
            </button>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="flex flex-col space-y-1">
              <label className="text-[11px] font-semibold text-slate-400">Tông giọng (Tone)</label>
              <select
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="bg-slate-950/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
              >
                <option value="friendly_expert">Friendly Expert</option>
                <option value="energetic_friend">Energetic Friend</option>
                <option value="calm_advisor">Calm Advisor</option>
                <option value="honest_reviewer">Honest Reviewer</option>
                <option value="luxury_consultant">Luxury Consultant</option>
              </select>
            </div>

            <div className="flex flex-col space-y-1">
              <label className="text-[11px] font-semibold text-slate-400">Nhịp nói (Pace)</label>
              <select
                value={pace}
                onChange={(e) => setPace(e.target.value)}
                className="bg-slate-950/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
              >
                <option value="slow">Chậm rãi (Slow)</option>
                <option value="medium">Tự nhiên (Medium)</option>
                <option value="medium_fast">Hơi nhanh (Medium Fast)</option>
                <option value="fast">Rất nhanh (Fast)</option>
              </select>
            </div>

            <div className="flex flex-col space-y-1">
              <label className="text-[11px] font-semibold text-slate-400">Kiểu câu (Sentence Style)</label>
              <select
                value={sentenceStyle}
                onChange={(e) => setSentenceStyle(e.target.value)}
                className="bg-slate-950/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
              >
                <option value="short_clear">Ngắn gọn, rõ ràng</option>
                <option value="conversational">Đàm thoại tự nhiên</option>
                <option value="emotional">Giàu cảm xúc</option>
                <option value="educational">Chia sẻ kiến thức</option>
                <option value="story_driven">Kể câu chuyện</option>
              </select>
            </div>

            <div className="flex flex-col space-y-1">
              <label className="text-[11px] font-semibold text-slate-400">Phong cách CTA</label>
              <select
                value={ctaStyle}
                onChange={(e) => setCtaStyle(e.target.value)}
                className="bg-slate-950/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
              >
                <option value="soft_direct">Điều hướng nhẹ nhàng</option>
                <option value="urgent_clear">Kêu gọi gấp gáp</option>
                <option value="friendly_invite">Thân thiện rủ mua</option>
                <option value="expert_recommendation">Chuyên gia khuyên dùng</option>
              </select>
            </div>
          </div>

          <div className="flex items-center space-x-2 pt-2">
            <input
              type="checkbox"
              id="useSlang"
              checked={useSlang}
              onChange={(e) => setUseSlang(e.target.checked)}
              className="w-4 h-4 accent-purple-600 rounded bg-slate-950 border-white/10"
            />
            <label htmlFor="useSlang" className="text-xs text-slate-300 select-none">Sử dụng từ lóng (Slang) phổ biến của Gen-Z</label>
          </div>
        </div>

      </div>

      {/* 3. Script Box & Queue action */}
      <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-purple-400" />
            <h3 className="font-bold text-white text-base">4. Kịch bản thử giọng ngắn (Sample Script)</h3>
          </div>
          <button
            onClick={handleAISuggestScript}
            className="text-[10px] font-bold text-indigo-400 bg-indigo-950/40 hover:bg-indigo-950/60 border border-indigo-800/30 px-3 py-1.5 rounded-lg flex items-center space-x-1 transition cursor-pointer"
          >
            <Wand2 className="w-3 h-3" />
            <span>AI Tạo script mẫu</span>
          </button>
        </div>
        
        <textarea
          value={sampleScript}
          onChange={(e) => setSampleScript(e.target.value)}
          placeholder="Hãy gõ nội dung hoặc ấn nút 'AI Tạo script mẫu' để có kịch bản tối ưu nhất dùng để thử giọng..."
          maxLength={600}
          className="w-full h-24 bg-slate-950/60 border border-white/10 rounded-xl p-4 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
        />

        <div className="flex justify-between items-center text-[10px] text-slate-500 font-semibold">
          <span>Khuyên dùng: 100 - 250 ký tự để thử giọng tối ưu.</span>
          <span>{sampleScript.length}/600 ký tự</span>
        </div>

        <button
          onClick={handleTriggerGenerate}
          disabled={isTaskRunning || isGenerating || !sampleScript.trim()}
          className="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition shadow-lg shadow-purple-600/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
        >
          {isGenerating || isTaskRunning ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Đang thu âm thử giọng...</span>
            </>
          ) : (
            <>
              <Mic className="w-4 h-4" />
              <span>Tổng hợp tệp thu âm thử giọng</span>
            </>
          )}
        </button>
      </div>

      {/* 4. Active progress tracking */}
      {isTaskRunning && (
        <div className="glass-panel p-6 rounded-2xl border border-purple-500/20 bg-purple-950/10 space-y-4 animate-pulse">
          <div className="flex items-center justify-between text-xs font-bold">
            <span className="text-purple-400 flex items-center space-x-1.5">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>OmniVoice đang phân tích kịch bản và xuất bản audio...</span>
            </span>
            <span className="text-slate-400">Tiến độ: {Math.round(progress)}%</span>
          </div>
          <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden">
            <div
              className="bg-gradient-to-r from-purple-500 to-indigo-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {/* 5. Generated Voice Gallery & Confirmation */}
      {isAssetsLoading ? (
        <div className="text-center py-8">
          <Loader2 className="w-8 h-8 animate-spin text-purple-500 mx-auto mb-2" />
          <p className="text-xs text-slate-400">Đang tìm các bản ghi giọng nói...</p>
        </div>
      ) : assets && assets.length > 0 ? (
        <div className="space-y-6">
          <h4 className="font-bold text-sm text-slate-200">Danh sách bản thu âm thử giọng ({assets.length})</h4>
          
          <div className="space-y-3">
            {assets.map((asset) => {
              const isConfirmed = confirmedVoiceFile !== null && asset.filename === confirmedVoiceFile;
              const isPlaying = currentlyPlaying === asset.filename;
              
              return (
                <div
                  key={asset.filename}
                  className={`flex flex-col sm:flex-row sm:items-center justify-between p-4 rounded-xl border transition gap-4 ${
                    isConfirmed
                      ? "bg-green-950/10 border-green-500/35"
                      : "bg-slate-950/30 border-white/5 hover:border-white/10"
                  }`}
                >
                  <div className="flex items-center space-x-3">
                    <button
                      onClick={() => handlePlayAudio(asset.filename)}
                      className={`p-3 rounded-lg border transition cursor-pointer ${
                        isPlaying
                          ? "bg-purple-600 border-purple-500 text-white animate-pulse"
                          : "bg-slate-900 border-white/10 text-slate-300 hover:text-white"
                      }`}
                    >
                      {isPlaying ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                    </button>
                    <div>
                      <h5 className="font-bold text-xs text-white">{asset.filename}</h5>
                      <p className="text-[10px] text-slate-500 mt-1 font-semibold">
                        Kích thước: {(asset.size_bytes / 1024).toFixed(1)} KB • Ngày tạo: {new Date(asset.created_at * 1000).toLocaleTimeString()}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2 self-end sm:self-auto">
                    {isConfirmed ? (
                      <span className="bg-green-600/20 text-green-300 border border-green-500/20 text-[10px] px-2.5 py-1 rounded-lg font-bold flex items-center space-x-1">
                        <Check className="w-3.5 h-3.5" />
                        <span>Giọng nói Master được chọn</span>
                      </span>
                    ) : (
                      <button
                        onClick={() => handleConfirmMainVoice(asset.filename)}
                        disabled={isConfirming}
                        className="bg-purple-600/10 hover:bg-purple-600/20 text-purple-300 border border-purple-500/20 rounded-xl px-4 py-2 text-xs font-bold transition cursor-pointer"
                      >
                        Chọn làm giọng chính
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {confirmedVoiceFile && (
            <div className="pt-4 border-t border-white/5 flex justify-between items-center">
              <div className="flex items-center space-x-2 text-xs text-green-400 font-bold">
                <Check className="w-4 h-4" />
                <span>Thiết lập Voice Identity cố định thành công!</span>
              </div>
              <button
                onClick={onNextPhase}
                className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-xl px-6 py-2.5 text-xs font-bold flex items-center space-x-1 shadow-lg shadow-green-600/20 cursor-pointer"
              >
                <span>Tiếp tục Phase 4 — Sales Brain</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}

        </div>
      ) : (
        <div className="glass-panel py-10 px-6 rounded-2xl border border-white/5 text-center flex flex-col items-center justify-center space-y-3">
          <div className="p-3 bg-purple-600/10 rounded-xl">
            <Mic className="w-8 h-8 text-purple-400" />
          </div>
          <div>
            <h4 className="font-bold text-white text-sm">Chưa có tệp thử giọng nói</h4>
            <p className="text-xs text-slate-400 mt-1 max-w-sm">Vui lòng ấn "AI Tạo script mẫu" rồi nhấn "Tổng hợp tệp thu âm thử giọng" để bắt đầu thiết lập Voice Identity.</p>
          </div>
        </div>
      )}

    </div>
  );
};
export default VoiceIdentityPanel;

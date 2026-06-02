import React, { useState, useEffect } from "react";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { X, Sparkles, HelpCircle, Loader2 } from "lucide-react";

import { useKOCStore } from "../../../store/kocStore";
import { useCreateKOC } from "../hooks/useKOCProfile";
import {
  Market,
  Gender,
  AgeRange,
  Niche,
  ExpertiseLevel,
  ContentStyle
} from "../../../types/koc";

// Define Zod validation schema
const formSchema = z.object({
  name: z.string().min(2, "Tên KOC phải có ít nhất 2 ký tự.").max(100, "Tên KOC tối đa 100 ký tự."),
  market: z.nativeEnum(Market, { required_error: "Vui lòng chọn thị trường." }),
  gender: z.nativeEnum(Gender, { required_error: "Vui lòng chọn giới tính." }),
  age_range: z.nativeEnum(AgeRange, { required_error: "Vui lòng chọn độ tuổi." }),
  main_niche: z.nativeEnum(Niche, { required_error: "Vui lòng chọn lĩnh vực chính." }),
  audience: z.array(z.string()).min(1, "Thêm ít nhất 1 tệp khán giả.").max(10, "Tối đa 10 tệp khán giả."),
  personality: z.array(z.string()).min(1, "Thêm ít nhất 1 tính cách.").max(8, "Tối đa 8 tính cách."),
  expertise_level: z.nativeEnum(ExpertiseLevel),
  content_style: z.nativeEnum(ContentStyle, { required_error: "Vui lòng chọn phong cách nội dung." })
});

type FormValues = z.infer<typeof formSchema>;

const mainNicheOptions = [
  { value: Niche.BEAUTY, label: "Beauty", icon: "💄" },
  { value: Niche.TECH, label: "Tech", icon: "📱" },
  { value: Niche.FASHION, label: "Fashion", icon: "👗" },
  { value: Niche.HEALTH, label: "Health", icon: "🏥" },
  { value: Niche.FOOD, label: "Food", icon: "🍔" },
  { value: Niche.TRAVEL, label: "Travel", icon: "✈️" },
  { value: Niche.FINANCE, label: "Finance", icon: "💵" },
  { value: Niche.PARENTING, label: "Parenting", icon: "👶" },
  { value: Niche.FITNESS, label: "Fitness", icon: "💪" }
];

export const KOCProfileForm: React.FC = () => {
  const { draft, setDraft, resetDraft } = useKOCStore();
  const { mutate: createKOC, isPending } = useCreateKOC();

  const [audienceInput, setAudienceInput] = useState("");
  const [personalityInput, setPersonalityInput] = useState("");

  const {
    register,
    handleSubmit,
    control,
    setValue,
    watch,
    formState: { errors }
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      name: draft.name || "",
      market: draft.market,
      gender: draft.gender,
      age_range: draft.age_range,
      main_niche: draft.main_niche,
      audience: draft.audience || [],
      personality: draft.personality || [],
      expertise_level: draft.expertise_level || ExpertiseLevel.INTERMEDIATE,
      content_style: draft.content_style
    }
  });

  const formValues = watch();
  const serializedValues = JSON.stringify(formValues);

  // Sync with Zustand draft store on any input updates
  useEffect(() => {
    setDraft(formValues);
  }, [serializedValues, setDraft]);

  const onSubmit = (data: FormValues) => {
    createKOC(data, {
      onSuccess: () => {
        resetDraft();
      }
    });
  };

  const addAudienceTagFromInput = (val: string) => {
    const trimmed = val.trim();
    if (trimmed) {
      const currentTags = formValues.audience || [];
      if (!currentTags.includes(trimmed) && currentTags.length < 10) {
        const updated = [...currentTags, trimmed];
        setValue("audience", updated, { shouldValidate: true });
      }
      setAudienceInput("");
    }
  };

  // Audience tag badge handlers
  const handleAddAudienceTag = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && audienceInput.trim()) {
      e.preventDefault();
      addAudienceTagFromInput(audienceInput);
    }
  };

  const handleRemoveAudienceTag = (index: number) => {
    const currentTags = formValues.audience || [];
    const updated = currentTags.filter((_, idx) => idx !== index);
    setValue("audience", updated, { shouldValidate: true });
  };

  const addPersonalityTagFromInput = (val: string) => {
    const trimmed = val.trim();
    if (trimmed) {
      const currentTags = formValues.personality || [];
      if (!currentTags.includes(trimmed) && currentTags.length < 8) {
        const updated = [...currentTags, trimmed];
        setValue("personality", updated, { shouldValidate: true });
      }
      setPersonalityInput("");
    }
  };

  // Personality tag badge handlers
  const handleAddPersonalityTag = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && personalityInput.trim()) {
      e.preventDefault();
      addPersonalityTagFromInput(personalityInput);
    }
  };

  const handleRemovePersonalityTag = (index: number) => {
    const currentTags = formValues.personality || [];
    const updated = currentTags.filter((_, idx) => idx !== index);
    setValue("personality", updated, { shouldValidate: true });
  };

  const handlePreSubmit = () => {
    if (audienceInput.trim()) {
      addAudienceTagFromInput(audienceInput);
    }
    if (personalityInput.trim()) {
      addPersonalityTagFromInput(personalityInput);
    }
  };

  return (
    <div className="max-w-4xl mx-auto glass-panel p-8 rounded-2xl border border-white/10 shadow-2xl relative overflow-hidden animate-slide-up">
      {/* Decorative background glow */}
      <div className="absolute -top-40 -right-40 w-96 h-96 bg-purple-600/20 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-pink-600/20 rounded-full blur-3xl pointer-events-none" />

      <div className="flex items-center space-x-3 mb-6 relative">
        <div className="p-2.5 bg-purple-600/30 rounded-xl border border-purple-500/20">
          <Sparkles className="w-6 h-6 text-purple-400" />
        </div>
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">Khởi tạo Hồ sơ KOC Core Identity</h2>
          <p className="text-sm text-muted-foreground">Thiết lập tính cách, tệp khán giả và phong cách nội dung để AI tạo dựng chân dung KOC.</p>
        </div>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6 relative">
        
        {/* Name input */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white flex items-center">
            Tên đại diện KOC <span className="text-purple-500 ml-1">*</span>
          </label>
          <input
            {...register("name")}
            type="text"
            placeholder="VD: Chi Pu Official, Beauty By Linh"
            className="w-full bg-slate-950/60 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-600 focus:border-transparent transition"
          />
          {errors.name && <span className="text-xs text-red-400 mt-1">{errors.name.message}</span>}
        </div>

        {/* Market & Content Style grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="flex flex-col">
            <label className="text-sm font-semibold mb-2 text-white">Thị trường hoạt động</label>
            <select
              {...register("market")}
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
            >
              <option value="" className="bg-slate-950">-- Chọn quốc gia --</option>
              <option value={Market.VN} className="bg-slate-950">🇻🇳 Việt Nam (VN)</option>
              <option value={Market.ID} className="bg-slate-950">🇮🇩 Indonesia (ID)</option>
              <option value={Market.TH} className="bg-slate-950">🇹🇭 Thái Lan (TH)</option>
              <option value={Market.MY} className="bg-slate-950">🇲🇾 Malaysia (MY)</option>
              <option value={Market.SG} className="bg-slate-950">🇸🇬 Singapore (SG)</option>
              <option value={Market.PH} className="bg-slate-950">🇵🇭 Philippines (PH)</option>
            </select>
            {errors.market && <span className="text-xs text-red-400 mt-1">{errors.market.message}</span>}
          </div>

          <div className="flex flex-col">
            <label className="text-sm font-semibold mb-2 text-white">Phong cách nội dung chính</label>
            <select
              {...register("content_style")}
              className="bg-slate-950/60 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition"
            >
              <option value="" className="bg-slate-950">-- Chọn phong cách --</option>
              <option value={ContentStyle.REVIEW} className="bg-slate-950">Review sản phẩm</option>
              <option value={ContentStyle.TUTORIAL} className="bg-slate-950">Tutorial hướng dẫn</option>
              <option value={ContentStyle.LIFESTYLE} className="bg-slate-950">Lifestyle phong cách sống</option>
              <option value={ContentStyle.UNBOXING} className="bg-slate-950">Unboxing mở hộp</option>
              <option value={ContentStyle.STORYTELLING} className="bg-slate-950">Storytelling kể chuyện</option>
            </select>
            {errors.content_style && <span className="text-xs text-red-400 mt-1">{errors.content_style.message}</span>}
          </div>
        </div>

        {/* Gender Choice (Radio cards) */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white">Giới tính chân dung</label>
          <Controller
            control={control}
            name="gender"
            render={({ field }) => (
              <div className="grid grid-cols-3 gap-4">
                {[
                  { value: Gender.FEMALE, label: "Nữ", desc: "Hình tượng dịu dàng, quyến rũ" },
                  { value: Gender.MALE, label: "Nam", desc: "Hình tượng lịch lãm, năng động" },
                  { value: Gender.NON_BINARY, label: "Khác", desc: "Phù hợp phong cách cá tính" }
                ].map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => field.onChange(opt.value)}
                    className={`flex flex-col text-left p-4 rounded-xl border transition ${
                      field.value === opt.value
                        ? "bg-purple-600/25 border-purple-500 shadow-md shadow-purple-500/10 text-white"
                        : "bg-slate-950/40 border-white/10 text-slate-400 hover:border-white/20"
                    }`}
                  >
                    <span className="font-semibold text-white mb-1">{opt.label}</span>
                    <span className="text-xs text-muted-foreground">{opt.desc}</span>
                  </button>
                ))}
              </div>
            )}
          />
          {errors.gender && <span className="text-xs text-red-400 mt-1">{errors.gender.message}</span>}
        </div>

        {/* Age Range Choice */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white">Độ tuổi đại diện</label>
          <Controller
            control={control}
            name="age_range"
            render={({ field }) => (
              <div className="flex flex-wrap gap-3">
                {[
                  { value: AgeRange.age_18_24, label: "18-24 tuổi (Thế hệ Z trẻ trung)" },
                  { value: AgeRange.age_25_34, label: "25-34 tuổi (Millennial hiện đại)" },
                  { value: AgeRange.age_35_44, label: "35-44 tuổi (Trưởng thành, tin cậy)" },
                  { value: AgeRange.age_45_plus, label: "Trên 45 tuổi (Kinh nghiệm, thực tế)" }
                ].map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => field.onChange(opt.value)}
                    className={`px-4 py-2 rounded-full border text-xs font-medium transition ${
                      field.value === opt.value
                        ? "bg-purple-600 border-purple-500 text-white shadow-md shadow-purple-500/15"
                        : "bg-slate-950/40 border-white/10 text-slate-400 hover:border-white/20"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            )}
          />
          {errors.age_range && <span className="text-xs text-red-400 mt-1">{errors.age_range.message}</span>}
        </div>

        {/* Main Niche grid */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white">Lĩnh vực chính (Main Niche)</label>
          <Controller
            control={control}
            name="main_niche"
            render={({ field }) => (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {mainNicheOptions.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => field.onChange(opt.value)}
                    className={`flex items-center space-x-2.5 p-3 rounded-xl border text-xs font-semibold transition ${
                      field.value === opt.value
                        ? "bg-purple-600/25 border-purple-500 text-white"
                        : "bg-slate-950/40 border-white/10 text-slate-400 hover:border-white/20"
                    }`}
                  >
                    <span className="text-lg">{opt.icon}</span>
                    <span>{opt.label}</span>
                  </button>
                ))}
              </div>
            )}
          />
          {errors.main_niche && <span className="text-xs text-red-400 mt-1">{errors.main_niche.message}</span>}
        </div>

        {/* Tag Audience inputs */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white flex items-center">
            Tệp khán giả hướng đến (Audience) 
            <span title="Nhập và ấn Enter"><HelpCircle className="w-3.5 h-3.5 ml-1 text-slate-400 cursor-pointer" /></span>
          </label>
          <div className="w-full bg-slate-950/60 border border-white/10 rounded-xl p-2 flex flex-wrap gap-2 focus-within:ring-2 focus-within:ring-purple-600 transition">
            {(formValues.audience || []).map((tag, idx) => (
              <span key={idx} className="bg-purple-600/35 border border-purple-500/20 text-purple-300 text-xs px-2.5 py-1 rounded-lg flex items-center space-x-1">
                <span>{tag}</span>
                <button type="button" onClick={() => handleRemoveAudienceTag(idx)}>
                  <X className="w-3 h-3 text-purple-400 hover:text-purple-200" />
                </button>
              </span>
            ))}
            <input
              type="text"
              value={audienceInput}
              onChange={(e) => setAudienceInput(e.target.value)}
              onKeyDown={handleAddAudienceTag}
              onBlur={(e) => addAudienceTagFromInput(e.target.value)}
              placeholder={formValues.audience?.length ? "" : "Gõ tag rồi nhấn Enter (VD: gen-z, mothers)"}
              className="bg-transparent border-transparent text-xs text-white placeholder-slate-500 focus:outline-none flex-grow min-w-[200px]"
            />
          </div>
          {errors.audience && <span className="text-xs text-red-400 mt-1">{errors.audience.message}</span>}
        </div>

        {/* Tag Personality inputs */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white flex items-center">
            Tính cách đại diện (Personality)
            <span title="Nhập và ấn Enter"><HelpCircle className="w-3.5 h-3.5 ml-1 text-slate-400 cursor-pointer" /></span>
          </label>
          <div className="w-full bg-slate-950/60 border border-white/10 rounded-xl p-2 flex flex-wrap gap-2 focus-within:ring-2 focus-within:ring-purple-600 transition">
            {(formValues.personality || []).map((tag, idx) => (
              <span key={idx} className="bg-purple-600/35 border border-purple-500/20 text-purple-300 text-xs px-2.5 py-1 rounded-lg flex items-center space-x-1">
                <span>{tag}</span>
                <button type="button" onClick={() => handleRemovePersonalityTag(idx)}>
                  <X className="w-3 h-3 text-purple-400 hover:text-purple-200" />
                </button>
              </span>
            ))}
            <input
              type="text"
              value={personalityInput}
              onChange={(e) => setPersonalityInput(e.target.value)}
              onKeyDown={handleAddPersonalityTag}
              onBlur={(e) => addPersonalityTagFromInput(e.target.value)}
              placeholder={formValues.personality?.length ? "" : "Gõ tính cách rồi nhấn Enter (VD: relatable, bubbly)"}
              className="bg-transparent border-transparent text-xs text-white placeholder-slate-500 focus:outline-none flex-grow min-w-[200px]"
            />
          </div>
          {errors.personality && <span className="text-xs text-red-400 mt-1">{errors.personality.message}</span>}
        </div>

        {/* Expertise level */}
        <div className="flex flex-col">
          <label className="text-sm font-semibold mb-2 text-white">Trình độ chuyên môn (Expertise Level)</label>
          <Controller
            control={control}
            name="expertise_level"
            render={({ field }) => (
              <div className="space-y-2">
                <input
                  type="range"
                  min="0"
                  max="2"
                  step="1"
                  value={
                    field.value === ExpertiseLevel.BEGINNER ? "0" :
                    field.value === ExpertiseLevel.INTERMEDIATE ? "1" : "2"
                  }
                  onChange={(e) => {
                    const idx = e.target.value;
                    field.onChange(
                      idx === "0" ? ExpertiseLevel.BEGINNER :
                      idx === "1" ? ExpertiseLevel.INTERMEDIATE : ExpertiseLevel.EXPERT
                    );
                  }}
                  className="w-full accent-purple-600 bg-slate-950 rounded-xl"
                />
                <div className="flex justify-between text-xs text-slate-400 px-1 font-semibold">
                  <span className={field.value === ExpertiseLevel.BEGINNER ? "text-purple-400" : ""}>Beginner (Cơ bản)</span>
                  <span className={field.value === ExpertiseLevel.INTERMEDIATE ? "text-purple-400" : ""}>Intermediate (Tầm trung)</span>
                  <span className={field.value === ExpertiseLevel.EXPERT ? "text-purple-400" : ""}>Expert (Chuyên gia)</span>
                </div>
              </div>
            )}
          />
        </div>

        {/* Submit */}
        <div className="pt-4">
          <button
            type="submit"
            onClick={handlePreSubmit}
            disabled={isPending}
            className="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white rounded-xl py-3.5 font-bold tracking-wide transition shadow-lg shadow-purple-600/30 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
          >
            {isPending ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                <span>Đang lưu hồ sơ KOC...</span>
              </>
            ) : (
              <>
                <span>Lưu Hồ Sơ KOC →</span>
              </>
            )}
          </button>
        </div>

      </form>
    </div>
  );
};
export default KOCProfileForm;

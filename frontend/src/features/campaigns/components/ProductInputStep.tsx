import React from "react";
import type { CampaignPlatform, CampaignGoal, CreateCampaignRequest } from "../../../types/koc";
import type { KOCProfileResponse } from "../../../types/koc";

interface ProductInputStepProps {
  readonly kocs: readonly KOCProfileResponse[];
  readonly value: Partial<CreateCampaignRequest>;
  readonly onChange: (patch: Partial<CreateCampaignRequest>) => void;
  readonly productImageFile: File | null;
  readonly onImageFileChange: (file: File | null) => void;
}

const PLATFORMS: { value: CampaignPlatform; label: string }[] = [
  { value: "tiktok", label: "TikTok" },
  { value: "shopee", label: "Shopee Video" },
  { value: "reels", label: "Instagram Reels" },
  { value: "youtube_shorts", label: "YouTube Shorts" },
];

const GOALS: { value: CampaignGoal; label: string }[] = [
  { value: "click", label: "Drive Clicks" },
  { value: "conversion", label: "Drive Conversions" },
  { value: "trust", label: "Build Trust" },
  { value: "education", label: "Educate Audience" },
];

export function ProductInputStep({
  kocs,
  value,
  onChange,
  productImageFile,
  onImageFileChange,
}: ProductInputStepProps) {
  const readyKocs = kocs.filter(
    (k) => k.phase_status?.phase_8 === "passed" || k.phase_status?.phase_7 === "passed"
  );

  const handleImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    onImageFileChange(file);
  };

  return (
    <div className="space-y-6">
      {/* KOC selector */}
      <div>
        <label htmlFor="koc-select" className="block text-sm font-medium text-gray-700 mb-1">
          KOC Profile
        </label>
        <select
          id="koc-select"
          value={value.koc_id ?? ""}
          onChange={(e) => onChange({ koc_id: e.target.value })}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        >
          <option value="">-- Select KOC --</option>
          {readyKocs.map((k) => (
            <option key={k.id} value={k.id}>
              {k.name} ({k.market} · {k.main_niche})
            </option>
          ))}
        </select>
        {readyKocs.length === 0 && (
          <p className="mt-1 text-xs text-amber-600">
            No KOC has completed Phase 7 yet. Complete Phase 7 first.
          </p>
        )}
      </div>

      {/* Product name */}
      <div>
        <label htmlFor="product-name" className="block text-sm font-medium text-gray-700 mb-1">
          Product Name
        </label>
        <input
          id="product-name"
          type="text"
          value={value.product_name ?? ""}
          onChange={(e) => onChange({ product_name: e.target.value })}
          placeholder="e.g. Vitamin C Serum 30ml"
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        />
      </div>

      {/* Product URL */}
      <div>
        <label htmlFor="product-url" className="block text-sm font-medium text-gray-700 mb-1">
          Product URL <span className="text-gray-400">(optional)</span>
        </label>
        <input
          id="product-url"
          type="url"
          value={value.product_url ?? ""}
          onChange={(e) => onChange({ product_url: e.target.value || null })}
          placeholder="https://shopee.vn/product/..."
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        />
      </div>

      {/* Product image upload */}
      <div>
        <label htmlFor="product-image" className="block text-sm font-medium text-gray-700 mb-1">
          Product Image <span className="text-gray-400">(optional — will create product_master)</span>
        </label>
        <input
          id="product-image"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={handleImageChange}
          className="w-full text-sm text-gray-600 file:mr-3 file:py-1.5 file:px-4 file:border-0 file:rounded-lg file:bg-indigo-50 file:text-indigo-700 file:font-medium hover:file:bg-indigo-100"
        />
        {productImageFile && (
          <p className="mt-1 text-xs text-green-600">Selected: {productImageFile.name}</p>
        )}
      </div>

      {/* Platform */}
      <div>
        <label htmlFor="platform" className="block text-sm font-medium text-gray-700 mb-1">
          Platform
        </label>
        <select
          id="platform"
          value={value.platform ?? "tiktok"}
          onChange={(e) => onChange({ platform: e.target.value as CampaignPlatform })}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        >
          {PLATFORMS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      {/* Duration */}
      <div>
        <label htmlFor="duration" className="block text-sm font-medium text-gray-700 mb-1">
          Video Duration: {value.duration_seconds ?? 45}s
        </label>
        <input
          id="duration"
          type="range"
          min={15}
          max={90}
          step={5}
          value={value.duration_seconds ?? 45}
          onChange={(e) => onChange({ duration_seconds: Number(e.target.value) })}
          className="w-full accent-indigo-600"
        />
        <div className="flex justify-between text-xs text-gray-400 mt-1">
          <span>15s</span>
          <span>90s</span>
        </div>
      </div>

      {/* Campaign goal */}
      <div>
        <label htmlFor="campaign-goal" className="block text-sm font-medium text-gray-700 mb-1">
          Campaign Goal
        </label>
        <select
          id="campaign-goal"
          value={value.campaign_goal ?? "click"}
          onChange={(e) => onChange({ campaign_goal: e.target.value as CampaignGoal })}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        >
          {GOALS.map((g) => (
            <option key={g.value} value={g.value}>
              {g.label}
            </option>
          ))}
        </select>
      </div>

      {/* Style hint */}
      <div>
        <label htmlFor="style-hint" className="block text-sm font-medium text-gray-700 mb-1">
          Style Hint <span className="text-gray-400">(optional)</span>
        </label>
        <input
          id="style-hint"
          type="text"
          value={value.style_hint ?? ""}
          onChange={(e) => onChange({ style_hint: e.target.value || null })}
          placeholder="e.g. energetic review, relatable everyday user"
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        />
      </div>
    </div>
  );
}

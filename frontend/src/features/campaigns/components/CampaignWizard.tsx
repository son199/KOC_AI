import React, { useState, useCallback } from "react";
import type {
  CreateCampaignRequest,
  CampaignResponse,
  CampaignScenePlan,
  KOCProfileResponse,
} from "../../../types/koc";
import { ProductInputStep } from "./ProductInputStep";
import { ScenePlanStep } from "./ScenePlanStep";
import { AssetGenerationStep } from "./AssetGenerationStep";
import { FinalRenderStep } from "./FinalRenderStep";
import {
  useCreateCampaign,
  useUploadProductImage,
  useIngestProduct,
  usePlanScenes,
  useGenerateImages,
  useGenerateClips,
  useGenerateAudio,
  useRenderFinal,
  useCampaignStatus,
} from "../hooks/useCampaign";

type WizardStep = "setup" | "scenes" | "assets" | "render";
type AssetStage = "images" | "clips" | "audio";

const STEPS: { key: WizardStep; label: string }[] = [
  { key: "setup", label: "1. Product & Settings" },
  { key: "scenes", label: "2. Scene Plan" },
  { key: "assets", label: "3. Generate Assets" },
  { key: "render", label: "4. Render & Download" },
];

interface CampaignWizardProps {
  readonly kocs: readonly KOCProfileResponse[];
}

export function CampaignWizard({ kocs }: CampaignWizardProps) {
  const [currentStep, setCurrentStep] = useState<WizardStep>("setup");
  const [form, setForm] = useState<Partial<CreateCampaignRequest>>({
    platform: "tiktok",
    duration_seconds: 45,
    campaign_goal: "click",
  });
  const [productImageFile, setProductImageFile] = useState<File | null>(null);
  const [campaignId, setCampaignId] = useState<string | null>(null);
  const [scenePlan, setScenePlan] = useState<CampaignScenePlan | null>(null);
  const [runningStage, setRunningStage] = useState<AssetStage | null>(null);
  const [stepError, setStepError] = useState<string | null>(null);

  // queries & mutations
  const { data: campaign, isLoading: isPolling } = useCampaignStatus(
    campaignId ?? "",
    !!campaignId
  );

  const createMut = useCreateCampaign();
  const uploadMut = useUploadProductImage(campaignId ?? "");
  const ingestMut = useIngestProduct(campaignId ?? "");
  const planMut = usePlanScenes(campaignId ?? "");
  const imgMut = useGenerateImages(campaignId ?? "");
  const clipMut = useGenerateClips(campaignId ?? "");
  const audioMut = useGenerateAudio(campaignId ?? "");
  const renderMut = useRenderFinal(campaignId ?? "");

  const patchForm = useCallback((patch: Partial<CreateCampaignRequest>) => {
    setForm((prev) => ({ ...prev, ...patch }));
  }, []);

  // ── Step 1: create campaign + optional upload + ingest ────────────────────

  const handleSetupNext = async () => {
    setStepError(null);
    try {
      if (!form.koc_id || !form.product_name) {
        setStepError("Please select a KOC and enter a product name.");
        return;
      }
      const payload: CreateCampaignRequest = {
        koc_id: form.koc_id,
        product_name: form.product_name,
        product_url: form.product_url ?? null,
        platform: form.platform ?? "tiktok",
        duration_seconds: form.duration_seconds ?? 45,
        campaign_goal: form.campaign_goal ?? "click",
        style_hint: form.style_hint ?? null,
      };

      const created = await createMut.mutateAsync(payload);
      setCampaignId(created.id);

      if (productImageFile) {
        await uploadMut.mutateAsync(productImageFile);
      }
      if (form.product_url) {
        await ingestMut.mutateAsync();
      }

      setCurrentStep("scenes");
    } catch (err) {
      setStepError(err instanceof Error ? err.message : JSON.stringify(err));
    }
  };

  // ── Step 2: plan scenes ───────────────────────────────────────────────────

  const handlePlanScenes = async () => {
    if (!campaignId) return;
    setStepError(null);
    try {
      const plan = await planMut.mutateAsync();
      setScenePlan(plan);
    } catch (err) {
      setStepError(err instanceof Error ? err.message : JSON.stringify(err));
    }
  };

  // ── Step 3: generate assets ───────────────────────────────────────────────

  const handleGenerateAsset = useCallback(
    async (stage: AssetStage) => {
      if (!campaignId) return;
      setRunningStage(stage);
      setStepError(null);
      try {
        if (stage === "images") await imgMut.mutateAsync();
        else if (stage === "clips") await clipMut.mutateAsync();
        else await audioMut.mutateAsync();
      } catch (err) {
        setStepError(err instanceof Error ? err.message : JSON.stringify(err));
      } finally {
        setRunningStage(null);
      }
    },
    [campaignId, imgMut, clipMut, audioMut]
  );

  // ── Step 4: render ────────────────────────────────────────────────────────

  const handleRender = async () => {
    if (!campaignId) return;
    setStepError(null);
    try {
      await renderMut.mutateAsync();
    } catch (err) {
      setStepError(err instanceof Error ? err.message : JSON.stringify(err));
    }
  };

  // ── Step navigation helpers ───────────────────────────────────────────────

  const canAdvance = (): boolean => {
    if (currentStep === "setup") return !!campaignId;
    if (currentStep === "scenes") return scenePlan !== null;
    if (currentStep === "assets") {
      const s = campaign?.status ?? "";
      return s === "audio_done" || s === "completed" || s === "clips_generated" || s === "clips_partial";
    }
    return false;
  };

  const goNext = () => {
    const keys = STEPS.map((s) => s.key);
    const idx = keys.indexOf(currentStep);
    if (idx < keys.length - 1) setCurrentStep(keys[idx + 1]);
  };

  const goBack = () => {
    const keys = STEPS.map((s) => s.key);
    const idx = keys.indexOf(currentStep);
    if (idx > 0) setCurrentStep(keys[idx - 1]);
  };

  // ── render ────────────────────────────────────────────────────────────────

  const isWorking =
    createMut.isPending ||
    uploadMut.isPending ||
    ingestMut.isPending ||
    planMut.isPending ||
    renderMut.isPending ||
    runningStage !== null;

  return (
    <div className="max-w-2xl mx-auto">
      {/* Step breadcrumb */}
      <nav className="flex items-center gap-2 mb-6 text-sm">
        {STEPS.map((step, i) => {
          const keys = STEPS.map((s) => s.key);
          const currentIdx = keys.indexOf(currentStep);
          const isActive = step.key === currentStep;
          const isDone = i < currentIdx;
          let btnClass: string;
          if (isActive) {
            btnClass = "bg-indigo-600 text-white";
          } else if (isDone) {
            btnClass = "bg-indigo-100 text-indigo-700 hover:bg-indigo-200 cursor-pointer";
          } else {
            btnClass = "bg-gray-100 text-gray-400 cursor-default";
          }
          return (
            <React.Fragment key={step.key}>
              <button
                type="button"
                onClick={() => isDone && setCurrentStep(step.key)}
                className={`px-3 py-1 rounded-full font-medium text-xs transition-colors ${btnClass}`}
              >
                {step.label}
              </button>
              {i < STEPS.length - 1 && <span className="text-gray-300">›</span>}
            </React.Fragment>
          );
        })}
      </nav>

      {/* Step content */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6 min-h-[420px]">
        {currentStep === "setup" && (
          <ProductInputStep
            kocs={kocs}
            value={form}
            onChange={patchForm}
            productImageFile={productImageFile}
            onImageFileChange={setProductImageFile}
          />
        )}

        {currentStep === "scenes" && (
          <ScenePlanStep
            scenePlan={scenePlan}
            isPlanning={planMut.isPending}
            planError={stepError}
            onPlanScenes={handlePlanScenes}
          />
        )}

        {currentStep === "assets" && (
          <AssetGenerationStep
            campaign={campaign as CampaignResponse | null}
            runningStage={runningStage}
            stageError={stepError}
            onGenerate={handleGenerateAsset}
          />
        )}

        {currentStep === "render" && (
          <FinalRenderStep
            campaign={campaign as CampaignResponse | null}
            isRendering={renderMut.isPending}
            renderError={stepError}
            onRender={handleRender}
          />
        )}

        {/* Global error (Step 1) */}
        {currentStep === "setup" && stepError && (
          <div className="mt-4 rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">
            {stepError}
          </div>
        )}

        {isPolling && campaignId && (
          <p className="mt-3 text-xs text-gray-400 text-right">
            Status: {(campaign as CampaignResponse | undefined)?.status ?? "loading…"}
          </p>
        )}
      </div>

      {/* Navigation footer */}
      <div className="flex justify-between mt-4">
        <button
          type="button"
          onClick={goBack}
          disabled={currentStep === "setup"}
          className="px-4 py-2 text-sm font-medium text-gray-600 hover:text-gray-800 disabled:opacity-30 disabled:cursor-default"
        >
          ← Back
        </button>

        {currentStep === "setup" ? (
          <button
            type="button"
            onClick={handleSetupNext}
            disabled={isWorking}
            className="px-5 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isWorking ? "Creating…" : "Create Campaign →"}
          </button>
        ) : null}
        {currentStep === "scenes" || currentStep === "assets" ? (
          <button
            type="button"
            onClick={goNext}
            disabled={!canAdvance() || isWorking}
            className="px-5 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Next →
          </button>
        ) : null}
      </div>
    </div>
  );
}

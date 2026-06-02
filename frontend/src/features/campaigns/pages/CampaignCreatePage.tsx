import { useKOCList } from "../../koc_studio/hooks/useKOCProfile";
import { CampaignWizard } from "../components/CampaignWizard";
import type { KOCProfileResponse } from "../../../types/koc";

export default function CampaignCreatePage() {
  const { data: kocs, isLoading, isError } = useKOCList({ limit: 200 });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-gray-400 text-sm">
        Loading KOC list…
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-red-500 text-sm">
        Failed to load KOC list. Please refresh.
      </div>
    );
  }

  const kocList: readonly KOCProfileResponse[] = (kocs ?? []) as KOCProfileResponse[];

  return (
    <div className="px-4 py-8 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">New Affiliate Campaign</h1>
      <p className="text-sm text-gray-500 mb-8">
        Create a full AI-generated affiliate video campaign for your KOC.
      </p>
      <CampaignWizard kocs={kocList} />
    </div>
  );
}

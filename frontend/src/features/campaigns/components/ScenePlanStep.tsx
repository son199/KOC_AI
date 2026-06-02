import type { CampaignScenePlan, CampaignScene } from "../../../types/koc";

interface ScenePlanStepProps {
  readonly scenePlan: CampaignScenePlan | null;
  readonly isPlanning: boolean;
  readonly planError: string | null;
  readonly onPlanScenes: () => void;
}

const ROLE_COLOUR: Record<string, string> = {
  hook: "bg-red-100 text-red-700",
  pain: "bg-orange-100 text-orange-700",
  product: "bg-blue-100 text-blue-700",
  demo: "bg-purple-100 text-purple-700",
  trust: "bg-green-100 text-green-700",
  objection: "bg-yellow-100 text-yellow-700",
  cta: "bg-indigo-100 text-indigo-700",
};

function SceneCard({ scene }: { readonly scene: CampaignScene }) {
  const colourClass = ROLE_COLOUR[scene.role] ?? "bg-gray-100 text-gray-700";
  return (
    <div className="border border-gray-200 rounded-lg p-4 space-y-2">
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold text-gray-500">#{scene.index}</span>
        <span className={`px-2 py-0.5 rounded-full text-xs font-medium uppercase ${colourClass}`}>
          {scene.role}
        </span>
        <span className="ml-auto text-xs text-gray-400">{scene.duration_seconds}s</span>
      </div>
      <p className="text-sm text-gray-800">{scene.voice_text}</p>
      <p className="text-xs text-gray-500 italic">{scene.visual_description}</p>
      {scene.risk_notes.length > 0 && (
        <ul className="mt-1 space-y-0.5">
          {scene.risk_notes.map((note, i) => (
            <li key={`risk-${scene.index}-${i}`} className="text-xs text-amber-600">
              ⚠ {note}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ScenePlanStep({
  scenePlan,
  isPlanning,
  planError,
  onPlanScenes,
}: ScenePlanStepProps) {
  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-gray-800">AI Scene Plan</h3>
          {scenePlan && (
            <p className="text-xs text-gray-500 mt-0.5">
              {scenePlan.scenes.length} scenes · {scenePlan.total_duration_seconds}s total
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={onPlanScenes}
          disabled={isPlanning}
          className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isPlanning ? "Planning…" : scenePlan ? "Re-generate Plan" : "AI lập scene plan"}
        </button>
      </div>

      {planError && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {planError}
        </div>
      )}

      {scenePlan && (
        <>
          {/* CTA summary */}
          <div className="rounded-lg bg-indigo-50 border border-indigo-200 p-3">
            <p className="text-xs text-indigo-500 font-medium uppercase mb-1">CTA</p>
            <p className="text-sm font-semibold text-indigo-800">{scenePlan.cta_text}</p>
          </div>

          {/* Compliance notes */}
          {scenePlan.compliance_notes.length > 0 && (
            <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 space-y-1">
              <p className="text-xs text-amber-600 font-medium uppercase">Compliance notes</p>
              {scenePlan.compliance_notes.map((note, i) => (
                <p key={`cn-${i}`} className="text-xs text-amber-700">
                  {note}
                </p>
              ))}
            </div>
          )}

          {/* Scene list */}
          <div className="space-y-3">
            {scenePlan.scenes.map((scene) => (
              <SceneCard key={`scene-${scene.index}`} scene={scene} />
            ))}
          </div>

          {/* Voiceover script preview */}
          <details className="group">
            <summary className="cursor-pointer text-sm font-medium text-gray-600 hover:text-gray-800">
              Full voiceover script ▾
            </summary>
            <pre className="mt-2 p-3 bg-gray-50 rounded-lg text-xs text-gray-700 whitespace-pre-wrap leading-relaxed">
              {scenePlan.full_voiceover_script}
            </pre>
          </details>
        </>
      )}

      {!scenePlan && !isPlanning && (
        <p className="text-sm text-gray-400 text-center py-8">
          Click "AI lập scene plan" to generate a scene-by-scene plan.
        </p>
      )}
    </div>
  );
}

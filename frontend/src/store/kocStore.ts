import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";
import { KOCProfileCreate } from "../types/koc";

interface KOCDraftState {
  draft: Partial<KOCProfileCreate>;
  currentStep: number; // 0-based step representing Phase sequences
  isSubmitting: boolean;
  
  // Actions
  setDraftField: <K extends keyof KOCProfileCreate>(key: K, value: KOCProfileCreate[K]) => void;
  setDraft: (data: Partial<KOCProfileCreate>) => void;
  resetDraft: () => void;
  setStep: (step: number) => void;
  nextStep: () => void;
  prevStep: () => void;
  setSubmitting: (val: boolean) => void;
}

export const useKOCStore = create<KOCDraftState>()(
  devtools(
    persist(
      (set) => ({
        draft: {},
        currentStep: 0,
        isSubmitting: false,

        setDraftField: (key, value) => 
          set((state) => ({
            draft: { ...state.draft, [key]: value }
          }), false, "setDraftField"),

        setDraft: (data) => 
          set((state) => ({
            draft: { ...state.draft, ...data }
          }), false, "setDraft"),

        resetDraft: () => 
          set({ draft: {}, currentStep: 0, isSubmitting: false }, false, "resetDraft"),

        setStep: (step) => 
          set({ currentStep: step }, false, "setStep"),

        nextStep: () => 
          set((state) => ({ currentStep: Math.min(state.currentStep + 1, 7) }), false, "nextStep"),

        prevStep: () => 
          set((state) => ({ currentStep: Math.max(state.currentStep - 1, 0) }), false, "prevStep"),

        setSubmitting: (val) => 
          set({ isSubmitting: val }, false, "setSubmitting")
      }),
      {
        name: "koc-studio-draft"
      }
    ),
    { name: "KOCDraftStore" }
  )
);
export default useKOCStore;

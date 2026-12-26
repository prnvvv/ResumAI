import type { FieldErrors, ResumeDraftState } from "@/lib/builder/types"

export type UpdateDraft = (
  updater: (draft: ResumeDraftState) => ResumeDraftState,
  options?: { immediate?: boolean },
) => void

export type StepProps = {
  draft: ResumeDraftState
  errors: FieldErrors
  update: UpdateDraft
  token: string | null
  disabled?: boolean
}

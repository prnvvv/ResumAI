import { useEffect, useState } from "react"
import {
  BuilderApiError,
  getConflictDetails,
  updateResume,
  type ConflictDetails,
} from "./api"
import { toDraftState, toUpdatePayload } from "./draft"
import type {
  FieldErrors,
  ResumeDataResponse,
  ResumeDraftState,
} from "./types"
import { validateDraft } from "./validation"

export type AutosaveStatus = "saved" | "dirty" | "saving" | "invalid" | "error" | "conflict"

export type AutosaveState = {
  status: AutosaveStatus
  errors: FieldErrors
  message: string | null
  conflict: ConflictDetails | null
  lastSavedAt: number | null
  hasLocalDraft: boolean
  restoredLocalDraft: boolean
  pendingVersion: boolean
  revisionNumber: number
}

export type StorageLike = Pick<Storage, "getItem" | "setItem" | "removeItem">

export type StoredDraft<T> = {
  version: 1
  resumeId: string
  userId: string
  baseRevision: number
  savedAt: string
  draft: T
}

export function draftStorageKey(resumeId: string, userId: string): string {
  return `resumai:builder:draft:v1:${encodeURIComponent(userId)}:${encodeURIComponent(resumeId)}`
}

export function getBrowserStorage(): StorageLike | null {
  try {
    if (typeof window !== "undefined" && window.localStorage) return window.localStorage
  } catch {
    // Storage can be blocked by privacy settings; the editor still works in memory.
  }
  return null
}

export function loadStoredDraft<T>(
  storage: StorageLike | null | undefined,
  resumeId: string,
  userId: string,
): StoredDraft<T> | null {
  if (!storage) return null
  try {
    const raw = storage.getItem(draftStorageKey(resumeId, userId))
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<StoredDraft<T>> | null
    if (
      !parsed ||
      parsed.version !== 1 ||
      parsed.resumeId !== resumeId ||
      parsed.userId !== userId ||
      typeof parsed.baseRevision !== "number" ||
      typeof parsed.savedAt !== "string" ||
      parsed.draft === undefined ||
      parsed.draft === null
    ) {
      return null
    }
    return parsed as StoredDraft<T>
  } catch {
    return null
  }
}

export function saveStoredDraft<T>(
  storage: StorageLike | null | undefined,
  entry: StoredDraft<T>,
): boolean {
  if (!storage) return false
  try {
    storage.setItem(draftStorageKey(entry.resumeId, entry.userId), JSON.stringify(entry))
    return true
  } catch {
    return false
  }
}

export function clearStoredDraft(
  storage: StorageLike | null | undefined,
  resumeId: string,
  userId: string,
): void {
  if (!storage) return
  try {
    storage.removeItem(draftStorageKey(resumeId, userId))
  } catch {
    // Ignore storage removal failures.
  }
}

export type SaveMeta = {
  expectedRevision: number
  createVersion: boolean
  changeSummary?: string
}

export type SaveResult<T, R = unknown> = {
  data: T
  revisionNumber: number
  response: R
}

export type ChangeOptions = { immediate?: boolean }

export type AutosaveManagerOptions<T, R = unknown> = {
  identity: { resumeId: string; userId: string }
  initialRevision: number
  initialDraft: T
  debounceMs?: number
  validate: (draft: T) => FieldErrors
  save: (draft: T, meta: SaveMeta) => Promise<SaveResult<T, R>>
  onStateChange?: (state: AutosaveState) => void
  onSaved?: (result: SaveResult<T, R>) => void
  onReloadRequested?: () => void
  storage?: StorageLike | null
  now?: () => number
  schedule?: (callback: () => void, delay: number) => number
  cancel?: (handle: number) => void
}

/**
 * Debounced autosave state machine with optimistic revision tracking, local
 * draft persistence and explicit conflict resolution.
 */
export class AutosaveManager<T, R = unknown> {
  private readonly options: AutosaveManagerOptions<T, R>
  private readonly storage: StorageLike | null
  private readonly debounceMs: number
  private readonly now: () => number
  private readonly scheduleFn: (callback: () => void, delay: number) => number
  private readonly cancelFn: (handle: number) => void

  private currentRevision: number
  private latestDraft: T
  private lastSavedDraft: T
  private state: AutosaveState
  private timer: number | null = null
  private inFlight = false
  private queuedImmediate = false
  private versionRequest: { changeSummary?: string } | null = null
  private generation = 0
  private locallyRestored = false
  private lastSavedAt: number | null = null

  constructor(options: AutosaveManagerOptions<T, R>) {
    this.options = options
    this.storage = options.storage ?? null
    this.debounceMs = options.debounceMs ?? 900
    this.now = options.now ?? (() => Date.now())
    this.scheduleFn =
      options.schedule ??
      ((callback, delay) => globalThis.setTimeout(callback, delay) as unknown as number)
    this.cancelFn =
      options.cancel ??
      ((handle) => {
        globalThis.clearTimeout(handle)
      })
    this.currentRevision = options.initialRevision
    this.latestDraft = options.initialDraft
    this.lastSavedDraft = options.initialDraft
    this.state = {
      status: "saved",
      errors: {},
      message: null,
      conflict: null,
      lastSavedAt: null,
      hasLocalDraft: false,
      restoredLocalDraft: false,
      pendingVersion: false,
      revisionNumber: options.initialRevision,
    }

    const stored = loadStoredDraft<T>(
      this.storage,
      options.identity.resumeId,
      options.identity.userId,
    )
    if (stored) {
      this.latestDraft = stored.draft
      this.locallyRestored = true
      const conflict =
        stored.baseRevision === options.initialRevision
          ? null
          : { expectedRevision: stored.baseRevision, currentRevision: options.initialRevision }
      this.state = {
        ...this.state,
        status: conflict ? "conflict" : "dirty",
        conflict,
        hasLocalDraft: true,
        restoredLocalDraft: true,
      }
    }
  }

  getState(): AutosaveState {
    return this.state
  }

  getDraft(): T {
    return this.latestDraft
  }

  getRevisionNumber(): number {
    return this.currentRevision
  }

  private emit(): void {
    this.options.onStateChange?.(this.state)
  }

  private updateState(patch: Partial<AutosaveState>): void {
    this.state = { ...this.state, ...patch }
    this.emit()
  }

  private cancelTimer(): void {
    if (this.timer !== null) {
      this.cancelFn(this.timer)
      this.timer = null
    }
  }

  private scheduleTimer(delay: number): void {
    this.cancelTimer()
    this.timer = this.scheduleFn(() => {
      this.timer = null
      void this.flush()
    }, delay)
  }

  private persistLocalDraft(draft: T, baseRevision: number): boolean {
    if (!this.storage) return false
    return saveStoredDraft<T>(this.storage, {
      version: 1,
      resumeId: this.options.identity.resumeId,
      userId: this.options.identity.userId,
      baseRevision,
      savedAt: new Date(this.now()).toISOString(),
      draft,
    })
  }

  private clearLocalDraft(): void {
    clearStoredDraft(this.storage, this.options.identity.resumeId, this.options.identity.userId)
  }

  /** Called after mount to restore and immediately retry a recovered local draft. */
  resumeLocalDraft(): void {
    if (!this.locallyRestored) {
      this.emit()
      return
    }
    if (this.state.status === "conflict") {
      this.emit()
      return
    }
    if (this.inFlight) return
    const errors = this.options.validate(this.latestDraft)
    if (Object.keys(errors).length > 0) {
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving.",
      })
      return
    }
    this.updateState({ status: "dirty", errors: {}, message: null })
    void this.flush()
  }

  dispose(): void {
    this.cancelTimer()
  }

  change(draft: T, options: ChangeOptions = {}): void {
    this.latestDraft = draft
    if (this.state.status === "conflict") {
      const baseRevision = this.state.conflict?.expectedRevision ?? this.currentRevision
      const persisted = this.persistLocalDraft(draft, baseRevision)
      const errors = this.options.validate(draft)
      this.updateState({
        status: "conflict",
        errors,
        hasLocalDraft: this.storage !== null ? persisted || this.state.hasLocalDraft : false,
      })
      return
    }

    const persisted = this.persistLocalDraft(draft, this.currentRevision)
    const signature = JSON.stringify(draft)
    if (signature === JSON.stringify(this.lastSavedDraft) && !this.versionRequest) {
      this.cancelTimer()
      this.clearLocalDraft()
      this.locallyRestored = false
      this.updateState({
        status: "saved",
        errors: {},
        message: null,
        conflict: null,
        hasLocalDraft: false,
        restoredLocalDraft: false,
        pendingVersion: false,
      })
      return
    }

    const errors = this.options.validate(draft)
    if (Object.keys(errors).length > 0) {
      this.cancelTimer()
      this.versionRequest = null
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving.",
        conflict: null,
        hasLocalDraft: this.storage !== null ? persisted : false,
        pendingVersion: false,
      })
      return
    }

    this.updateState({
      status: "dirty",
      errors: {},
      message: null,
      conflict: null,
      hasLocalDraft: this.storage !== null ? persisted : false,
      pendingVersion: this.versionRequest !== null,
    })
    if (options.immediate) {
      void this.flush()
    } else {
      this.scheduleTimer(this.debounceMs)
    }
  }

  retry(): void {
    if (this.state.status === "conflict" || this.inFlight) return
    const errors = this.options.validate(this.latestDraft)
    if (Object.keys(errors).length > 0) {
      this.versionRequest = null
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving.",
        pendingVersion: false,
      })
      return
    }
    this.updateState({ status: "dirty", errors: {}, message: null })
    void this.flush()
  }

  requestVersion(changeSummary?: string): void {
    if (this.state.status === "conflict" || this.inFlight) {
      if (this.state.status === "conflict") return
    }
    const summary = changeSummary?.trim()
    this.versionRequest = { changeSummary: summary ? summary : undefined }
    const errors = this.options.validate(this.latestDraft)
    if (Object.keys(errors).length > 0) {
      this.versionRequest = null
      this.cancelTimer()
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving a version.",
        pendingVersion: false,
        conflict: null,
      })
      return
    }
    this.updateState({ status: "dirty", errors: {}, pendingVersion: true })
    void this.flush()
  }

  resolveConflictKeepLocal(): void {
    const conflict = this.state.conflict
    if (!conflict || this.inFlight) return
    this.currentRevision = conflict.currentRevision
    const errors = this.options.validate(this.latestDraft)
    const persisted = this.persistLocalDraft(this.latestDraft, this.currentRevision)
    if (Object.keys(errors).length > 0) {
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving.",
        conflict: null,
        hasLocalDraft: this.storage !== null ? persisted : false,
      })
      return
    }
    this.updateState({
      status: "dirty",
      errors: {},
      message: null,
      conflict: null,
      hasLocalDraft: this.storage !== null ? persisted : false,
    })
    void this.flush()
  }

  resolveConflictLoadLatest(): void {
    if (!this.state.conflict) return
    this.resetToSavedAndReload()
  }

  discardLocalDraft(): void {
    this.resetToSavedAndReload()
  }

  private resetToSavedAndReload(): void {
    this.cancelTimer()
    this.generation += 1
    this.inFlight = false
    this.versionRequest = null
    this.queuedImmediate = false
    this.locallyRestored = false
    this.latestDraft = this.lastSavedDraft
    this.clearLocalDraft()
    this.updateState({
      status: "saved",
      errors: {},
      message: null,
      conflict: null,
      hasLocalDraft: false,
      restoredLocalDraft: false,
      pendingVersion: false,
      revisionNumber: this.currentRevision,
    })
    this.options.onReloadRequested?.()
  }

  /** Replaces the editor with server-side content, e.g. after restoring a version. */
  resetToServer(draft: T, revisionNumber: number): void {
    this.cancelTimer()
    this.generation += 1
    this.inFlight = false
    this.queuedImmediate = false
    this.versionRequest = null
    this.locallyRestored = false
    this.currentRevision = revisionNumber
    this.latestDraft = draft
    this.lastSavedDraft = draft
    this.lastSavedAt = this.now()
    this.clearLocalDraft()
    this.updateState({
      status: "saved",
      errors: {},
      message: null,
      conflict: null,
      lastSavedAt: this.lastSavedAt,
      hasLocalDraft: false,
      restoredLocalDraft: false,
      pendingVersion: false,
      revisionNumber,
    })
  }

  private async flush(): Promise<void> {
    this.cancelTimer()
    if (this.inFlight) {
      this.queuedImmediate = true
      return
    }
    if (this.state.status === "conflict") return

    const signature = JSON.stringify(this.latestDraft)
    const hasChanges = signature !== JSON.stringify(this.lastSavedDraft)
    if (!hasChanges && !this.versionRequest) {
      this.clearLocalDraft()
      this.locallyRestored = false
      this.updateState({
        status: "saved",
        errors: {},
        message: null,
        conflict: null,
        hasLocalDraft: false,
        restoredLocalDraft: false,
        pendingVersion: false,
      })
      return
    }

    const errors = this.options.validate(this.latestDraft)
    if (Object.keys(errors).length > 0) {
      this.versionRequest = null
      this.updateState({
        status: "invalid",
        errors,
        message: "Some fields need attention before saving.",
        pendingVersion: false,
      })
      return
    }

    const sentVersionRequest = this.versionRequest
    const createVersion = sentVersionRequest !== null
    const changeSummary = sentVersionRequest?.changeSummary
    const draftToSave = this.latestDraft
    const generation = this.generation
    this.inFlight = true
    this.queuedImmediate = false
    this.updateState({
      status: "saving",
      errors: {},
      message: null,
      conflict: null,
      pendingVersion: createVersion,
    })

    try {
      const result = await this.options.save(draftToSave, {
        expectedRevision: this.currentRevision,
        createVersion,
        ...(changeSummary ? { changeSummary } : {}),
      })
      if (generation !== this.generation) return

      this.inFlight = false
      this.currentRevision = result.revisionNumber
      this.lastSavedDraft = draftToSave
      this.lastSavedAt = this.now()
      if (createVersion && this.versionRequest === sentVersionRequest) {
        this.versionRequest = null
      }
      this.options.onSaved?.(result)

      if (JSON.stringify(this.latestDraft) !== signature) {
        const persisted = this.persistLocalDraft(this.latestDraft, this.currentRevision)
        const errorsNow = this.options.validate(this.latestDraft)
        if (Object.keys(errorsNow).length > 0) {
          this.updateState({
            status: "invalid",
            errors: errorsNow,
            message: "Some fields need attention before saving.",
            hasLocalDraft: this.storage !== null ? persisted : false,
            pendingVersion: this.versionRequest !== null,
            lastSavedAt: this.lastSavedAt,
            revisionNumber: this.currentRevision,
          })
          return
        }
        const immediate = this.queuedImmediate || this.versionRequest !== null
        this.updateState({
          status: "dirty",
          errors: {},
          message: null,
          conflict: null,
          hasLocalDraft: this.storage !== null ? persisted : false,
          pendingVersion: this.versionRequest !== null,
          lastSavedAt: this.lastSavedAt,
          revisionNumber: this.currentRevision,
        })
        if (immediate) {
          void this.flush()
        } else {
          this.scheduleTimer(this.debounceMs)
        }
        return
      }

      this.clearLocalDraft()
      if (this.versionRequest) {
        this.locallyRestored = false
        this.updateState({
          status: "dirty",
          errors: {},
          message: null,
          conflict: null,
          hasLocalDraft: false,
          restoredLocalDraft: false,
          pendingVersion: true,
          lastSavedAt: this.lastSavedAt,
          revisionNumber: this.currentRevision,
        })
        void this.flush()
        return
      }

      this.locallyRestored = false
      this.updateState({
        status: "saved",
        errors: {},
        message: null,
        conflict: null,
        lastSavedAt: this.lastSavedAt,
        hasLocalDraft: false,
        restoredLocalDraft: false,
        pendingVersion: false,
        revisionNumber: this.currentRevision,
      })
    } catch (error) {
      if (generation !== this.generation) return
      this.inFlight = false
      const apiError = error instanceof BuilderApiError ? error : null
      if (apiError && apiError.code === "revision_conflict") {
        const details = getConflictDetails(apiError) ?? {
          expectedRevision: this.currentRevision,
          currentRevision: this.currentRevision + 1,
        }
        const persisted = this.persistLocalDraft(this.latestDraft, details.expectedRevision)
        this.updateState({
          status: "conflict",
          errors: {},
          message: apiError.message,
          conflict: details,
          hasLocalDraft: this.storage !== null ? persisted : false,
          pendingVersion: this.versionRequest !== null,
          revisionNumber: this.currentRevision,
        })
        return
      }
      if (apiError && apiError.code === "validation_error") {
        this.versionRequest = null
        const persisted = this.persistLocalDraft(this.latestDraft, this.currentRevision)
        this.updateState({
          status: "invalid",
          errors: apiError.fields,
          message: apiError.message,
          conflict: null,
          hasLocalDraft: this.storage !== null ? persisted : false,
          pendingVersion: false,
        })
        return
      }
      const persisted = this.persistLocalDraft(this.latestDraft, this.currentRevision)
      this.updateState({
        status: "error",
        errors: {},
        message:
          apiError?.message ??
          "Could not save your changes. Check your connection and try again.",
        conflict: null,
        hasLocalDraft: this.storage !== null ? persisted : false,
        pendingVersion: this.versionRequest !== null,
      })
    }
  }
}

export type UseBuilderAutosaveOptions = {
  initialData: ResumeDataResponse
  userId: string
  getAccessToken: () => string | null
  onSaved?: (response: ResumeDataResponse) => void
  onReloadRequested: () => void
  storage?: StorageLike | null
  debounceMs?: number
}

function createAutosaveManager(
  options: UseBuilderAutosaveOptions,
  getOptions: () => UseBuilderAutosaveOptions,
  setState: (state: AutosaveState) => void,
) {
  const storage = options.storage === undefined ? getBrowserStorage() : options.storage
  return new AutosaveManager<ResumeDraftState, ResumeDataResponse>({
    identity: { resumeId: options.initialData.resume_id, userId: options.userId },
    initialRevision: options.initialData.revision_number,
    initialDraft: toDraftState(options.initialData),
    debounceMs: options.debounceMs ?? 900,
    storage,
    validate: validateDraft,
    save: async (draft, meta) => {
      const latest = getOptions()
      const token = latest.getAccessToken()
      if (!token) {
        throw new BuilderApiError(401, "unauthorized", "Sign in to continue.")
      }
      const response = await updateResume(
        token,
        latest.initialData.resume_id,
        toUpdatePayload(draft, meta),
      )
      return {
        data: toDraftState(response),
        revisionNumber: response.revision_number,
        response,
      }
    },
    onSaved: (result) => getOptions().onSaved?.(result.response),
    onReloadRequested: () => getOptions().onReloadRequested(),
    onStateChange: (next) => setState(next),
  })
}

export function useBuilderAutosave(options: UseBuilderAutosaveOptions) {
  const [state, setState] = useState<AutosaveState | null>(null)
  const [callbacks] = useState(() => {
    let current = options
    return {
      get: () => current,
      set: (next: UseBuilderAutosaveOptions) => {
        current = next
      },
    }
  })
  useEffect(() => {
    callbacks.set(options)
  }, [callbacks, options])
  const [manager] = useState(() => createAutosaveManager(options, callbacks.get, setState))

  useEffect(() => {
    manager.resumeLocalDraft()
    return () => manager.dispose()
  }, [manager])

  return { manager, state: state ?? manager.getState() }
}

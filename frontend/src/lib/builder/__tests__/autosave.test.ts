import { describe, expect, it, vi } from "vitest"
import { BuilderApiError } from "@/lib/builder/api"
import {
  AutosaveManager,
  clearStoredDraft,
  draftStorageKey,
  loadStoredDraft,
  saveStoredDraft,
  type AutosaveManagerOptions,
  type AutosaveState,
  type SaveMeta,
  type SaveResult,
  type StorageLike,
  type StoredDraft,
} from "@/lib/builder/autosave"
import type { FieldErrors } from "@/lib/builder/types"

type Draft = { value: string }
type SaveFn = (draft: Draft, meta: SaveMeta) => Promise<SaveResult<Draft, string>>

const baseDraft: Draft = { value: "base" }
const draftOne: Draft = { value: "one" }
const draftTwo: Draft = { value: "two" }

class FakeStorage implements StorageLike {
  readonly data = new Map<string, string>()
  getItem(key: string): string | null {
    return this.data.has(key) ? (this.data.get(key) ?? null) : null
  }
  setItem(key: string, value: string): void {
    this.data.set(key, value)
  }
  removeItem(key: string): void {
    this.data.delete(key)
  }
}

class FakeScheduler {
  nextHandle = 1
  readonly pending = new Map<number, { callback: () => void; delay: number }>()
  readonly schedule = vi.fn((callback: () => void, delay: number) => {
    const handle = this.nextHandle++
    this.pending.set(handle, { callback, delay })
    return handle
  })
  readonly cancel = vi.fn((handle: number) => {
    this.pending.delete(handle)
  })
  runNext(): void {
    const first = this.pending.entries().next()
    if (first.done) throw new Error("No scheduled callback")
    const [handle, entry] = first.value
    this.pending.delete(handle)
    entry.callback()
  }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0))

function setup(
  overrides: {
    storage?: FakeStorage
    initialRevision?: number
    initialDraft?: Draft
    validate?: (draft: Draft) => FieldErrors
    save?: SaveFn
  } = {},
) {
  const storage = overrides.storage ?? new FakeStorage()
  const scheduler = new FakeScheduler()
  const validate = vi.fn(overrides.validate ?? (() => ({})))
  const defaultSave: SaveFn = vi.fn(async (draft, meta) => ({
    data: draft,
    revisionNumber: meta.expectedRevision + 1,
    response: draft.value,
  }))
  const save = vi.fn(overrides.save ?? defaultSave)
  const states: AutosaveState[] = []
  const onSaved = vi.fn()
  const onReloadRequested = vi.fn()
  const options: AutosaveManagerOptions<Draft, string> = {
    identity: { resumeId: "res-1", userId: "user-1" },
    initialRevision: overrides.initialRevision ?? 3,
    initialDraft: overrides.initialDraft ?? baseDraft,
    validate,
    save,
    onSaved,
    onReloadRequested,
    onStateChange: (state) => states.push(state),
    storage,
    now: () => 1_700_000_000_000,
    schedule: scheduler.schedule,
    cancel: scheduler.cancel,
  }
  const manager = new AutosaveManager<Draft, string>(options)
  return { manager, storage, scheduler, validate, save, states, onSaved, onReloadRequested }
}

function storedEntry(
  draft: Draft,
  baseRevision = 3,
): StoredDraft<Draft> {
  return {
    version: 1,
    resumeId: "res-1",
    userId: "user-1",
    baseRevision,
    savedAt: "2026-01-01T00:00:00.000Z",
    draft,
  }
}

describe("local draft storage helpers", () => {
  it("round-trips, rejects mismatched identities and clears safely", () => {
    const storage = new FakeStorage()
    expect(saveStoredDraft(storage, storedEntry(draftOne))).toBe(true)
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")?.draft).toEqual(draftOne)
    expect(loadStoredDraft<Draft>(storage, "res-2", "user-1")).toBeNull()
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-2")).toBeNull()
    storage.setItem(draftStorageKey("res-1", "user-1"), "{not json")
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")).toBeNull()
    storage.setItem(
      draftStorageKey("res-1", "user-1"),
      JSON.stringify({ ...storedEntry(draftOne), version: 2 }),
    )
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")).toBeNull()
    clearStoredDraft(storage, "res-1", "user-1")
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")).toBeNull()
    expect(loadStoredDraft<Draft>(null, "res-1", "user-1")).toBeNull()
    expect(saveStoredDraft(null, storedEntry(draftOne))).toBe(false)
    clearStoredDraft(null, "res-1", "user-1")
  })

  it("survives storage exceptions", () => {
    const broken: StorageLike = {
      getItem: () => {
        throw new Error("blocked")
      },
      setItem: () => {
        throw new Error("quota")
      },
      removeItem: () => {
        throw new Error("blocked")
      },
    }
    expect(loadStoredDraft<Draft>(broken, "res-1", "user-1")).toBeNull()
    expect(saveStoredDraft(broken, storedEntry(draftOne))).toBe(false)
    expect(() => clearStoredDraft(broken, "res-1", "user-1")).not.toThrow()
  })
})

describe("AutosaveManager debounce and validation", () => {
  it("starts saved with the initial revision", () => {
    const { manager } = setup()
    expect(manager.getState()).toMatchObject({
      status: "saved",
      errors: {},
      conflict: null,
      hasLocalDraft: false,
      restoredLocalDraft: false,
      pendingVersion: false,
      revisionNumber: 3,
    })
    expect(manager.getRevisionNumber()).toBe(3)
    expect(manager.getDraft()).toEqual(baseDraft)
  })

  it("debounces text changes, persists a local draft and saves once", async () => {
    const { manager, storage, scheduler, save, onSaved } = setup()
    manager.change(draftOne)
    expect(manager.getState().status).toBe("dirty")
    expect(scheduler.schedule).toHaveBeenCalledTimes(1)
    expect(scheduler.schedule.mock.calls[0]?.[1]).toBe(900)
    expect(save).not.toHaveBeenCalled()
    const key = draftStorageKey("res-1", "user-1")
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")?.draft).toEqual(draftOne)

    manager.change(draftTwo)
    expect(scheduler.cancel).toHaveBeenCalled()
    expect(scheduler.pending.size).toBe(1)
    expect(save).not.toHaveBeenCalled()

    scheduler.runNext()
    await tick()
    expect(save).toHaveBeenCalledTimes(1)
    expect(save).toHaveBeenCalledWith(draftTwo, { expectedRevision: 3, createVersion: false })
    expect(manager.getState()).toMatchObject({
      status: "saved",
      revisionNumber: 4,
      hasLocalDraft: false,
      pendingVersion: false,
    })
    expect(manager.getState().lastSavedAt).toBe(1_700_000_000_000)
    expect(storage.getItem(key)).toBeNull()
    expect(onSaved).toHaveBeenCalledTimes(1)
    expect(onSaved.mock.calls[0]?.[0]).toMatchObject({
      revisionNumber: 4,
      response: "two",
    })
    expect(manager.getRevisionNumber()).toBe(4)
  })

  it("saves immediately for structural changes and exposes the saving state", async () => {
    const pending = deferred<SaveResult<Draft, string>>()
    const save: SaveFn = vi.fn(() => pending.promise)
    const { manager, scheduler } = setup({ save })
    manager.change(draftOne, { immediate: true })
    expect(scheduler.schedule).not.toHaveBeenCalled()
    expect(manager.getState().status).toBe("saving")
    expect(save).toHaveBeenCalledWith(draftOne, { expectedRevision: 3, createVersion: false })
    pending.resolve({ data: draftOne, revisionNumber: 4, response: "one" })
    await tick()
    expect(manager.getState().status).toBe("saved")
  })

  it("clears local storage and returns to saved when edits revert to the saved draft", () => {
    const { manager, storage, scheduler, save } = setup()
    manager.change(draftOne)
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).not.toBeNull()
    manager.change(baseDraft)
    expect(manager.getState().status).toBe("saved")
    expect(manager.getState().hasLocalDraft).toBe(false)
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
    expect(scheduler.pending.size).toBe(0)
    expect(save).not.toHaveBeenCalled()
  })

  it("stops on validation errors without calling save and keeps the local draft", () => {
    const validate = (draft: Draft): FieldErrors =>
      draft.value.trim() ? {} : { value: "Value is required." }
    const { manager, storage, scheduler, save } = setup({ validate })
    manager.change({ value: "   " })
    expect(manager.getState()).toMatchObject({
      status: "invalid",
      errors: { value: "Value is required." },
      hasLocalDraft: true,
    })
    expect(save).not.toHaveBeenCalled()
    expect(scheduler.pending.size).toBe(0)
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")?.draft).toEqual({ value: "   " })

    manager.change(draftOne)
    expect(manager.getState()).toMatchObject({
      status: "dirty",
      errors: {},
      hasLocalDraft: true,
    })
    expect(scheduler.pending.size).toBe(1)
  })
})

describe("AutosaveManager failures and retries", () => {
  it("keeps the local draft on network errors and retries explicitly", async () => {
    const error = new BuilderApiError(0, "network_error", "Could not reach the ResumAI API.")
    let attempt = 0
    const save: SaveFn = vi.fn(async (draft, meta) => {
      attempt += 1
      if (attempt === 1) throw error
      return { data: draft, revisionNumber: meta.expectedRevision + 1, response: draft.value }
    })
    const { manager, storage, onSaved } = setup({ save })
    manager.change(draftOne, { immediate: true })
    await tick()
    expect(manager.getState()).toMatchObject({
      status: "error",
      message: error.message,
      hasLocalDraft: true,
    })
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")?.draft).toEqual(draftOne)
    expect(onSaved).not.toHaveBeenCalled()

    manager.retry()
    await tick()
    expect(save).toHaveBeenCalledTimes(2)
    expect(manager.getState().status).toBe("saved")
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
    expect(onSaved).toHaveBeenCalledTimes(1)
  })

  it("retry validates before saving and turns into invalid", () => {
    const validate = (draft: Draft): FieldErrors =>
      draft.value.trim() ? {} : { value: "Value is required." }
    const { manager, scheduler, save } = setup({ validate })
    manager.change({ value: "" })
    expect(manager.getState().status).toBe("invalid")
    manager.retry()
    expect(manager.getState()).toMatchObject({
      status: "invalid",
      errors: { value: "Value is required." },
      pendingVersion: false,
    })
    expect(scheduler.pending.size).toBe(0)
    expect(save).not.toHaveBeenCalled()
  })

  it("surfaces server validation errors with field messages", async () => {
    const error = new BuilderApiError(422, "validation_error", "Fix the highlighted fields.", {
      fields: { resume_name: "Resume name is required." },
    })
    const { manager, storage } = setup({
      save: vi.fn(async () => {
        throw error
      }),
    })
    manager.change(draftOne, { immediate: true })
    await tick()
    expect(manager.getState()).toMatchObject({
      status: "invalid",
      errors: { resume_name: "Resume name is required." },
      message: "Fix the highlighted fields.",
      pendingVersion: false,
      hasLocalDraft: true,
    })
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")?.draft).toEqual(draftOne)
  })

  it("falls back to a generic error when the thrown value is not an API error", async () => {
    const { manager } = setup({
      save: vi.fn(async () => {
        throw new Error("boom")
      }),
    })
    manager.change(draftOne, { immediate: true })
    await tick()
    expect(manager.getState()).toMatchObject({
      status: "error",
      message: "Could not save your changes. Check your connection and try again.",
    })
  })
})

describe("AutosaveManager local recovery", () => {
  it("restores a matching local draft and saves it on resume", async () => {
    const storage = new FakeStorage()
    saveStoredDraft(storage, storedEntry(draftOne, 3))
    const { manager, scheduler, save } = setup({ storage })
    expect(manager.getDraft()).toEqual(draftOne)
    expect(manager.getState()).toMatchObject({
      status: "dirty",
      hasLocalDraft: true,
      restoredLocalDraft: true,
      conflict: null,
    })
    manager.resumeLocalDraft()
    expect(manager.getState().status).toBe("saving")
    expect(save).toHaveBeenCalledWith(draftOne, { expectedRevision: 3, createVersion: false })
    await tick()
    expect(manager.getState()).toMatchObject({
      status: "saved",
      restoredLocalDraft: false,
      hasLocalDraft: false,
    })
    expect(scheduler.pending.size).toBe(0)
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
  })

  it("restores invalid local drafts into the invalid state", () => {
    const storage = new FakeStorage()
    saveStoredDraft(storage, storedEntry({ value: "" }, 3))
    const validate = (draft: Draft): FieldErrors =>
      draft.value.trim() ? {} : { value: "Value is required." }
    const { manager, save } = setup({ storage, validate })
    expect(manager.getState().restoredLocalDraft).toBe(true)
    manager.resumeLocalDraft()
    expect(manager.getState()).toMatchObject({
      status: "invalid",
      errors: { value: "Value is required." },
      restoredLocalDraft: true,
    })
    expect(save).not.toHaveBeenCalled()
  })

  it("detects a local draft based on an older server revision as a conflict", () => {
    const storage = new FakeStorage()
    saveStoredDraft(storage, storedEntry(draftOne, 2))
    const { manager, save } = setup({ storage, initialRevision: 5 })
    expect(manager.getState()).toMatchObject({
      status: "conflict",
      conflict: { expectedRevision: 2, currentRevision: 5 },
      restoredLocalDraft: true,
      hasLocalDraft: true,
      revisionNumber: 5,
    })
    manager.resumeLocalDraft()
    expect(save).not.toHaveBeenCalled()
  })
})

describe("AutosaveManager conflict handling", () => {
  async function createConflict() {
    const conflictError = new BuilderApiError(409, "revision_conflict", "Revision is stale.", {
      details: { expected_revision_number: 2, current_revision_number: 5 },
    })
    const save: SaveFn = vi.fn(async () => {
      throw conflictError
    })
    const context = setup({ initialRevision: 2, save })
    context.manager.change(draftOne, { immediate: true })
    await tick()
    expect(context.manager.getState()).toMatchObject({
      status: "conflict",
      conflict: { expectedRevision: 2, currentRevision: 5 },
      message: "Revision is stale.",
      hasLocalDraft: true,
    })
    expect(loadStoredDraft<Draft>(context.storage, "res-1", "user-1")?.baseRevision).toBe(2)
    return context
  }

  it("keeps local edits while conflicted and persists them under the base revision", async () => {
    const { manager, storage, scheduler, save } = await createConflict()
    manager.change(draftTwo)
    expect(manager.getState()).toMatchObject({
      status: "conflict",
      conflict: { expectedRevision: 2, currentRevision: 5 },
    })
    expect(save).toHaveBeenCalledTimes(1)
    expect(scheduler.pending.size).toBe(0)
    expect(loadStoredDraft<Draft>(storage, "res-1", "user-1")).toMatchObject({
      baseRevision: 2,
      draft: draftTwo,
    })
  })

  it("resolves a conflict by keeping local changes against the latest revision", async () => {
    const { manager, storage, save } = await createConflict()
    manager.change(draftTwo)
    const success: SaveFn = vi.fn(async (draft, meta) => ({
      data: draft,
      revisionNumber: meta.expectedRevision + 1,
      response: draft.value,
    }))
    save.mockImplementation(success)
    manager.resolveConflictKeepLocal()
    expect(manager.getState()).toMatchObject({
      status: "saving",
      conflict: null,
    })
    await tick()
    expect(save).toHaveBeenLastCalledWith(draftTwo, { expectedRevision: 5, createVersion: false })
    expect(manager.getState()).toMatchObject({
      status: "saved",
      conflict: null,
      revisionNumber: 6,
      hasLocalDraft: false,
    })
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
  })

  it("resolves a conflict by loading the latest server content and clearing local storage", async () => {
    const { manager, storage, onReloadRequested } = await createConflict()
    manager.change(draftTwo)
    manager.resolveConflictLoadLatest()
    expect(onReloadRequested).toHaveBeenCalledTimes(1)
    expect(manager.getDraft()).toEqual(baseDraft)
    expect(manager.getState()).toMatchObject({
      status: "saved",
      conflict: null,
      hasLocalDraft: false,
      restoredLocalDraft: false,
      pendingVersion: false,
      revisionNumber: 2,
    })
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
  })

  it("discards a local draft and requests a reload", async () => {
    const { manager, storage, onReloadRequested } = await createConflict()
    manager.discardLocalDraft()
    expect(onReloadRequested).toHaveBeenCalledTimes(1)
    expect(manager.getState().status).toBe("saved")
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
  })

  it("falls back to a synthetic conflict when details are missing", async () => {
    const { manager } = setup({
      initialRevision: 4,
      save: vi.fn(async () => {
        throw new BuilderApiError(409, "revision_conflict", "Conflict")
      }),
    })
    manager.change(draftOne, { immediate: true })
    await tick()
    expect(manager.getState().conflict).toEqual({ expectedRevision: 4, currentRevision: 5 })
  })
})

describe("AutosaveManager explicit versions", () => {
  it("requests a version snapshot with an optional trimmed summary", async () => {
    const { manager, save, onSaved } = setup()
    manager.change(draftOne)
    manager.requestVersion("  Milestone one  ")
    expect(manager.getState()).toMatchObject({
      status: "saving",
      pendingVersion: true,
    })
    await tick()
    expect(save).toHaveBeenCalledWith(draftOne, {
      expectedRevision: 3,
      createVersion: true,
      changeSummary: "Milestone one",
    })
    expect(manager.getState()).toMatchObject({
      status: "saved",
      pendingVersion: false,
      revisionNumber: 4,
    })
    expect(onSaved).toHaveBeenCalledTimes(1)
  })

  it("omits blank summaries", async () => {
    const { manager, save } = setup()
    manager.requestVersion("   ")
    await tick()
    expect(save).toHaveBeenCalledWith(baseDraft, { expectedRevision: 3, createVersion: true })
  })

  it("rejects a version request when the draft is invalid", () => {
    const validate = (draft: Draft): FieldErrors =>
      draft.value.trim() ? {} : { value: "Value is required." }
    const { manager, save } = setup({ validate })
    manager.change({ value: "" })
    manager.requestVersion("Should not save")
    expect(manager.getState()).toMatchObject({
      status: "invalid",
      pendingVersion: false,
      errors: { value: "Value is required." },
    })
    expect(save).not.toHaveBeenCalled()
  })

  it("queues a version request behind an in-flight save", async () => {
    const first = deferred<SaveResult<Draft, string>>()
    const second = deferred<SaveResult<Draft, string>>()
    const save: SaveFn = vi
      .fn<SaveFn>()
      .mockImplementationOnce(() => first.promise)
      .mockImplementationOnce(() => second.promise)
    const { manager, scheduler } = setup({ save })
    manager.change(draftOne, { immediate: true })
    expect(manager.getState().status).toBe("saving")
    manager.requestVersion("After save")
    expect(manager.getState()).toMatchObject({ status: "dirty", pendingVersion: true })
    expect(save).toHaveBeenCalledTimes(1)

    first.resolve({ data: draftOne, revisionNumber: 4, response: "one" })
    await tick()
    expect(save).toHaveBeenCalledTimes(2)
    expect(save).toHaveBeenLastCalledWith(draftOne, {
      expectedRevision: 4,
      createVersion: true,
      changeSummary: "After save",
    })
    expect(manager.getState()).toMatchObject({ status: "saving", pendingVersion: true })

    second.resolve({ data: draftOne, revisionNumber: 5, response: "one" })
    await tick()
    expect(manager.getState()).toMatchObject({
      status: "saved",
      pendingVersion: false,
      revisionNumber: 5,
    })
    expect(scheduler.pending.size).toBe(0)
  })

  it("saves edits made during an in-flight save right after it completes", async () => {
    const first = deferred<SaveResult<Draft, string>>()
    const save: SaveFn = vi
      .fn<SaveFn>()
      .mockImplementationOnce(() => first.promise)
      .mockResolvedValueOnce({ data: draftTwo, revisionNumber: 5, response: "two" })
    const { manager, storage, scheduler } = setup({ save })
    manager.change(draftOne, { immediate: true })
    manager.change(draftTwo)
    first.resolve({ data: draftOne, revisionNumber: 4, response: "one" })
    await tick()
    expect(manager.getState()).toMatchObject({ status: "dirty", revisionNumber: 4 })
    expect(scheduler.pending.size).toBe(1)
    scheduler.runNext()
    await tick()
    expect(save).toHaveBeenCalledTimes(2)
    expect(save).toHaveBeenLastCalledWith(draftTwo, { expectedRevision: 4, createVersion: false })
    expect(manager.getState()).toMatchObject({
      status: "saved",
      revisionNumber: 5,
      hasLocalDraft: false,
    })
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
  })

  it("resets to server state and cancels pending timers", () => {
    const { manager, storage, scheduler, save } = setup()
    manager.change(draftOne)
    expect(scheduler.pending.size).toBe(1)
    manager.resetToServer({ value: "server" }, 9)
    expect(scheduler.pending.size).toBe(0)
    expect(manager.getDraft()).toEqual({ value: "server" })
    expect(manager.getRevisionNumber()).toBe(9)
    expect(manager.getState()).toMatchObject({
      status: "saved",
      revisionNumber: 9,
      lastSavedAt: 1_700_000_000_000,
      hasLocalDraft: false,
    })
    expect(storage.getItem(draftStorageKey("res-1", "user-1"))).toBeNull()
    expect(save).not.toHaveBeenCalled()
  })

  it("dispose cancels scheduled work and prevents stale saves from reviving timers", async () => {
    const pending = deferred<SaveResult<Draft, string>>()
    const save: SaveFn = vi.fn(() => pending.promise)
    const { manager, scheduler } = setup({ save })
    manager.change(draftOne)
    expect(scheduler.pending.size).toBe(1)
    manager.dispose()
    expect(scheduler.pending.size).toBe(0)

    manager.change(draftTwo, { immediate: true })
    manager.resetToServer(baseDraft, 4)
    pending.resolve({ data: draftTwo, revisionNumber: 5, response: "two" })
    await tick()
    expect(manager.getState()).toMatchObject({ status: "saved", revisionNumber: 4 })
    expect(scheduler.pending.size).toBe(0)
  })
})

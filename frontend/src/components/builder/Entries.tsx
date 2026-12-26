import { useId, useState, type ReactNode } from "react"
import clsx from "clsx"
import type { Bullet, FieldErrors, LinkItem } from "@/lib/builder/types"
import { createBullet, createLinkItem } from "@/lib/builder/constants"
import { ArrowDownIcon, ArrowUpIcon, PlusIcon } from "./icons"
import { IconButton, TrashButton } from "./Fields"

export type StructureOptions = { immediate?: boolean }
export type UpdateList<T> = (items: T[], options?: StructureOptions) => void

type SubsectionProps = {
  id: string
  title: string
  description?: string
  count?: number
  addLabel?: string
  onAdd?: () => void
  addDisabled?: boolean
  emptyText?: string
  isEmpty?: boolean
  children: ReactNode
  className?: string
}

export function Subsection({
  id,
  title,
  description,
  count,
  addLabel,
  onAdd,
  addDisabled,
  emptyText,
  isEmpty,
  children,
  className,
}: SubsectionProps) {
  const headingId = `${id}-heading`
  return (
    <section className={clsx("builder-subsection", className)} aria-labelledby={headingId}>
      <header className="builder-subsection__header">
        <div className="builder-subsection__copy">
          <h3 id={headingId} className="builder-subsection__title">
            {title}
            {typeof count === "number" ? (
              <span className="builder-subsection__count" aria-label={`${count} added`}>
                {count}
              </span>
            ) : null}
          </h3>
          {description ? <p className="builder-subsection__description">{description}</p> : null}
        </div>
        {onAdd && addLabel ? (
          <button
            type="button"
            className="builder-button builder-button--secondary builder-button--small"
            onClick={onAdd}
            disabled={addDisabled}
          >
            <PlusIcon className="builder-icon builder-icon--sm" />
            <span>{addLabel}</span>
          </button>
        ) : null}
      </header>
      {children}
      {emptyText && isEmpty ? <p className="builder-empty">{emptyText}</p> : null}
    </section>
  )
}

type EntryCardProps = {
  index: number
  title: string
  subtitle?: string
  onMoveUp?: () => void
  onMoveDown?: () => void
  canMoveUp?: boolean
  canMoveDown?: boolean
  onRemove?: () => void
  removeLabel: string
  children: ReactNode
}

export function EntryCard({
  index,
  title,
  subtitle,
  onMoveUp,
  onMoveDown,
  canMoveUp,
  canMoveDown,
  onRemove,
  removeLabel,
  children,
}: EntryCardProps) {
  return (
    <article className="builder-entry">
      <header className="builder-entry__header">
        <div className="builder-entry__title-wrap">
          <span className="builder-entry__index" aria-hidden="true">
            {String(index + 1).padStart(2, "0")}
          </span>
          <div>
            <h4 className="builder-entry__title">{title}</h4>
            {subtitle ? <p className="builder-entry__subtitle">{subtitle}</p> : null}
          </div>
        </div>
        <div className="builder-entry__actions">
          {onMoveUp ? (
            <IconButton label="Move entry up" onClick={onMoveUp} disabled={!canMoveUp}>
              <ArrowUpIcon className="builder-icon builder-icon--sm" />
            </IconButton>
          ) : null}
          {onMoveDown ? (
            <IconButton label="Move entry down" onClick={onMoveDown} disabled={!canMoveDown}>
              <ArrowDownIcon className="builder-icon builder-icon--sm" />
            </IconButton>
          ) : null}
          {onRemove ? <TrashButton label={removeLabel} onClick={onRemove} tone="danger" /> : null}
        </div>
      </header>
      <div className="builder-entry__body">{children}</div>
    </article>
  )
}

type StringListEditorProps = {
  idPrefix: string
  label: string
  hint?: string
  addLabel?: string
  addPlaceholder?: string
  values: string[]
  onChange: UpdateList<string>
  error?: string
  errors?: FieldErrors
  errorPrefix?: string
  disabled?: boolean
  maxItems?: number
}

/**
 * Editable list of short strings (e.g. technologies). New values are only
 * appended once non-empty so adding a row never creates an invalid empty item.
 */
export function StringListEditor({
  idPrefix,
  label,
  hint,
  addLabel = "Add",
  addPlaceholder,
  values,
  onChange,
  error,
  errors,
  errorPrefix,
  disabled,
  maxItems = 50,
}: StringListEditorProps) {
  const [pending, setPending] = useState("")
  const [localError, setLocalError] = useState<string | null>(null)
  const pendingId = useId()
  const trimmed = pending.trim()
  const duplicate = trimmed !== "" && values.some((value) => value.trim() === trimmed)
  const canAdd = trimmed !== "" && !duplicate && values.length < maxItems

  const addValue = () => {
    if (trimmed === "") {
      setLocalError("Enter a value before adding it.")
      return
    }
    if (values.length >= maxItems) {
      setLocalError(`You can add up to ${maxItems} values.`)
      return
    }
    if (duplicate) {
      setLocalError("That value is already in the list.")
      return
    }
    setLocalError(null)
    setPending("")
    onChange([...values, trimmed], { immediate: true })
  }

  const fieldErrors = errors ?? {}
  const groupError = error ?? (errorPrefix ? fieldErrors[errorPrefix] : undefined)
  const listError = localError ?? groupError ?? null

  return (
    <div className="builder-list-editor">
      <div className="builder-list-editor__heading">
        <p className="builder-list-editor__label">{label}</p>
        {hint ? <p className="builder-field__hint">{hint}</p> : null}
      </div>
      {values.length > 0 ? (
        <ul className="builder-chip-list">
          {values.map((value, index) => {
            const itemError = errorPrefix
              ? (fieldErrors[`${errorPrefix}.${index}`] ?? fieldErrors[`${errorPrefix}.${index}.text`])
              : undefined
            return (
              <li key={`${idPrefix}-${index}`} className="builder-chip-row">
                <div className="builder-chip-row__field">
                  <label className="builder-sr-only" htmlFor={`${idPrefix}-item-${index}`}>
                    {label} {index + 1}
                  </label>
                  <input
                    id={`${idPrefix}-item-${index}`}
                    className="builder-input"
                    type="text"
                    value={value}
                    maxLength={100}
                    disabled={disabled}
                    aria-invalid={Boolean(itemError) || undefined}
                    aria-describedby={itemError ? `${idPrefix}-item-${index}-error` : undefined}
                    onChange={(event) => {
                      const next = values.map((item, itemIndex) =>
                        itemIndex === index ? event.target.value : item,
                      )
                      onChange(next)
                    }}
                  />
                  {itemError ? (
                    <p
                      id={`${idPrefix}-item-${index}-error`}
                      className="builder-field__error"
                      role="alert"
                    >
                      {itemError}
                    </p>
                  ) : null}
                </div>
                <div className="builder-chip-row__actions">
                  <IconButton
                    label={`Move ${label} ${index + 1} up`}
                    disabled={disabled || index === 0}
                    onClick={() => {
                      const next = [...values]
                      ;[next[index - 1], next[index]] = [next[index], next[index - 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowUpIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <IconButton
                    label={`Move ${label} ${index + 1} down`}
                    disabled={disabled || index === values.length - 1}
                    onClick={() => {
                      const next = [...values]
                      ;[next[index + 1], next[index]] = [next[index], next[index + 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowDownIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <TrashButton
                    label={`Remove ${label} ${index + 1}`}
                    tone="danger"
                    disabled={disabled}
                    onClick={() => onChange(values.filter((_, itemIndex) => itemIndex !== index), { immediate: true })}
                  />
                </div>
              </li>
            )
          })}
        </ul>
      ) : null}
      <div className="builder-list-editor__add">
        <label className="builder-sr-only" htmlFor={pendingId}>
          Add {label.toLowerCase()}
        </label>
        <input
          id={pendingId}
          className="builder-input"
          type="text"
          value={pending}
          placeholder={addPlaceholder}
          maxLength={100}
          disabled={disabled || values.length >= maxItems}
          onChange={(event) => {
            setPending(event.target.value)
            setLocalError(null)
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault()
              addValue()
            }
          }}
        />
        <button
          type="button"
          className="builder-button builder-button--secondary builder-button--small"
          disabled={disabled || !canAdd}
          onClick={addValue}
        >
          <PlusIcon className="builder-icon builder-icon--sm" />
          <span>{addLabel}</span>
        </button>
      </div>
      {listError ? (
        <p className="builder-field__error" role="alert">
          {listError}
        </p>
      ) : null}
    </div>
  )
}

type BulletListEditorProps = {
  idPrefix: string
  label: string
  hint?: string
  addLabel?: string
  bullets: Bullet[]
  onChange: UpdateList<Bullet>
  errors?: FieldErrors
  errorPrefix?: string
  disabled?: boolean
  maxItems?: number
}

export function BulletListEditor({
  idPrefix,
  label,
  hint,
  addLabel = "Add bullet",
  bullets,
  onChange,
  errors = {},
  errorPrefix,
  disabled,
  maxItems = 100,
}: BulletListEditorProps) {
  const groupError = errorPrefix ? errors[errorPrefix] : undefined
  return (
    <div className="builder-list-editor">
      <div className="builder-list-editor__heading">
        <p className="builder-list-editor__label">{label}</p>
        {hint ? <p className="builder-field__hint">{hint}</p> : null}
      </div>
      {bullets.length > 0 ? (
        <ul className="builder-bullet-list">
          {bullets.map((bullet, index) => {
            const error = errorPrefix ? errors[`${errorPrefix}.${index}.text`] : undefined
            const inputId = `${idPrefix}-bullet-${index}`
            return (
              <li key={bullet.id} className="builder-bullet-row">
                <span className="builder-bullet-row__marker" aria-hidden="true">
                  •
                </span>
                <div className="builder-bullet-row__field">
                  <label className="builder-sr-only" htmlFor={inputId}>
                    {label} {index + 1}
                  </label>
                  <textarea
                    id={inputId}
                    className="builder-input builder-textarea builder-textarea--compact"
                    rows={2}
                    value={bullet.text}
                    maxLength={1000}
                    disabled={disabled}
                    aria-invalid={Boolean(error) || undefined}
                    aria-describedby={error ? `${inputId}-error` : undefined}
                    onChange={(event) => {
                      const next = bullets.map((item) =>
                        item.id === bullet.id ? { ...item, text: event.target.value } : item,
                      )
                      onChange(next)
                    }}
                  />
                  {error ? (
                    <p id={`${inputId}-error`} className="builder-field__error" role="alert">
                      {error}
                    </p>
                  ) : null}
                </div>
                <div className="builder-bullet-row__actions">
                  <IconButton
                    label={`Move bullet ${index + 1} up`}
                    disabled={disabled || index === 0}
                    onClick={() => {
                      const next = [...bullets]
                      ;[next[index - 1], next[index]] = [next[index], next[index - 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowUpIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <IconButton
                    label={`Move bullet ${index + 1} down`}
                    disabled={disabled || index === bullets.length - 1}
                    onClick={() => {
                      const next = [...bullets]
                      ;[next[index + 1], next[index]] = [next[index], next[index + 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowDownIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <TrashButton
                    label={`Remove bullet ${index + 1}`}
                    tone="danger"
                    disabled={disabled}
                    onClick={() => onChange(bullets.filter((item) => item.id !== bullet.id), { immediate: true })}
                  />
                </div>
              </li>
            )
          })}
        </ul>
      ) : null}
      {bullets.length < maxItems ? (
        <button
          type="button"
          className="builder-button builder-button--ghost builder-button--small"
          disabled={disabled}
          onClick={() => onChange([...bullets, createBullet("")], { immediate: true })}
        >
          <PlusIcon className="builder-icon builder-icon--sm" />
          <span>{addLabel}</span>
        </button>
      ) : (
        <p className="builder-field__hint">You have reached the limit of {maxItems} bullets.</p>
      )}
      {groupError ? (
        <p className="builder-field__error" role="alert">
          {groupError}
        </p>
      ) : null}
    </div>
  )
}

type LinksEditorProps = {
  idPrefix: string
  label?: string
  links: LinkItem[]
  onChange: UpdateList<LinkItem>
  errors?: FieldErrors
  errorPrefix?: string
  disabled?: boolean
  maxItems?: number
}

export function LinksEditor({
  idPrefix,
  label = "Other links",
  links,
  onChange,
  errors = {},
  errorPrefix,
  disabled,
  maxItems = 20,
}: LinksEditorProps) {
  const groupError = errorPrefix ? errors[errorPrefix] : undefined
  return (
    <div className="builder-list-editor">
      <div className="builder-list-editor__heading">
        <p className="builder-list-editor__label">{label}</p>
        <p className="builder-field__hint">
          Portfolio, writing, talks or any other relevant link. Full URLs only.
        </p>
      </div>
      {links.length > 0 ? (
        <ul className="builder-link-list">
          {links.map((link, index) => {
            const urlError = errorPrefix ? errors[`${errorPrefix}.${index}.url`] : undefined
            const labelId = `${idPrefix}-link-${index}-label`
            const urlId = `${idPrefix}-link-${index}-url`
            return (
              <li key={link.id} className="builder-link-row">
                <div className="builder-field">
                  <label className="builder-field__label" htmlFor={labelId}>
                    Label
                  </label>
                  <input
                    id={labelId}
                    className="builder-input"
                    type="text"
                    value={link.label}
                    maxLength={100}
                    placeholder="Portfolio"
                    disabled={disabled}
                    onChange={(event) => {
                      const next = links.map((item) =>
                        item.id === link.id ? { ...item, label: event.target.value } : item,
                      )
                      onChange(next)
                    }}
                  />
                </div>
                <div className="builder-field">
                  <label className="builder-field__label" htmlFor={urlId}>
                    URL
                  </label>
                  <input
                    id={urlId}
                    className="builder-input"
                    type="url"
                    value={link.url}
                    maxLength={500}
                    placeholder="https://example.com"
                    disabled={disabled}
                    aria-invalid={Boolean(urlError) || undefined}
                    aria-describedby={urlError ? `${urlId}-error` : undefined}
                    onChange={(event) => {
                      const next = links.map((item) =>
                        item.id === link.id ? { ...item, url: event.target.value } : item,
                      )
                      onChange(next)
                    }}
                  />
                  {urlError ? (
                    <p id={`${urlId}-error`} className="builder-field__error" role="alert">
                      {urlError}
                    </p>
                  ) : null}
                </div>
                <div className="builder-link-row__actions">
                  <IconButton
                    label={`Move link ${index + 1} up`}
                    disabled={disabled || index === 0}
                    onClick={() => {
                      const next = [...links]
                      ;[next[index - 1], next[index]] = [next[index], next[index - 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowUpIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <IconButton
                    label={`Move link ${index + 1} down`}
                    disabled={disabled || index === links.length - 1}
                    onClick={() => {
                      const next = [...links]
                      ;[next[index + 1], next[index]] = [next[index], next[index + 1]]
                      onChange(next, { immediate: true })
                    }}
                  >
                    <ArrowDownIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <TrashButton
                    label={`Remove link ${index + 1}`}
                    tone="danger"
                    disabled={disabled}
                    onClick={() => onChange(links.filter((item) => item.id !== link.id), { immediate: true })}
                  />
                </div>
              </li>
            )
          })}
        </ul>
      ) : null}
      {links.length < maxItems ? (
        <button
          type="button"
          className="builder-button builder-button--ghost builder-button--small"
          disabled={disabled}
          onClick={() => onChange([...links, createLinkItem()], { immediate: true })}
        >
          <PlusIcon className="builder-icon builder-icon--sm" />
          <span>Add link</span>
        </button>
      ) : null}
      {groupError ? (
        <p className="builder-field__error" role="alert">
          {groupError}
        </p>
      ) : null}
    </div>
  )
}

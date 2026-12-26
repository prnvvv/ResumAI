import {
  useEffect,
  useRef,
  useState,
  type InputHTMLAttributes,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react"
import clsx from "clsx"
import { deleteInputHistory, getInputHistory } from "@/lib/builder/api"
import type { InputHistoryFieldKey, Option } from "@/lib/builder/constants"
import type { InputHistorySuggestion } from "@/lib/builder/types"
import { isValidHexColor } from "@/lib/builder/validation"
import { ChevronDownIcon, CloseIcon, HistoryIcon, SpinnerIcon, TrashIcon } from "./icons"

function describedByIds(id: string, error?: string, hint?: string): string | undefined {
  const ids = [error ? `${id}-error` : null, hint ? `${id}-hint` : null].filter(Boolean)
  return ids.length > 0 ? ids.join(" ") : undefined
}

type FieldFrameProps = {
  id: string
  label: string
  error?: string
  hint?: string
  required?: boolean
  className?: string
  children: ReactNode
}

export function FieldFrame({
  id,
  label,
  error,
  hint,
  required,
  className,
  children,
}: FieldFrameProps) {
  return (
    <div className={clsx("builder-field", error && "builder-field--invalid", className)}>
      <label className="builder-field__label" htmlFor={id}>
        {label}
        {required ? (
          <span className="builder-field__required" aria-hidden="true">
            {" "}
            *
          </span>
        ) : null}
      </label>
      {children}
      {hint && !error ? (
        <p id={`${id}-hint`} className="builder-field__hint">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="builder-field__error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}

type HistoryInputProps = {
  id: string
  value: string
  onChange: (value: string) => void
  fieldKey: InputHistoryFieldKey
  token: string | null
  placeholder?: string
  maxLength?: number
  required?: boolean
  disabled?: boolean
  invalid?: boolean
  describedBy?: string
  autoComplete?: string
  className?: string
}

export function HistoryInput({
  id,
  value,
  onChange,
  fieldKey,
  token,
  placeholder,
  maxLength,
  required,
  disabled,
  invalid,
  describedBy,
  autoComplete = "off",
  className,
}: HistoryInputProps) {
  const [focused, setFocused] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)
  const [suggestions, setSuggestions] = useState<InputHistorySuggestion[]>([])
  const [loading, setLoading] = useState(false)
  const [busyDeleteId, setBusyDeleteId] = useState<string | null>(null)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [historyStatus, setHistoryStatus] = useState("")
  const requestRef = useRef(0)
  const listboxId = `${id}-history-list`
  const helpId = `${id}-history-help`
  const optionId = (index: number) => `${id}-history-option-${index}`
  const inputDescribedBy = [describedBy, helpId].filter(Boolean).join(" ") || undefined

  useEffect(() => {
    return () => {
      requestRef.current += 1
    }
  }, [])

  const loadSuggestions = async () => {
    if (!token || disabled) return
    const requestId = requestRef.current + 1
    requestRef.current = requestId
    setLoading(true)
    setHistoryError(null)
    try {
      const response = await getInputHistory(token, fieldKey)
      if (requestRef.current !== requestId) return
      setSuggestions(response.suggestions.slice(0, 5))
    } catch {
      if (requestRef.current !== requestId) return
      setSuggestions([])
    } finally {
      if (requestRef.current === requestId) setLoading(false)
    }
  }

  const query = value.trim().toLowerCase()
  const filtered = suggestions
    .filter((suggestion) => {
      const candidate = suggestion.value.toLowerCase()
      if (query === "") return true
      return candidate.includes(query) && candidate !== query
    })
    .slice(0, 5)

  const open = focused && !disabled && (filtered.length > 0 || loading || historyError !== null)

  const close = () => {
    setFocused(false)
    setActiveIndex(-1)
  }

  const selectSuggestion = (suggestion: InputHistorySuggestion) => {
    onChange(suggestion.value)
    setHistoryStatus(`Selected suggestion ${suggestion.value}.`)
    close()
  }

  const removeSuggestion = async (suggestion: InputHistorySuggestion) => {
    if (!token || busyDeleteId) return
    setBusyDeleteId(suggestion.id)
    setHistoryError(null)
    try {
      await deleteInputHistory(token, suggestion.id)
      setSuggestions((current) => current.filter((item) => item.id !== suggestion.id))
      setActiveIndex(-1)
      setHistoryStatus(`Removed suggestion ${suggestion.value}.`)
    } catch {
      setHistoryError("Couldn't remove that suggestion. Try again.")
    } finally {
      setBusyDeleteId(null)
    }
  }

  const activeSuggestion =
    open && activeIndex >= 0 && filtered[activeIndex] ? filtered[activeIndex] : undefined

  const handleKeyDown = (event: ReactKeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      if (filtered.length === 0) return
      event.preventDefault()
      setFocused(true)
      setActiveIndex((index) => (index + 1) % filtered.length)
      return
    }
    if (event.key === "ArrowUp") {
      if (filtered.length === 0) return
      event.preventDefault()
      setFocused(true)
      setActiveIndex((index) => (index <= 0 ? filtered.length - 1 : index - 1))
      return
    }
    if (event.key === "Enter" && activeSuggestion) {
      event.preventDefault()
      selectSuggestion(activeSuggestion)
      return
    }
    if (event.key === "Delete" && activeSuggestion) {
      event.preventDefault()
      void removeSuggestion(activeSuggestion)
      return
    }
    if (event.key === "Escape" && open) {
      event.preventDefault()
      event.stopPropagation()
      setActiveIndex(-1)
      setFocused(false)
      return
    }
    if (event.key === "Tab") {
      setActiveIndex(-1)
      setFocused(false)
    }
  }

  return (
    <div className={clsx("builder-combo", className)}>
      <input
        id={id}
        className="builder-input"
        type="text"
        value={value}
        placeholder={placeholder}
        maxLength={maxLength}
        required={required}
        disabled={disabled}
        autoComplete={autoComplete}
        spellCheck={false}
        role="combobox"
        aria-expanded={open}
        aria-controls={listboxId}
        aria-autocomplete="list"
        aria-activedescendant={
          open && activeIndex >= 0 && filtered[activeIndex] ? optionId(activeIndex) : undefined
        }
        aria-invalid={invalid || undefined}
        aria-describedby={inputDescribedBy}
        aria-keyshortcuts="ArrowDown ArrowUp Enter Escape Delete"
        onChange={(event) => {
          onChange(event.target.value)
          setActiveIndex(-1)
          if (!focused) setFocused(true)
        }}
        onFocus={() => {
          setFocused(true)
          void loadSuggestions()
        }}
        onBlur={() => {
          setFocused(false)
          setActiveIndex(-1)
        }}
        onKeyDown={handleKeyDown}
      />
      <span id={helpId} className="builder-sr-only">
        Use Up and Down arrows to review previous values, Enter to choose one, and Delete to
        remove the highlighted suggestion.
      </span>
      <span className="builder-sr-only" role="status" aria-live="polite">
        {historyStatus}
      </span>
      <span className="builder-combo__indicator" aria-hidden="true">
        {loading ? (
          <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
        ) : (
          <HistoryIcon className="builder-icon builder-icon--sm" />
        )}
      </span>
      {open ? (
        <div className="builder-combo__panel">
          {filtered.length > 0 ? (
            <ul
              id={listboxId}
              role="listbox"
              aria-label="Previous values for this field"
              className="builder-combo__list"
              onMouseDown={(event) => event.preventDefault()}
            >
              {filtered.map((suggestion, index) => (
                <li key={suggestion.id} className="builder-combo__row">
                  <button
                    type="button"
                    id={optionId(index)}
                    role="option"
                    aria-selected={index === activeIndex}
                    className={clsx(
                      "builder-combo__option",
                      index === activeIndex && "is-active",
                    )}
                    tabIndex={-1}
                    onMouseEnter={() => setActiveIndex(index)}
                    onClick={() => selectSuggestion(suggestion)}
                  >
                    <span className="builder-combo__value">{suggestion.value}</span>
                    <span className="builder-combo__meta">
                      {suggestion.usage_count === 1 ? "1 use" : `${suggestion.usage_count} uses`}
                    </span>
                  </button>
                  <button
                    type="button"
                    className="builder-combo__delete"
                    aria-label={`Remove suggestion ${suggestion.value}`}
                    title="Remove suggestion (highlight it and press Delete)"
                    aria-keyshortcuts="Delete"
                    tabIndex={-1}
                    disabled={busyDeleteId === suggestion.id}
                    onClick={() => void removeSuggestion(suggestion)}
                  >
                    {busyDeleteId === suggestion.id ? (
                      <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                    ) : (
                      <CloseIcon className="builder-icon builder-icon--sm" />
                    )}
                  </button>
                </li>
              ))}
            </ul>
          ) : loading ? (
            <p className="builder-combo__empty" role="status">
              Loading previous values…
            </p>
          ) : null}
          {historyError ? (
            <p className="builder-combo__error" role="alert">
              {historyError}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

export type TextFieldProps = {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  hint?: string
  required?: boolean
  placeholder?: string
  type?: "text" | "email" | "tel" | "url" | "month"
  maxLength?: number
  inputMode?: InputHTMLAttributes<HTMLInputElement>["inputMode"]
  autoComplete?: string
  disabled?: boolean
  historyKey?: InputHistoryFieldKey
  token?: string | null
  className?: string
}

export function TextField({
  id,
  label,
  value,
  onChange,
  error,
  hint,
  required,
  placeholder,
  type = "text",
  maxLength,
  inputMode,
  autoComplete,
  disabled,
  historyKey,
  token,
  className,
}: TextFieldProps) {
  const describedBy = describedByIds(id, error, hint)
  return (
    <FieldFrame
      id={id}
      label={label}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      {historyKey ? (
        <HistoryInput
          key={`${historyKey}:${token ? "auth" : "anon"}`}
          id={id}
          value={value}
          onChange={onChange}
          fieldKey={historyKey}
          token={token ?? null}
          placeholder={placeholder}
          maxLength={maxLength}
          required={required}
          disabled={disabled}
          invalid={Boolean(error)}
          describedBy={describedBy}
          autoComplete={autoComplete ?? "off"}
        />
      ) : (
        <input
          id={id}
          className="builder-input"
          type={type}
          value={value}
          placeholder={placeholder}
          maxLength={maxLength}
          inputMode={inputMode}
          autoComplete={autoComplete}
          required={required}
          disabled={disabled}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </FieldFrame>
  )
}

export type TextAreaFieldProps = {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  hint?: string
  required?: boolean
  placeholder?: string
  maxLength?: number
  rows?: number
  disabled?: boolean
  className?: string
}

export function TextAreaField({
  id,
  label,
  value,
  onChange,
  error,
  hint,
  required,
  placeholder,
  maxLength,
  rows = 3,
  disabled,
  className,
}: TextAreaFieldProps) {
  const describedBy = describedByIds(id, error, hint)
  return (
    <FieldFrame
      id={id}
      label={label}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      <textarea
        id={id}
        className="builder-input builder-textarea"
        value={value}
        placeholder={placeholder}
        maxLength={maxLength}
        rows={rows}
        required={required}
        disabled={disabled}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={describedBy}
        onChange={(event) => onChange(event.target.value)}
      />
    </FieldFrame>
  )
}

export type SelectFieldProps = {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  options: readonly Option[]
  error?: string
  hint?: string
  required?: boolean
  disabled?: boolean
  className?: string
}

export function SelectField({
  id,
  label,
  value,
  onChange,
  options,
  error,
  hint,
  required,
  disabled,
  className,
}: SelectFieldProps) {
  const describedBy = describedByIds(id, error, hint)
  return (
    <FieldFrame
      id={id}
      label={label}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      <span className="builder-select">
        <select
          id={id}
          className="builder-input builder-select__control"
          value={value}
          required={required}
          disabled={disabled}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDownIcon className="builder-icon builder-icon--sm builder-select__chevron" />
      </span>
    </FieldFrame>
  )
}

export type CheckboxFieldProps = {
  id: string
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  hint?: string
  disabled?: boolean
  className?: string
}

export function CheckboxField({
  id,
  label,
  checked,
  onChange,
  hint,
  disabled,
  className,
}: CheckboxFieldProps) {
  return (
    <div className={clsx("builder-check-wrap", className)}>
      <label className="builder-check" htmlFor={id}>
        <input
          id={id}
          type="checkbox"
          className="builder-check__input"
          checked={checked}
          disabled={disabled}
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span className="builder-check__label">{label}</span>
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="builder-field__hint">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

export type ColorFieldProps = {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  hint?: string
  disabled?: boolean
  className?: string
}

export function ColorField({
  id,
  label,
  value,
  onChange,
  error,
  hint,
  disabled,
  className,
}: ColorFieldProps) {
  const describedBy = describedByIds(id, error, hint)
  const pickerValue = isValidHexColor(value) ? value : "#000000"
  return (
    <FieldFrame id={id} label={label} error={error} hint={hint} className={className}>
      <div className="builder-color">
        <input
          type="color"
          className="builder-color__picker"
          value={pickerValue}
          disabled={disabled}
          aria-label={`${label} colour picker`}
          onChange={(event) => onChange(event.target.value.toUpperCase())}
        />
        <input
          id={id}
          type="text"
          className="builder-input builder-color__hex"
          value={value}
          maxLength={7}
          spellCheck={false}
          autoComplete="off"
          disabled={disabled}
          placeholder="#1E3A5F"
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          onChange={(event) => onChange(event.target.value.toUpperCase())}
        />
      </div>
    </FieldFrame>
  )
}

export function IconButton({
  label,
  onClick,
  disabled,
  tone = "neutral",
  children,
  className,
}: {
  label: string
  onClick: () => void
  disabled?: boolean
  tone?: "neutral" | "danger"
  children: ReactNode
  className?: string
}) {
  return (
    <button
      type="button"
      className={clsx(
        "builder-icon-button",
        tone === "danger" && "builder-icon-button--danger",
        className,
      )}
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

export function TrashButton(props: Omit<Parameters<typeof IconButton>[0], "children">) {
  return (
    <IconButton {...props}>
      <TrashIcon className="builder-icon builder-icon--sm" />
    </IconButton>
  )
}

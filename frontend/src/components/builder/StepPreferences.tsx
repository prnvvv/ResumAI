import {
  DENSITY_OPTIONS,
  FONT_OPTIONS,
  FONT_SIZE_OPTIONS,
  HEADING_STYLE_OPTIONS,
  LAYOUT_OPTIONS,
  MARGIN_OPTIONS,
  NAME_DISPLAY_STYLE_OPTIONS,
  ORIENTATION_OPTIONS,
  PAGE_COUNT_OPTIONS,
  PAGE_SIZE_OPTIONS,
  PALETTE_COLORS,
  PALETTE_OPTIONS,
  RESUME_PURPOSE_OPTIONS,
} from "@/lib/builder/constants"
import type {
  ColorPalette,
  ColorPreferences,
  Density,
  FontSize,
  HeadingStyle,
  MarginStyle,
  NameDisplayStyle,
  Orientation,
  PageCount,
  PageSize,
  ResumeLayout,
  ResumePreferences,
  ResumePurpose,
  SupportedFont,
} from "@/lib/builder/types"
import { CheckboxField, ColorField, SelectField, TextAreaField, TextField } from "./Fields"
import { Subsection } from "./Entries"
import type { StepProps } from "./stepTypes"

function parsePageCount(value: string): PageCount {
  if (value === "1") return 1
  if (value === "2") return 2
  if (value === "3") return 3
  return "flexible"
}

type ColorKey = "primary" | "heading" | "body" | "sidebar_background"

export function StepPreferences({ draft, errors, update, token, disabled }: StepProps) {
  const preferences = draft.preferences

  const patchPreferences = (patch: Partial<ResumePreferences>) => {
    update((current) => ({
      ...current,
      preferences: { ...current.preferences, ...patch },
    }))
  }

  const setColor = (key: ColorKey, value: string) => {
    const colors: ColorPreferences = { ...preferences.colors, palette: "custom" }
    colors[key] = value
    patchPreferences({ colors })
  }

  const handlePalette = (value: string) => {
    const palette = value as ColorPalette
    const colors: ColorPreferences =
      palette === "custom"
        ? { ...preferences.colors, palette: "custom" }
        : { ...PALETTE_COLORS[palette], palette }
    patchPreferences({ colors })
  }

  const customPurposeError = errors["preferences.custom_purpose"]

  return (
    <div className="builder-step">
      <Subsection
        id="pref-target"
        title="Target and purpose"
        description="Context for this resume version. You can leave targets empty for a general resume."
      >
        <div className="builder-grid builder-grid--2">
          <SelectField
            id="pref-purpose"
            label="Resume purpose"
            value={preferences.resume_purpose}
            options={RESUME_PURPOSE_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ resume_purpose: value as ResumePurpose })}
          />
          <TextField
            id="pref-target-role"
            label="Target role"
            value={preferences.target_role}
            onChange={(value) => patchPreferences({ target_role: value })}
            placeholder="Backend Engineer"
            maxLength={200}
            disabled={disabled}
            historyKey="preferences.target_role"
            token={token}
            error={errors["preferences.target_role"]}
            hint="Optional. Shown in suggestions while you type."
          />
          {preferences.resume_purpose === "other" ? (
            <TextField
              id="pref-custom-purpose"
              label="Describe the custom purpose"
              value={preferences.custom_purpose}
              onChange={(value) => patchPreferences({ custom_purpose: value })}
              placeholder="e.g. Fellowship application"
              maxLength={100}
              required
              disabled={disabled}
              error={customPurposeError}
              className="builder-field--span-2"
            />
          ) : null}
          <TextField
            id="pref-target-company"
            label="Target company"
            value={preferences.target_company}
            onChange={(value) => patchPreferences({ target_company: value })}
            placeholder="Acme Corp"
            maxLength={200}
            disabled={disabled}
            historyKey="preferences.target_company"
            token={token}
            error={errors["preferences.target_company"]}
          />
          <TextField
            id="pref-target-industry"
            label="Target industry"
            value={preferences.target_industry}
            onChange={(value) => patchPreferences({ target_industry: value })}
            placeholder="Fintech, healthcare, SaaS…"
            maxLength={200}
            disabled={disabled}
            historyKey="preferences.target_industry"
            token={token}
            error={errors["preferences.target_industry"]}
          />
          <TextAreaField
            id="pref-job-description"
            label="Job description"
            value={preferences.job_description}
            onChange={(value) => patchPreferences({ job_description: value })}
            placeholder="Paste the job description here (optional)."
            maxLength={50000}
            rows={5}
            disabled={disabled}
            error={errors["preferences.job_description"]}
            hint="Optional. Stored with this resume only and never used as input suggestions."
            className="builder-field--span-2"
          />
        </div>
      </Subsection>

      <Subsection
        id="pref-format"
        title="Page format"
        description="Layout preferences are saved as structured data for later resume generation."
      >
        <div className="builder-grid builder-grid--3">
          <SelectField
            id="pref-page-count"
            label="Page count"
            value={String(preferences.page_count)}
            options={PAGE_COUNT_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ page_count: parsePageCount(value) })}
          />
          <SelectField
            id="pref-page-size"
            label="Page size"
            value={preferences.page_size}
            options={PAGE_SIZE_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ page_size: value as PageSize })}
          />
          <SelectField
            id="pref-orientation"
            label="Orientation"
            value={preferences.orientation}
            options={ORIENTATION_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ orientation: value as Orientation })}
          />
          <SelectField
            id="pref-layout"
            label="Column layout"
            value={preferences.layout}
            options={LAYOUT_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ layout: value as ResumeLayout })}
          />
          <SelectField
            id="pref-density"
            label="Density"
            value={preferences.density}
            options={DENSITY_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ density: value as Density })}
          />
          <SelectField
            id="pref-margin"
            label="Margins"
            value={preferences.margin}
            options={MARGIN_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ margin: value as MarginStyle })}
          />
        </div>
        <CheckboxField
          id="pref-sidebar"
          label="Include a sidebar"
          checked={preferences.sidebar_enabled}
          disabled={disabled}
          onChange={(checked) => patchPreferences({ sidebar_enabled: checked })}
          hint="Applies to double-column layouts. Content is always stored once."
        />
      </Subsection>

      <Subsection id="pref-typography" title="Typography and headings">
        <div className="builder-grid builder-grid--3">
          <SelectField
            id="pref-font"
            label="Font family"
            value={preferences.font}
            options={FONT_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ font: value as SupportedFont })}
          />
          <SelectField
            id="pref-font-size"
            label="Font size"
            value={preferences.font_size}
            options={FONT_SIZE_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ font_size: value as FontSize })}
          />
          <SelectField
            id="pref-heading-style"
            label="Heading style"
            value={preferences.heading_style}
            options={HEADING_STYLE_OPTIONS}
            disabled={disabled}
            onChange={(value) => patchPreferences({ heading_style: value as HeadingStyle })}
          />
          <SelectField
            id="pref-name-style"
            label="Name display"
            value={preferences.name_display_style}
            options={NAME_DISPLAY_STYLE_OPTIONS}
            disabled={disabled}
            onChange={(value) =>
              patchPreferences({ name_display_style: value as NameDisplayStyle })
            }
          />
        </div>
      </Subsection>

      <Subsection
        id="pref-colors"
        title="Colour palette"
        description="Pick a preset or set custom HEX colours. Editing any colour switches to custom."
      >
        <SelectField
          id="pref-palette"
          label="Palette preset"
          value={preferences.colors.palette}
          options={PALETTE_OPTIONS}
          disabled={disabled}
          onChange={handlePalette}
          error={errors["preferences.colors.palette"]}
        />
        <div className="builder-grid builder-grid--2">
          <ColorField
            id="pref-color-primary"
            label="Primary accent"
            value={preferences.colors.primary}
            onChange={(value) => setColor("primary", value)}
            disabled={disabled}
            error={errors["preferences.colors.primary"]}
          />
          <ColorField
            id="pref-color-heading"
            label="Heading text"
            value={preferences.colors.heading}
            onChange={(value) => setColor("heading", value)}
            disabled={disabled}
            error={errors["preferences.colors.heading"]}
          />
          <ColorField
            id="pref-color-body"
            label="Body text"
            value={preferences.colors.body}
            onChange={(value) => setColor("body", value)}
            disabled={disabled}
            error={errors["preferences.colors.body"]}
          />
          <ColorField
            id="pref-color-sidebar"
            label="Sidebar background"
            value={preferences.colors.sidebar_background}
            onChange={(value) => setColor("sidebar_background", value)}
            disabled={disabled}
            error={errors["preferences.colors.sidebar_background"]}
          />
        </div>
      </Subsection>
    </div>
  )
}

import { EXPERIENCE_LEVELS } from "@/lib/ingestion/validation"
import type { JobContextInput } from "@/lib/ingestion/types"

type JobContextFieldsProps = {
  values: JobContextInput
  onChange: (next: JobContextInput) => void
  disabled: boolean
}

export function JobContextFields({ values, onChange, disabled }: JobContextFieldsProps) {
  const update = <K extends keyof JobContextInput>(key: K, value: JobContextInput[K]) => {
    onChange({ ...values, [key]: value })
  }

  return (
    <fieldset className="upload-context" disabled={disabled}>
      <legend className="upload-context__legend">Tell us about the opportunity (Optional)</legend>
      <p className="upload-context__hint">
        Add a role or job description to keep this upload tied to a specific opportunity. Every
        field is optional — leave them all blank for general resume extraction.
      </p>

      <div className="upload-context__grid">
        <div className="upload-field">
          <label className="upload-field__label" htmlFor="upload-target-role">
            Target Job Role
          </label>
          <input
            id="upload-target-role"
            className="upload-field__input"
            type="text"
            maxLength={200}
            autoComplete="organization-title"
            placeholder="e.g. Backend Engineer"
            value={values.target_role}
            onChange={(event) => update("target_role", event.target.value)}
          />
        </div>

        <div className="upload-field">
          <label className="upload-field__label" htmlFor="upload-company">
            Company Name
          </label>
          <input
            id="upload-company"
            className="upload-field__input"
            type="text"
            maxLength={200}
            autoComplete="organization"
            placeholder="e.g. Acme Labs"
            value={values.company_name}
            onChange={(event) => update("company_name", event.target.value)}
          />
        </div>

        <div className="upload-field upload-field--full">
          <label className="upload-field__label" htmlFor="upload-experience-level">
            Experience Level
          </label>
          <select
            id="upload-experience-level"
            className="upload-field__input upload-field__select"
            value={values.experience_level}
            onChange={(event) => update("experience_level", event.target.value)}
          >
            {EXPERIENCE_LEVELS.map((level) => (
              <option key={level.value} value={level.value}>
                {level.label}
              </option>
            ))}
          </select>
        </div>

        <div className="upload-field upload-field--full">
          <label className="upload-field__label" htmlFor="upload-job-description">
            Job description
          </label>
          <textarea
            id="upload-job-description"
            className="upload-field__input upload-field__textarea"
            rows={3}
            maxLength={50_000}
            placeholder="Paste the complete job description here. Responsibilities, required skills, qualifications, and keywords all help future analysis."
            value={values.job_description}
            onChange={(event) => update("job_description", event.target.value)}
          />
        </div>

        <div className="upload-field upload-field--full">
          <label className="upload-field__label" htmlFor="upload-additional-context">
            Additional Context
          </label>
          <textarea
            id="upload-additional-context"
            className="upload-field__input upload-field__textarea"
            rows={2}
            maxLength={5_000}
            placeholder="Anything else that might be relevant to a future analysis (optional)"
            value={values.additional_context}
            onChange={(event) => update("additional_context", event.target.value)}
          />
        </div>
      </div>
    </fieldset>
  )
}

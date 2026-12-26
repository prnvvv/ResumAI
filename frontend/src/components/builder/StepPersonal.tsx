import { LinksEditor, Subsection } from "./Entries"
import { TextAreaField, TextField } from "./Fields"
import type { StepProps } from "./stepTypes"

export function StepPersonal({ draft, errors, update, token, disabled }: StepProps) {
  const content = draft.original_content
  const personal = content.personal_info
  const summary = content.summary

  const patchPersonal = (patch: Partial<typeof personal>) => {
    update((current) => ({
      ...current,
      original_content: {
        ...current.original_content,
        personal_info: { ...current.original_content.personal_info, ...patch },
      },
    }))
  }

  const patchSummary = (patch: Partial<typeof summary>) => {
    update((current) => ({
      ...current,
      original_content: {
        ...current.original_content,
        summary: { ...current.original_content.summary, ...patch },
      },
    }))
  }

  const setOtherLinks = (
    links: typeof personal.other_links,
    options?: { immediate?: boolean },
  ) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          personal_info: {
            ...current.original_content.personal_info,
            other_links: links,
          },
        },
      }),
      options,
    )
  }

  return (
    <div className="builder-step">
      <Subsection
        id="personal-basics"
        title="Contact details"
        description="Drafts can stay partial. A full name and at least one of email or phone are required before marking a resume ready."
      >
        <div className="builder-grid builder-grid--2">
          <TextField
            id="personal-full-name"
            label="Full name"
            value={personal.full_name}
            onChange={(value) => patchPersonal({ full_name: value })}
            placeholder="Aarav Sharma"
            maxLength={150}
            disabled={disabled}
            autoComplete="name"
            error={errors["original_content.personal_info.full_name"]}
            required={draft.status === "ready_for_generation"}
          />
          <TextField
            id="personal-title"
            label="Professional title"
            value={personal.professional_title}
            onChange={(value) => patchPersonal({ professional_title: value })}
            placeholder="Software Engineer"
            maxLength={150}
            disabled={disabled}
            historyKey="personal_info.professional_title"
            token={token}
            error={errors["original_content.personal_info.professional_title"]}
          />
          <TextField
            id="personal-email"
            label="Email"
            type="email"
            value={personal.email}
            onChange={(value) => patchPersonal({ email: value })}
            placeholder="you@example.com"
            maxLength={254}
            disabled={disabled}
            autoComplete="email"
            error={errors["original_content.personal_info.email"]}
            hint="Kept private to your account and excluded from input suggestions."
          />
          <TextField
            id="personal-phone"
            label="Phone"
            type="tel"
            value={personal.phone}
            onChange={(value) => patchPersonal({ phone: value })}
            placeholder="+91 98765 43210"
            maxLength={50}
            disabled={disabled}
            autoComplete="tel"
            error={errors["original_content.personal_info.phone"]}
            hint="Excluded from input suggestions."
          />
          <TextField
            id="personal-location"
            label="Location"
            value={personal.location}
            onChange={(value) => patchPersonal({ location: value })}
            placeholder="Bengaluru, India"
            maxLength={150}
            disabled={disabled}
            historyKey="personal_info.location"
            token={token}
            error={errors["original_content.personal_info.location"]}
          />
        </div>
      </Subsection>

      <Subsection
        id="personal-links"
        title="Profile links"
        description="Links are stored with the resume for later use. Full http(s) URLs only."
      >
        <div className="builder-grid builder-grid--2">
          <TextField
            id="personal-linkedin"
            label="LinkedIn URL"
            type="url"
            value={personal.linkedin_url}
            onChange={(value) => patchPersonal({ linkedin_url: value })}
            placeholder="https://linkedin.com/in/username"
            maxLength={500}
            disabled={disabled}
            error={errors["original_content.personal_info.linkedin_url"]}
          />
          <TextField
            id="personal-github"
            label="GitHub URL"
            type="url"
            value={personal.github_url}
            onChange={(value) => patchPersonal({ github_url: value })}
            placeholder="https://github.com/username"
            maxLength={500}
            disabled={disabled}
            error={errors["original_content.personal_info.github_url"]}
          />
          <TextField
            id="personal-portfolio"
            label="Portfolio URL"
            type="url"
            value={personal.portfolio_url}
            onChange={(value) => patchPersonal({ portfolio_url: value })}
            placeholder="https://yourname.dev"
            maxLength={500}
            disabled={disabled}
            error={errors["original_content.personal_info.portfolio_url"]}
          />
          <TextField
            id="personal-website"
            label="Personal website"
            type="url"
            value={personal.website_url}
            onChange={(value) => patchPersonal({ website_url: value })}
            placeholder="https://example.com"
            maxLength={500}
            disabled={disabled}
            error={errors["original_content.personal_info.website_url"]}
          />
        </div>
        <LinksEditor
          idPrefix="personal-other-links"
          links={personal.other_links}
          onChange={setOtherLinks}
          errors={errors}
          errorPrefix="original_content.personal_info.other_links"
          disabled={disabled}
        />
      </Subsection>

      <Subsection
        id="personal-summary"
        title="Professional summary"
        description="Write in your own words. Later AI suggestions will never invent experience or metrics."
      >
        <div className="builder-stack">
          <TextAreaField
            id="personal-summary-text"
            label="Summary"
            value={summary.summary}
            onChange={(value) => patchSummary({ summary: value })}
            placeholder="Two to four lines describing your focus, strengths and what you want next."
            maxLength={5000}
            rows={5}
            disabled={disabled}
            error={errors["original_content.summary.summary"]}
          />
          <TextAreaField
            id="personal-summary-context"
            label="Additional context"
            value={summary.additional_context}
            onChange={(value) => patchSummary({ additional_context: value })}
            placeholder="Career goals, constraints or anything a future editor should know (optional)."
            maxLength={2000}
            rows={3}
            disabled={disabled}
            error={errors["original_content.summary.additional_context"]}
          />
        </div>
      </Subsection>
    </div>
  )
}

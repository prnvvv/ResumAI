import {
  createAchievementEntry,
  createCertificationEntry,
  createInterestEntry,
  createLanguageEntry,
  createLeadershipEntry,
  createPublicationEntry,
  createReferenceEntry,
  createVolunteerEntry,
} from "@/lib/builder/constants"
import { moveInList, setContentList } from "@/lib/builder/draft"
import type { OriginalContent } from "@/lib/builder/types"
import { BulletListEditor, EntryCard, Subsection } from "./Entries"
import { CheckboxField, TextAreaField, TextField } from "./Fields"
import { CustomSectionsEditor } from "./CustomSectionsEditor"
import type { StepProps, UpdateDraft } from "./stepTypes"

type ListKey = Exclude<keyof OriginalContent, "personal_info" | "summary" | "custom_sections">

function listOps<K extends ListKey>(key: K, update: UpdateDraft) {
  type Item = OriginalContent[K][number]

  return {
    patch: (
      index: number,
      patch: Partial<Item>,
      options?: { immediate?: boolean },
    ) => {
      update((draft) => {
        const items = draft.original_content[key] as Item[]
        const next = items.map((item, itemIndex) =>
          itemIndex === index ? { ...item, ...patch } : item,
        )
        return setContentList(draft, key, next as OriginalContent[K])
      }, options)
    },
    add: (item: Item) => {
      update(
        (draft) => {
          const items = draft.original_content[key] as Item[]
          return setContentList(draft, key, [...items, item] as OriginalContent[K])
        },
        { immediate: true },
      )
    },
    remove: (index: number) => {
      update(
        (draft) => {
          const items = draft.original_content[key] as Item[]
          return setContentList(
            draft,
            key,
            items.filter((_, itemIndex) => itemIndex !== index) as OriginalContent[K],
          )
        },
        { immediate: true },
      )
    },
    move: (index: number, direction: -1 | 1) => {
      update(
        (draft) => {
          const items = draft.original_content[key] as Item[]
          return setContentList(
            draft,
            key,
            moveInList(items, index, direction) as OriginalContent[K],
          )
        },
        { immediate: true },
      )
    },
  }
}

export function StepAdditional({ draft, errors, update, token, disabled }: StepProps) {
  const content = draft.original_content

  const certifications = listOps("certifications", update)
  const achievements = listOps("achievements", update)
  const leadership = listOps("leadership", update)
  const publications = listOps("publications", update)
  const volunteer = listOps("volunteer_experience", update)
  const languages = listOps("languages", update)
  const interests = listOps("interests", update)
  const references = listOps("references", update)

  return (
    <div className="builder-step">
      <Subsection
        id="certifications-section"
        title="Certifications"
        description="Professional certifications and licences. Dates use YYYY-MM."
        count={content.certifications.length}
        addLabel="Add certification"
        onAdd={() => certifications.add(createCertificationEntry())}
        addDisabled={disabled}
        emptyText="No certifications added yet."
        isEmpty={content.certifications.length === 0}
      >
        {content.certifications.length > 0 ? (
          <div className="builder-entries">
            {content.certifications.map((entry, index) => {
              const prefix = `original_content.certifications.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={entry.name.trim() || `Certification ${index + 1}`}
                  subtitle={entry.organization.trim() || undefined}
                  removeLabel={`Remove certification ${index + 1}`}
                  onRemove={() => certifications.remove(index)}
                  onMoveUp={() => certifications.move(index, -1)}
                  onMoveDown={() => certifications.move(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.certifications.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`cert-${index}-name`}
                      label="Certification name"
                      value={entry.name}
                      onChange={(value) => certifications.patch(index, { name: value })}
                      placeholder="AWS Certified Solutions Architect"
                      maxLength={200}
                      disabled={disabled}
                    />
                    <TextField
                      id={`cert-${index}-organization`}
                      label="Issuing organization"
                      value={entry.organization}
                      onChange={(value) => certifications.patch(index, { organization: value })}
                      placeholder="Amazon Web Services"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="certifications.organization"
                      token={token}
                    />
                    <TextField
                      id={`cert-${index}-issue-date`}
                      label="Issue date"
                      type="month"
                      value={entry.issue_date}
                      onChange={(value) => certifications.patch(index, { issue_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.issue_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`cert-${index}-expiration-date`}
                      label="Expiration date"
                      type="month"
                      value={entry.expiration_date}
                      onChange={(value) =>
                        certifications.patch(index, { expiration_date: value })
                      }
                      disabled={disabled}
                      error={errors[`${prefix}.expiration_date`]}
                      hint="YYYY-MM. Leave empty if it does not expire."
                    />
                    <TextField
                      id={`cert-${index}-credential-id`}
                      label="Credential ID"
                      value={entry.credential_id}
                      onChange={(value) => certifications.patch(index, { credential_id: value })}
                      maxLength={150}
                      disabled={disabled}
                    />
                    <TextField
                      id={`cert-${index}-credential-url`}
                      label="Credential URL"
                      type="url"
                      value={entry.credential_url}
                      onChange={(value) => certifications.patch(index, { credential_url: value })}
                      placeholder="https://verify.example.com/…"
                      maxLength={500}
                      disabled={disabled}
                      error={errors[`${prefix}.credential_url`]}
                    />
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="achievements-section"
        title="Achievements"
        description="Awards, rankings, competitive results and notable recognitions."
        count={content.achievements.length}
        addLabel="Add achievement"
        onAdd={() => achievements.add(createAchievementEntry())}
        addDisabled={disabled}
        emptyText="No achievements added yet."
        isEmpty={content.achievements.length === 0}
      >
        {content.achievements.length > 0 ? (
          <div className="builder-entries">
            {content.achievements.map((entry, index) => {
              const prefix = `original_content.achievements.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={entry.title.trim() || `Achievement ${index + 1}`}
                  subtitle={entry.organization.trim() || undefined}
                  removeLabel={`Remove achievement ${index + 1}`}
                  onRemove={() => achievements.remove(index)}
                  onMoveUp={() => achievements.move(index, -1)}
                  onMoveDown={() => achievements.move(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.achievements.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`ach-${index}-title`}
                      label="Title"
                      value={entry.title}
                      onChange={(value) => achievements.patch(index, { title: value })}
                      placeholder="Best Paper Award"
                      maxLength={200}
                      disabled={disabled}
                    />
                    <TextField
                      id={`ach-${index}-organization`}
                      label="Organization"
                      value={entry.organization}
                      onChange={(value) => achievements.patch(index, { organization: value })}
                      placeholder="IEEE"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="achievements.organization"
                      token={token}
                    />
                    <TextField
                      id={`ach-${index}-date`}
                      label="Date"
                      type="month"
                      value={entry.date}
                      onChange={(value) => achievements.patch(index, { date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.date`]}
                      hint="YYYY-MM"
                    />
                    <TextAreaField
                      id={`ach-${index}-description`}
                      label="Description"
                      value={entry.description}
                      onChange={(value) => achievements.patch(index, { description: value })}
                      maxLength={2000}
                      rows={2}
                      disabled={disabled}
                      className="builder-field--span-2"
                    />
                    <TextAreaField
                      id={`ach-${index}-details`}
                      label="Additional details"
                      value={entry.additional_details}
                      onChange={(value) =>
                        achievements.patch(index, { additional_details: value })
                      }
                      maxLength={2000}
                      rows={2}
                      disabled={disabled}
                      className="builder-field--span-2"
                    />
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="leadership-section"
        title="Leadership and activities"
        description="Clubs, communities, student bodies and volunteer leadership roles."
        count={content.leadership.length}
        addLabel="Add leadership entry"
        onAdd={() => leadership.add(createLeadershipEntry())}
        addDisabled={disabled}
        emptyText="No leadership entries added yet."
        isEmpty={content.leadership.length === 0}
      >
        {content.leadership.length > 0 ? (
          <div className="builder-entries">
            {content.leadership.map((entry, index) => {
              const prefix = `original_content.leadership.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={
                    entry.position.trim() ||
                    entry.organization.trim() ||
                    `Leadership entry ${index + 1}`
                  }
                  subtitle={entry.organization.trim() || undefined}
                  removeLabel={`Remove leadership entry ${index + 1}`}
                  onRemove={() => leadership.remove(index)}
                  onMoveUp={() => leadership.move(index, -1)}
                  onMoveDown={() => leadership.move(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.leadership.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`lead-${index}-organization`}
                      label="Organization"
                      value={entry.organization}
                      onChange={(value) => leadership.patch(index, { organization: value })}
                      placeholder="Coding Club, University"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="leadership.organization"
                      token={token}
                    />
                    <TextField
                      id={`lead-${index}-position`}
                      label="Position"
                      value={entry.position}
                      onChange={(value) => leadership.patch(index, { position: value })}
                      placeholder="Technical Lead"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="leadership.position"
                      token={token}
                    />
                    <TextField
                      id={`lead-${index}-start`}
                      label="Start date"
                      type="month"
                      value={entry.start_date}
                      onChange={(value) => leadership.patch(index, { start_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.start_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`lead-${index}-end`}
                      label="End date"
                      type="month"
                      value={entry.end_date}
                      onChange={(value) => leadership.patch(index, { end_date: value })}
                      disabled={disabled || entry.currently_active}
                      error={errors[`${prefix}.end_date`]}
                      hint="YYYY-MM"
                    />
                    <CheckboxField
                      id={`lead-${index}-active`}
                      label="Currently active"
                      checked={entry.currently_active}
                      disabled={disabled}
                      onChange={(checked) =>
                        leadership.patch(
                          index,
                          checked
                            ? { currently_active: true, end_date: "" }
                            : { currently_active: false },
                          { immediate: true },
                        )
                      }
                      hint="Clears the end date while enabled."
                    />
                    <div className="builder-field--span-2 builder-stack">
                      <BulletListEditor
                        idPrefix={`lead-${index}-description`}
                        label="Description"
                        bullets={entry.description}
                        onChange={(items, options) =>
                          leadership.patch(index, { description: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.description`}
                        disabled={disabled}
                      />
                      <BulletListEditor
                        idPrefix={`lead-${index}-contributions`}
                        label="Contributions"
                        bullets={entry.contributions}
                        onChange={(items, options) =>
                          leadership.patch(index, { contributions: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.contributions`}
                        disabled={disabled}
                      />
                      <BulletListEditor
                        idPrefix={`lead-${index}-achievements`}
                        label="Achievements"
                        bullets={entry.achievements}
                        onChange={(items, options) =>
                          leadership.patch(index, { achievements: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.achievements`}
                        disabled={disabled}
                      />
                    </div>
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="publications-section"
        title="Publications"
        description="Papers, articles, book chapters and patents. Use a DOI or a full URL."
        count={content.publications.length}
        addLabel="Add publication"
        onAdd={() => publications.add(createPublicationEntry())}
        addDisabled={disabled}
        emptyText="No publications added yet."
        isEmpty={content.publications.length === 0}
      >
        {content.publications.length > 0 ? (
          <div className="builder-entries">
            {content.publications.map((entry, index) => {
              const prefix = `original_content.publications.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={entry.title.trim() || `Publication ${index + 1}`}
                  subtitle={entry.journal.trim() || undefined}
                  removeLabel={`Remove publication ${index + 1}`}
                  onRemove={() => publications.remove(index)}
                  onMoveUp={() => publications.move(index, -1)}
                  onMoveDown={() => publications.move(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.publications.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`pub-${index}-title`}
                      label="Title"
                      value={entry.title}
                      onChange={(value) => publications.patch(index, { title: value })}
                      maxLength={300}
                      disabled={disabled}
                    />
                    <TextField
                      id={`pub-${index}-authors`}
                      label="Authors"
                      value={entry.authors}
                      onChange={(value) => publications.patch(index, { authors: value })}
                      placeholder="A. Sharma, R. Iyer"
                      maxLength={500}
                      disabled={disabled}
                    />
                    <TextField
                      id={`pub-${index}-journal`}
                      label="Journal / conference"
                      value={entry.journal}
                      onChange={(value) => publications.patch(index, { journal: value })}
                      maxLength={200}
                      disabled={disabled}
                      historyKey="publications.journal"
                      token={token}
                    />
                    <TextField
                      id={`pub-${index}-date`}
                      label="Publication date"
                      type="month"
                      value={entry.publication_date}
                      onChange={(value) => publications.patch(index, { publication_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.publication_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`pub-${index}-doi`}
                      label="DOI or URL"
                      value={entry.doi_url}
                      onChange={(value) => publications.patch(index, { doi_url: value })}
                      placeholder="10.1000/xyz123 or https://…"
                      maxLength={500}
                      disabled={disabled}
                      error={errors[`${prefix}.doi_url`]}
                      className="builder-field--span-2"
                    />
                    <TextAreaField
                      id={`pub-${index}-description`}
                      label="Description"
                      value={entry.description}
                      onChange={(value) => publications.patch(index, { description: value })}
                      maxLength={3000}
                      rows={3}
                      disabled={disabled}
                      className="builder-field--span-2"
                    />
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="volunteer-section"
        title="Volunteer experience"
        description="Community service, NGOs and pro-bono work."
        count={content.volunteer_experience.length}
        addLabel="Add volunteer entry"
        onAdd={() => volunteer.add(createVolunteerEntry())}
        addDisabled={disabled}
        emptyText="No volunteer experience added yet."
        isEmpty={content.volunteer_experience.length === 0}
      >
        {content.volunteer_experience.length > 0 ? (
          <div className="builder-entries">
            {content.volunteer_experience.map((entry, index) => {
              const prefix = `original_content.volunteer_experience.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={
                    entry.role.trim() ||
                    entry.organization.trim() ||
                    `Volunteer entry ${index + 1}`
                  }
                  subtitle={entry.organization.trim() || undefined}
                  removeLabel={`Remove volunteer entry ${index + 1}`}
                  onRemove={() => volunteer.remove(index)}
                  onMoveUp={() => volunteer.move(index, -1)}
                  onMoveDown={() => volunteer.move(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.volunteer_experience.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`vol-${index}-organization`}
                      label="Organization"
                      value={entry.organization}
                      onChange={(value) => volunteer.patch(index, { organization: value })}
                      maxLength={200}
                      disabled={disabled}
                      historyKey="volunteer.organization"
                      token={token}
                    />
                    <TextField
                      id={`vol-${index}-role`}
                      label="Role"
                      value={entry.role}
                      onChange={(value) => volunteer.patch(index, { role: value })}
                      maxLength={150}
                      disabled={disabled}
                      historyKey="volunteer.role"
                      token={token}
                    />
                    <TextField
                      id={`vol-${index}-duration`}
                      label="Duration"
                      value={entry.duration}
                      onChange={(value) => volunteer.patch(index, { duration: value })}
                      placeholder="6 months"
                      maxLength={100}
                      disabled={disabled}
                    />
                    <div className="builder-grid builder-grid--2 builder-grid--tight">
                      <TextField
                        id={`vol-${index}-start`}
                        label="Start date"
                        type="month"
                        value={entry.start_date}
                        onChange={(value) => volunteer.patch(index, { start_date: value })}
                        disabled={disabled}
                        error={errors[`${prefix}.start_date`]}
                        hint="YYYY-MM"
                      />
                      <TextField
                        id={`vol-${index}-end`}
                        label="End date"
                        type="month"
                        value={entry.end_date}
                        onChange={(value) => volunteer.patch(index, { end_date: value })}
                        disabled={disabled}
                        error={errors[`${prefix}.end_date`]}
                        hint="YYYY-MM"
                      />
                    </div>
                    <div className="builder-field--span-2 builder-stack">
                      <BulletListEditor
                        idPrefix={`vol-${index}-description`}
                        label="Description"
                        bullets={entry.description}
                        onChange={(items, options) =>
                          volunteer.patch(index, { description: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.description`}
                        disabled={disabled}
                      />
                      <BulletListEditor
                        idPrefix={`vol-${index}-contributions`}
                        label="Contributions"
                        bullets={entry.contributions}
                        onChange={(items, options) =>
                          volunteer.patch(index, { contributions: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.contributions`}
                        disabled={disabled}
                      />
                    </div>
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="languages-section"
        title="Languages"
        description="Spoken or written languages and your proficiency level."
        count={content.languages.length}
        addLabel="Add language"
        onAdd={() => languages.add(createLanguageEntry())}
        addDisabled={disabled}
        emptyText="No languages added yet."
        isEmpty={content.languages.length === 0}
      >
        {content.languages.length > 0 ? (
          <div className="builder-entries">
            {content.languages.map((entry, index) => (
              <EntryCard
                key={entry.id}
                index={index}
                title={entry.language.trim() || `Language ${index + 1}`}
                subtitle={entry.proficiency.trim() || undefined}
                removeLabel={`Remove language ${index + 1}`}
                onRemove={() => languages.remove(index)}
                onMoveUp={() => languages.move(index, -1)}
                onMoveDown={() => languages.move(index, 1)}
                canMoveUp={index > 0}
                canMoveDown={index < content.languages.length - 1}
              >
                <div className="builder-grid builder-grid--2">
                  <TextField
                    id={`lang-${index}-language`}
                    label="Language"
                    value={entry.language}
                    onChange={(value) => languages.patch(index, { language: value })}
                    placeholder="English"
                    maxLength={100}
                    disabled={disabled}
                    historyKey="languages.language"
                    token={token}
                  />
                  <TextField
                    id={`lang-${index}-proficiency`}
                    label="Proficiency"
                    value={entry.proficiency}
                    onChange={(value) => languages.patch(index, { proficiency: value })}
                    placeholder="Native, Fluent, B2…"
                    maxLength={50}
                    disabled={disabled}
                  />
                </div>
              </EntryCard>
            ))}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="interests-section"
        title="Interests"
        description="Optional. Keep it short and relevant to the role."
        count={content.interests.length}
        addLabel="Add interest"
        onAdd={() => interests.add(createInterestEntry())}
        addDisabled={disabled}
        emptyText="No interests added yet."
        isEmpty={content.interests.length === 0}
      >
        {content.interests.length > 0 ? (
          <div className="builder-entries">
            {content.interests.map((entry, index) => (
              <EntryCard
                key={entry.id}
                index={index}
                title={entry.name.trim() || `Interest ${index + 1}`}
                removeLabel={`Remove interest ${index + 1}`}
                onRemove={() => interests.remove(index)}
                onMoveUp={() => interests.move(index, -1)}
                onMoveDown={() => interests.move(index, 1)}
                canMoveUp={index > 0}
                canMoveDown={index < content.interests.length - 1}
              >
                <TextField
                  id={`intr-${index}-name`}
                  label="Interest"
                  value={entry.name}
                  onChange={(value) => interests.patch(index, { name: value })}
                  placeholder="Open-source, Chess, Trekking…"
                  maxLength={100}
                  disabled={disabled}
                />
              </EntryCard>
            ))}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="references-section"
        title="References"
        description="Referee details are sensitive. They stay private to your account and are excluded from input suggestions."
        count={content.references.length}
        addLabel="Add reference"
        onAdd={() => references.add(createReferenceEntry())}
        addDisabled={disabled}
        emptyText="No references added yet. Usually optional unless the job asks for them."
        isEmpty={content.references.length === 0}
      >
        {content.references.length > 0 ? (
          <div className="builder-entries">
            {content.references.map((entry, index) => (
              <EntryCard
                key={entry.id}
                index={index}
                title={entry.name.trim() || `Reference ${index + 1}`}
                subtitle={entry.organization.trim() || undefined}
                removeLabel={`Remove reference ${index + 1}`}
                onRemove={() => references.remove(index)}
                onMoveUp={() => references.move(index, -1)}
                onMoveDown={() => references.move(index, 1)}
                canMoveUp={index > 0}
                canMoveDown={index < content.references.length - 1}
              >
                <div className="builder-grid builder-grid--2">
                  <TextField
                    id={`ref-${index}-name`}
                    label="Name"
                    value={entry.name}
                    onChange={(value) => references.patch(index, { name: value })}
                    maxLength={150}
                    disabled={disabled}
                    autoComplete="off"
                  />
                  <TextField
                    id={`ref-${index}-designation`}
                    label="Designation"
                    value={entry.designation}
                    onChange={(value) => references.patch(index, { designation: value })}
                    maxLength={150}
                    disabled={disabled}
                    autoComplete="off"
                  />
                  <TextField
                    id={`ref-${index}-organization`}
                    label="Organization"
                    value={entry.organization}
                    onChange={(value) => references.patch(index, { organization: value })}
                    maxLength={200}
                    disabled={disabled}
                    autoComplete="off"
                  />
                  <TextAreaField
                    id={`ref-${index}-contact`}
                    label="Contact details"
                    value={entry.contact_details}
                    onChange={(value) => references.patch(index, { contact_details: value })}
                    maxLength={300}
                    rows={2}
                    disabled={disabled}
                    hint="Kept private and never suggested in other fields."
                  />
                </div>
              </EntryCard>
            ))}
          </div>
        ) : null}
      </Subsection>

      <CustomSectionsEditor
        draft={draft}
        errors={errors}
        update={update}
        token={token}
        disabled={disabled}
      />
    </div>
  )
}

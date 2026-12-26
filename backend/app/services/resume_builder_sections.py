from __future__ import annotations

from app.domain.errors import ValidationRequestError
from app.schemas.resume_builder_schema import (
    COMBINABLE_SECTION_IDS,
    DEFAULT_SECTION_ORDER,
    CombinedSection,
    EntryRef,
    OriginalContent,
    SectionConfiguration,
)

BUILT_IN_SECTION_IDS = frozenset(DEFAULT_SECTION_ORDER)

SECTION_CONTENT_ATTRS: dict[str, str] = {
    "education": "education",
    "experience": "experience",
    "internships": "internships",
    "projects": "projects",
    "certifications": "certifications",
    "achievements": "achievements",
    "leadership": "leadership",
    "publications": "publications",
    "volunteer": "volunteer_experience",
    "languages": "languages",
    "interests": "interests",
    "references": "references",
}


def _validation_error(message: str, fields: dict[str, str]) -> ValidationRequestError:
    return ValidationRequestError(message, details={"fields": fields})


def section_entry_ids(content: OriginalContent, section_id: str) -> list[str]:
    """Return entry ids for an entry-based section, in their stored order."""
    if section_id in SECTION_CONTENT_ATTRS:
        attr = SECTION_CONTENT_ATTRS[section_id]
        entries = getattr(content, attr)
        return [entry.id for entry in entries]
    if section_id.startswith("custom_"):
        for custom in content.custom_sections:
            if custom.id == section_id:
                return [entry.id for entry in custom.entries]
    return []


def known_section_ids(content: OriginalContent) -> set[str]:
    """Every built-in section id plus the resume's custom section ids."""
    return set(BUILT_IN_SECTION_IDS) | {section.id for section in content.custom_sections}


def combinable_section_ids(content: OriginalContent) -> set[str]:
    """Section ids whose entries can be merged into a combined section."""
    return set(COMBINABLE_SECTION_IDS) | {section.id for section in content.custom_sections}


def normalize_section_configuration(
    config: SectionConfiguration, content: OriginalContent
) -> SectionConfiguration:
    """Validate section references and normalize ordering and combined entries.

    Raises ValidationRequestError with field-specific details when the
    configuration references unknown sections, duplicates membership, or
    points at entries that no longer exist.
    """
    fields: dict[str, str] = {}
    known = known_section_ids(content)
    combinable = combinable_section_ids(content)

    # Section order: reject unknown ids, then append any sections missing from the
    # order so new custom sections are never silently left out.
    order: list[str] = []
    for index, section_id in enumerate(config.section_order):
        if section_id not in known:
            fields[f"section_configuration.section_order.{index}"] = (
                f"Unknown section identifier: {section_id}."
            )
        elif section_id not in order:
            order.append(section_id)
    if not order:
        order = list(DEFAULT_SECTION_ORDER)
    for section_id in DEFAULT_SECTION_ORDER:
        if section_id in known and section_id not in order:
            order.append(section_id)
    for custom in content.custom_sections:
        if custom.id not in order:
            order.append(custom.id)

    # Custom headings can only target existing sections.
    for section_id in config.custom_headings:
        if section_id not in known:
            fields[f"section_configuration.custom_headings.{section_id}"] = (
                f"Headings cannot be set for an unknown section: {section_id}."
            )

    # Combined sections: unique membership, combinable targets, valid entry refs.
    normalized_combos: list[CombinedSection] = []
    owner: dict[str, str] = {}
    for combo_index, combo in enumerate(config.combined_sections):
        prefix = f"section_configuration.combined_sections.{combo_index}"
        member_errors = False
        for section_index, section_id in enumerate(combo.section_ids):
            if section_id not in known:
                fields[f"{prefix}.section_ids.{section_index}"] = (
                    f"Unknown section identifier: {section_id}."
                )
                member_errors = True
            elif section_id not in combinable:
                fields[f"{prefix}.section_ids.{section_index}"] = (
                    f"The {section_id} section cannot be combined."
                )
                member_errors = True
            elif section_id in owner and owner[section_id] != combo.id:
                fields[f"{prefix}.section_ids.{section_index}"] = (
                    f"The {section_id} section is already part of another combined section."
                )
                member_errors = True
            else:
                owner[section_id] = combo.id
        if member_errors:
            continue

        valid_entries: dict[str, list[str]] = {
            section_id: section_entry_ids(content, section_id) for section_id in combo.section_ids
        }
        ordered_refs: list[EntryRef] = []
        seen_refs: set[tuple[str, str]] = set()
        for ref_index, ref in enumerate(combo.entry_order):
            ref_prefix = f"{prefix}.entry_order.{ref_index}"
            if ref.section_id not in valid_entries:
                fields[ref_prefix] = (
                    f"Entry references a section that is not part of this combination: {ref.section_id}."
                )
                continue
            if ref.entry_id not in valid_entries[ref.section_id]:
                fields[ref_prefix] = (
                    f"Entry {ref.entry_id} no longer exists in section {ref.section_id}."
                )
                continue
            key = (ref.section_id, ref.entry_id)
            if key not in seen_refs:
                seen_refs.add(key)
                ordered_refs.append(ref)
        # Entries added later are appended so no entry is lost from the view.
        for section_id, entry_ids in valid_entries.items():
            for entry_id in entry_ids:
                if (section_id, entry_id) not in seen_refs:
                    seen_refs.add((section_id, entry_id))
                    ordered_refs.append(EntryRef(section_id=section_id, entry_id=entry_id))
        normalized_combos.append(
            CombinedSection(
                id=combo.id,
                heading=combo.heading,
                section_ids=list(combo.section_ids),
                entry_order=ordered_refs,
            )
        )

    combo_ids = {combo.id for combo in config.combined_sections}
    allowed_hidden = known | combo_ids
    hidden: list[str] = []
    for index, section_id in enumerate(config.hidden_sections):
        if section_id not in allowed_hidden:
            fields[f"section_configuration.hidden_sections.{index}"] = (
                f"Unknown section identifier: {section_id}."
            )
        elif section_id not in hidden:
            hidden.append(section_id)

    if fields:
        raise _validation_error("Check the resume sections and try again.", fields)

    return SectionConfiguration(
        section_order=order,
        hidden_sections=hidden,
        custom_headings=dict(config.custom_headings),
        combined_sections=normalized_combos,
    )


def validate_ready_for_generation(content: OriginalContent) -> None:
    """Enforce the minimum information required for a usable resume."""
    fields: dict[str, str] = {}
    personal = content.personal_info
    if not personal.full_name:
        fields["original_content.personal_info.full_name"] = (
            "Full name is required before marking the resume ready."
        )
    if not personal.email and not personal.phone:
        fields["original_content.personal_info.email"] = (
            "Add an email address or phone number before marking the resume ready."
        )
    if fields:
        raise _validation_error(
            "Complete the required information before marking the resume ready.", fields
        )

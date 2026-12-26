from __future__ import annotations

import logging
import uuid

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.base import as_utc, utcnow
from app.database.models.resume_builder import UserInputHistory
from app.database.repositories.resume_builder_repository import ResumeBuilderRepository
from app.domain.errors import ValidationRequestError
from app.domain.resume_builder_errors import (
    InputHistoryNotFoundError,
    ResumePersistenceError,
)
from app.schemas.resume_builder_schema import (
    InputHistoryCreateRequest,
    InputHistoryListResponse,
    InputHistorySuggestion,
    OriginalContent,
    ResumePreferences,
)

logger = logging.getLogger(__name__)

MAX_SUGGESTIONS = 5
MAX_VALUES_PER_FIELD = 50
MAX_VALUE_LENGTH = 500

# Field-specific allowlist. Sensitive fields (email, phone, URLs, references
# contact details) are deliberately absent so suggestions never expose them.
ELIGIBLE_INPUT_FIELDS = frozenset(
    {
        "preferences.target_role",
        "preferences.target_company",
        "preferences.target_industry",
        "personal_info.professional_title",
        "personal_info.location",
        "education.institution",
        "education.degree",
        "education.specialization",
        "education.location",
        "experience.company",
        "experience.job_title",
        "experience.employment_type",
        "experience.location",
        "internships.organization",
        "internships.role",
        "projects.technologies",
        "certifications.organization",
        "achievements.organization",
        "leadership.organization",
        "leadership.position",
        "publications.journal",
        "volunteer.organization",
        "volunteer.role",
        "languages.language",
        "custom_sections.organization",
    }
)


def validate_field_key(field_key: str) -> str:
    if field_key not in ELIGIBLE_INPUT_FIELDS:
        raise ValidationRequestError(
            "Suggestions are not available for this field.",
            details={"fields": {"field_key": "This field does not support input suggestions."}},
        )
    return field_key


def _to_suggestion(item: UserInputHistory) -> InputHistorySuggestion:
    return InputHistorySuggestion(
        id=item.id,
        field_key=item.field_key,
        value=item.value,
        usage_count=item.usage_count,
        last_used_at=as_utc(item.last_used_at),
    )


def extract_resume_history_values(
    *, content: OriginalContent, preferences: ResumePreferences
) -> list[tuple[str, str]]:
    """Collect eligible field values from saved resume content."""
    pairs: list[tuple[str, str]] = [
        ("preferences.target_role", preferences.target_role),
        ("preferences.target_company", preferences.target_company),
        ("preferences.target_industry", preferences.target_industry),
        ("personal_info.professional_title", content.personal_info.professional_title),
        ("personal_info.location", content.personal_info.location),
    ]
    for education in content.education:
        pairs.extend(
            [
                ("education.institution", education.institution),
                ("education.degree", education.degree),
                ("education.specialization", education.specialization),
                ("education.location", education.location),
            ]
        )
    for experience in content.experience:
        pairs.extend(
            [
                ("experience.company", experience.company),
                ("experience.job_title", experience.job_title),
                ("experience.employment_type", experience.employment_type),
                ("experience.location", experience.location),
            ]
        )
    for internship in content.internships:
        pairs.extend(
            [
                ("internships.organization", internship.organization),
                ("internships.role", internship.role),
            ]
        )
    for project in content.projects:
        pairs.extend(("projects.technologies", tech) for tech in project.technologies)
    for certification in content.certifications:
        pairs.append(("certifications.organization", certification.organization))
    for achievement in content.achievements:
        pairs.append(("achievements.organization", achievement.organization))
    for leadership in content.leadership:
        pairs.extend(
            [
                ("leadership.organization", leadership.organization),
                ("leadership.position", leadership.position),
            ]
        )
    for publication in content.publications:
        pairs.append(("publications.journal", publication.journal))
    for volunteer in content.volunteer_experience:
        pairs.extend(
            [
                ("volunteer.organization", volunteer.organization),
                ("volunteer.role", volunteer.role),
            ]
        )
    for language in content.languages:
        pairs.append(("languages.language", language.language))
    for section in content.custom_sections:
        for entry in section.entries:
            pairs.append(("custom_sections.organization", entry.organization))
    return pairs


def record_values(session: Session, *, user_id: str, values: list[tuple[str, str]]) -> None:
    """Upsert history values for one user in a single transaction."""
    counts: dict[tuple[str, str], int] = {}
    for field_key, raw_value in values:
        if field_key not in ELIGIBLE_INPUT_FIELDS:
            continue
        value = raw_value.strip()
        if not value or len(value) > MAX_VALUE_LENGTH:
            continue
        key = (field_key, value)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return
    repo = ResumeBuilderRepository(session)
    now = utcnow()
    try:
        for (field_key, value), count in counts.items():
            existing = repo.get_history_by_value(user_id=user_id, field_key=field_key, value=value)
            if existing is not None:
                existing.usage_count += count
                existing.last_used_at = now
                existing.updated_at = now
            else:
                repo.add_history(
                    UserInputHistory(
                        id=str(uuid.uuid4()),
                        user_id=user_id,
                        field_key=field_key,
                        value=value,
                        usage_count=count,
                        last_used_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
        repo.flush()
        for field_key in {key[0] for key in counts}:
            repo.prune_history(user_id=user_id, field_key=field_key, keep=MAX_VALUES_PER_FIELD)
        repo.commit()
    except SQLAlchemyError:
        repo.rollback()
        raise


def record_from_saved_resume(
    session: Session,
    *,
    user_id: str,
    content: OriginalContent,
    preferences: ResumePreferences,
) -> None:
    """Best-effort history recording after a resume save; never fails the save."""
    pairs = extract_resume_history_values(content=content, preferences=preferences)
    try:
        record_values(session, user_id=user_id, values=pairs)
    except SQLAlchemyError:
        session.rollback()
        logger.warning("resume_builder.input_history_record_failed user_id=%s", user_id)


def list_suggestions(session: Session, *, user_id: str, field_key: str) -> InputHistoryListResponse:
    validate_field_key(field_key)
    repo = ResumeBuilderRepository(session)
    items = repo.list_history(user_id=user_id, field_key=field_key, limit=MAX_SUGGESTIONS)
    return InputHistoryListResponse(
        field_key=field_key, suggestions=[_to_suggestion(item) for item in items]
    )


def save_suggestion(
    session: Session, *, user_id: str, payload: InputHistoryCreateRequest
) -> InputHistorySuggestion:
    field_key = validate_field_key(payload.field_key)
    value = payload.value.strip()
    if not value:
        raise ValidationRequestError(
            "Enter a value to save this suggestion.",
            details={"fields": {"value": "Value cannot be empty."}},
        )
    repo = ResumeBuilderRepository(session)
    now = utcnow()
    try:
        existing = repo.get_history_by_value(user_id=user_id, field_key=field_key, value=value)
        if existing is not None:
            existing.usage_count += 1
            existing.last_used_at = now
            existing.updated_at = now
            item = existing
        else:
            item = UserInputHistory(
                id=str(uuid.uuid4()),
                user_id=user_id,
                field_key=field_key,
                value=value,
                usage_count=1,
                last_used_at=now,
                created_at=now,
                updated_at=now,
            )
            repo.add_history(item)
        repo.flush()
        repo.prune_history(user_id=user_id, field_key=field_key, keep=MAX_VALUES_PER_FIELD)
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.input_history_save_failed user_id=%s", user_id)
        raise ResumePersistenceError(
            "The input suggestion could not be saved. Please try again."
        ) from exc
    return _to_suggestion(item)


def delete_suggestion(session: Session, *, user_id: str, history_id: str) -> None:
    repo = ResumeBuilderRepository(session)
    item = repo.get_history_by_id_for_user(history_id=history_id, user_id=user_id)
    if item is None:
        raise InputHistoryNotFoundError()
    try:
        repo.delete_history(item)
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.input_history_delete_failed user_id=%s", user_id)
        raise ResumePersistenceError(
            "The input suggestion could not be deleted. Please try again."
        ) from exc

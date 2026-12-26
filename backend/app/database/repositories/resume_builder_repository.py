from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.database.models.resume_builder import (
    Resume,
    ResumeData,
    ResumeVersion,
    UserInputHistory,
)


@dataclass(slots=True)
class ResumeListRow:
    resume: Resume
    revision_number: int
    version_number: int | None


class ResumeBuilderRepository:
    """All database access for the resume builder tables lives here."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # ---- resumes -------------------------------------------------------
    def get_resume_for_user(self, resume_id: str, user_id: str) -> Resume | None:
        return self._session.scalars(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
        ).first()

    def list_resumes_for_user(
        self, *, user_id: str, include_archived: bool, limit: int, offset: int
    ) -> tuple[list[ResumeListRow], int]:
        conditions = [Resume.user_id == user_id]
        if not include_archived:
            conditions.append(Resume.status != "archived")
        total = self._session.scalar(select(func.count()).select_from(Resume).where(*conditions))
        rows = self._session.execute(
            select(Resume, ResumeData.revision_number, ResumeVersion.version_number)
            .outerjoin(ResumeData, ResumeData.resume_id == Resume.id)
            .outerjoin(ResumeVersion, ResumeVersion.id == Resume.current_version_id)
            .where(*conditions)
            .order_by(Resume.updated_at.desc(), Resume.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        items = [
            ResumeListRow(
                resume=row[0],
                revision_number=int(row[1] or 1),
                version_number=int(row[2]) if row[2] is not None else None,
            )
            for row in rows
        ]
        return items, int(total or 0)

    def add_resume(self, resume: Resume) -> None:
        self._session.add(resume)

    def delete_resume(self, resume: Resume) -> None:
        self._session.delete(resume)

    # ---- resume data ---------------------------------------------------
    def get_data(self, resume_id: str) -> ResumeData | None:
        return self._session.scalars(
            select(ResumeData).where(ResumeData.resume_id == resume_id)
        ).first()

    def add_data(self, data: ResumeData) -> None:
        self._session.add(data)

    def update_data_if_revision(
        self, *, data_id: str, expected_revision: int, values: dict[str, Any]
    ) -> int:
        """Atomically update the data row only when its revision still matches."""
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(ResumeData)
                .where(
                    ResumeData.id == data_id,
                    ResumeData.revision_number == expected_revision,
                )
                .values(**values)
                .execution_options(synchronize_session=False)
            ),
        )
        return int(result.rowcount or 0)

    def get_revision_number(self, resume_id: str) -> int | None:
        """Read the stored revision directly, bypassing the identity map."""
        value = self._session.scalar(
            select(ResumeData.revision_number).where(ResumeData.resume_id == resume_id)
        )
        return int(value) if value is not None else None

    # ---- versions ------------------------------------------------------
    def add_version(self, version: ResumeVersion) -> None:
        self._session.add(version)

    def next_version_number(self, resume_id: str) -> int:
        current = self._session.scalar(
            select(func.max(ResumeVersion.version_number)).where(
                ResumeVersion.resume_id == resume_id
            )
        )
        return int(current or 0) + 1

    def get_version(self, *, resume_id: str, version_id: str) -> ResumeVersion | None:
        return self._session.scalars(
            select(ResumeVersion).where(
                ResumeVersion.resume_id == resume_id,
                ResumeVersion.id == version_id,
            )
        ).first()

    def get_version_by_id(self, version_id: str | None) -> ResumeVersion | None:
        if not version_id:
            return None
        return self._session.get(ResumeVersion, version_id)

    def get_latest_version(self, resume_id: str) -> ResumeVersion | None:
        return self._session.scalars(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.desc())
            .limit(1)
        ).first()

    def list_versions(
        self, *, resume_id: str, limit: int, offset: int
    ) -> tuple[list[ResumeVersion], int]:
        total = self._session.scalar(
            select(func.count())
            .select_from(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
        )
        versions = self._session.scalars(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(versions), int(total or 0)

    # ---- input history -------------------------------------------------
    def get_history_by_value(
        self, *, user_id: str, field_key: str, value: str
    ) -> UserInputHistory | None:
        return self._session.scalars(
            select(UserInputHistory).where(
                UserInputHistory.user_id == user_id,
                UserInputHistory.field_key == field_key,
                UserInputHistory.value == value,
            )
        ).first()

    def get_history_by_id_for_user(
        self, *, history_id: str, user_id: str
    ) -> UserInputHistory | None:
        return self._session.scalars(
            select(UserInputHistory).where(
                UserInputHistory.id == history_id,
                UserInputHistory.user_id == user_id,
            )
        ).first()

    def list_history(self, *, user_id: str, field_key: str, limit: int) -> list[UserInputHistory]:
        return list(
            self._session.scalars(
                select(UserInputHistory)
                .where(
                    UserInputHistory.user_id == user_id,
                    UserInputHistory.field_key == field_key,
                )
                .order_by(UserInputHistory.last_used_at.desc(), UserInputHistory.id.desc())
                .limit(limit)
            ).all()
        )

    def add_history(self, item: UserInputHistory) -> None:
        self._session.add(item)

    def delete_history(self, item: UserInputHistory) -> None:
        self._session.delete(item)

    def prune_history(self, *, user_id: str, field_key: str, keep: int) -> None:
        stale_ids = list(
            self._session.scalars(
                select(UserInputHistory.id)
                .where(
                    UserInputHistory.user_id == user_id,
                    UserInputHistory.field_key == field_key,
                )
                .order_by(UserInputHistory.last_used_at.desc(), UserInputHistory.id.desc())
                .offset(keep)
            ).all()
        )
        if stale_ids:
            self._session.execute(
                delete(UserInputHistory).where(UserInputHistory.id.in_(stale_ids))
            )

    # ---- transaction helpers ------------------------------------------
    def flush(self) -> None:
        self._session.flush()

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

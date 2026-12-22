from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models.resume_document import ResumeDocument
from app.domain.resume_status import ProcessingStatus


class ResumeRepository:
    """All database access for ``resume_documents`` lives here.

    Methods intentionally let SQLAlchemy errors propagate so the service layer can
    log them with request context and translate them into safe API errors.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, document_id: str) -> ResumeDocument | None:
        """Return one document by id, or None."""
        return self._session.get(ResumeDocument, document_id)

    def find_completed_by_checksum(self, *, user_id: str, checksum: str) -> ResumeDocument | None:
        """Return the newest completed document for a user with this checksum."""
        return self._session.scalars(
            select(ResumeDocument)
            .where(
                ResumeDocument.user_id == user_id,
                ResumeDocument.checksum == checksum,
                ResumeDocument.processing_status == ProcessingStatus.COMPLETED.value,
            )
            .order_by(ResumeDocument.created_at.desc())
            .limit(1)
        ).first()

    def list_for_user(
        self, *, user_id: str, limit: int, offset: int
    ) -> tuple[list[ResumeDocument], int]:
        """Return one page of a user's documents (newest first) and the total count."""
        total = self._session.scalar(
            select(func.count())
            .select_from(ResumeDocument)
            .where(ResumeDocument.user_id == user_id)
        )
        documents = self._session.scalars(
            select(ResumeDocument)
            .where(ResumeDocument.user_id == user_id)
            .order_by(ResumeDocument.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(documents), int(total or 0)

    def list_expired_guests(self, cutoff: datetime) -> list[ResumeDocument]:
        """Return guest documents whose expiry is before cutoff."""
        return list(
            self._session.scalars(
                select(ResumeDocument).where(
                    ResumeDocument.user_id.is_(None),
                    ResumeDocument.expires_at.is_not(None),
                    ResumeDocument.expires_at < cutoff,
                )
            ).all()
        )

    def add(self, document: ResumeDocument) -> None:
        """Insert a document and commit the transaction."""
        self._session.add(document)
        self._session.commit()

    def commit(self) -> None:
        """Commit pending changes."""
        self._session.commit()

    def rollback(self) -> None:
        """Roll back the current transaction."""
        self._session.rollback()

    def delete(self, documents: Sequence[ResumeDocument]) -> None:
        """Delete documents and commit the transaction."""
        for document in documents:
            self._session.delete(document)
        self._session.commit()

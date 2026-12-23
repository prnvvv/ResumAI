from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models.resume_analysis import ResumeAnalysis


class ResumeAnalysisRepository:
    """All database access for ``resume_analyses`` lives here."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, analysis_id: str) -> ResumeAnalysis | None:
        return self._session.get(ResumeAnalysis, analysis_id)

    def find_cached(self, *, document_id: str, input_hash: str) -> ResumeAnalysis | None:
        """Return the newest complete (non-degraded) evaluation for the exact same inputs."""
        return self._session.scalars(
            select(ResumeAnalysis)
            .where(
                ResumeAnalysis.document_id == document_id,
                ResumeAnalysis.input_hash == input_hash,
                ResumeAnalysis.cacheable.is_(True),
            )
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(1)
        ).first()

    def latest_for_document(self, document_id: str) -> ResumeAnalysis | None:
        return self._session.scalars(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.document_id == document_id)
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(1)
        ).first()

    def list_for_document(
        self, *, document_id: str, limit: int, offset: int
    ) -> tuple[list[ResumeAnalysis], int]:
        total = self._session.scalar(
            select(func.count())
            .select_from(ResumeAnalysis)
            .where(ResumeAnalysis.document_id == document_id)
        )
        items = self._session.scalars(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.document_id == document_id)
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(items), int(total or 0)

    def add(self, analysis: ResumeAnalysis) -> None:
        self._session.add(analysis)
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

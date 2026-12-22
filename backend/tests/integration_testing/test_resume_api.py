from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models.resume_document import ResumeDocument
from app.database.session import get_db, get_session_factory
from app.domain.errors import StorageError
from app.parsers import parser_factory
from app.parsers.base import ParsedDocument
from app.services import resume_service as ingestion_service
from tests.conftest import (
    authenticate,
    make_empty_docx,
    make_macro_docx,
    make_malformed_docx,
    make_pdf,
    make_plain_zip,
    make_resume_docx,
    make_resume_pdf,
    upload_resume,
)


def _db() -> Session:
    return get_session_factory()()


def test_guest_pdf_upload_completes_with_extraction_and_job_context(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_resume_pdf(),
        data={
            "job_description": "Backend engineer role",
            "target_role": "Software Development Engineer",
            "company_name": "Google",
            "experience_level": "entry-level",
            "additional_context": "Interested in backend development",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["progress_stage"] == "completed"
    assert body["file"]["filename"] == "resume.pdf"
    assert body["file"]["format"] == "pdf"
    assert body["file"]["page_count"] == 1
    assert len(body["file"]["checksum"]) == 64
    assert "raw_text" in body["extraction"]
    assert "ADA LOVELACE" in body["extraction"]["raw_text"]
    assert any(section["heading"] == "Experience" for section in body["extraction"]["sections"])
    assert body["job_context"]["company_name"] == "Google"
    assert body["job_context"]["target_role"] == "Software Development Engineer"
    assert body["metadata"]["warnings"] == []
    assert body["metadata"]["extraction_method"] == "pymupdf"
    assert isinstance(body["metadata"]["processing_time_ms"], int)
    assert body["guest_access_token"]
    assert "storage_path" not in body
    assert body["deduplicated"] is False


def test_guest_upload_without_job_context_succeeds(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_resume_docx(),
        filename="resume.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["file"]["format"] == "docx"
    assert body["file"]["page_count"] is None
    assert body["job_context"] == {
        "job_description": None,
        "target_role": None,
        "company_name": None,
        "experience_level": None,
        "additional_context": None,
    }
    assert len(body["extraction"]["tables"]) == 1
    assert any(section["heading"] == "Experience" for section in body["extraction"]["sections"])


def test_uploaded_pdf_is_stored_privately_and_served_by_preview(
    client: TestClient, settings: Settings
) -> None:
    pdf = make_resume_pdf()
    upload = upload_resume(client, content=pdf)
    body = upload.json()
    token = body["guest_access_token"]
    document_id = body["document_id"]

    stored_files = list(Path(settings.storage_dir).rglob("*"))
    assert any(path.is_file() for path in stored_files)
    assert "storage_path" not in body

    preview = client.get(f"/api/v1/resumes/{document_id}/preview", headers={"X-Guest-Token": token})
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("application/pdf")
    assert "inline" in preview.headers["content-disposition"]
    assert preview.headers["x-content-type-options"] == "nosniff"
    assert preview.content == pdf

    denied = client.get(f"/api/v1/resumes/{document_id}/preview")
    assert denied.status_code == 404
    assert denied.json()["error"]["code"] == "not_found"


def test_status_and_parsed_retrieval_require_guest_token(client: TestClient) -> None:
    upload = upload_resume(client, content=make_resume_pdf())
    body = upload.json()
    token = body["guest_access_token"]
    document_id = body["document_id"]

    status_response = client.get(
        f"/api/v1/resumes/{document_id}/status", headers={"X-Guest-Token": token}
    )
    assert status_response.status_code == 200
    status_body = status_response.json()
    assert status_body["document_id"] == document_id
    assert status_body["status"] == "completed"
    assert status_body["progress_stage"] == "completed"
    assert status_body["error"] is None

    parsed = client.get(f"/api/v1/resumes/{document_id}", headers={"X-Guest-Token": token})
    assert parsed.status_code == 200
    assert parsed.json()["document_id"] == document_id
    assert parsed.json()["extraction"]["raw_text"] == body["extraction"]["raw_text"]

    assert client.get(f"/api/v1/resumes/{document_id}/status").status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}").status_code == 404
    assert (
        client.get(
            f"/api/v1/resumes/{document_id}", headers={"X-Guest-Token": "wrong-token"}
        ).status_code
        == 404
    )


def test_guest_delete_removes_record_and_stored_file(
    client: TestClient, settings: Settings
) -> None:
    upload = upload_resume(client, content=make_resume_pdf())
    body = upload.json()
    document_id = body["document_id"]
    token = body["guest_access_token"]

    deleted = client.delete(f"/api/v1/resumes/{document_id}", headers={"X-Guest-Token": token})
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/resumes/{document_id}", headers={"X-Guest-Token": token}).status_code
        == 404
    )
    assert not any(path.is_file() for path in Path(settings.storage_dir).rglob("*"))


def test_guest_list_is_unauthorized(client: TestClient) -> None:
    response = client.get("/api/v1/resumes")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_authenticated_upload_and_history_listing(app, client: TestClient) -> None:  # type: ignore[no-untyped-def]
    authenticate(app, "user-a")
    upload = upload_resume(
        client, content=make_resume_pdf(), data={"target_role": "SDE", "company_name": "Google"}
    )
    assert upload.status_code == 201
    body = upload.json()
    assert body["guest_access_token"] is None
    document_id = body["document_id"]

    listed = client.get("/api/v1/resumes")
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert listed.json()["total"] == 1
    assert items[0]["document_id"] == document_id
    assert items[0]["filename"] == "resume.pdf"
    assert items[0]["format"] == "pdf"
    assert items[0]["target_role"] == "SDE"
    assert items[0]["company_name"] == "Google"

    # Owner can access status/parsed/preview without guest token.
    assert client.get(f"/api/v1/resumes/{document_id}/status").status_code == 200
    assert client.get(f"/api/v1/resumes/{document_id}").status_code == 200
    assert client.get(f"/api/v1/resumes/{document_id}/preview").status_code == 200

    # Another authenticated user cannot see or access the document.
    authenticate(app, "user-b")
    assert client.get("/api/v1/resumes").json()["total"] == 0
    assert client.get(f"/api/v1/resumes/{document_id}").status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}/status").status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}/preview").status_code == 404
    assert client.delete(f"/api/v1/resumes/{document_id}").status_code == 404

    # A guest also cannot read an authenticated user's private document.
    authenticate(app, None)
    assert client.get(f"/api/v1/resumes/{document_id}").status_code == 404

    # Owner deletes successfully.
    authenticate(app, "user-a")
    assert client.delete(f"/api/v1/resumes/{document_id}").status_code == 204
    assert client.get("/api/v1/resumes").json()["total"] == 0


def test_duplicate_upload_for_same_user_is_deduplicated(app, client: TestClient) -> None:  # type: ignore[no-untyped-def]
    authenticate(app, "user-a")
    pdf = make_resume_pdf()
    first = upload_resume(client, content=pdf)
    second = upload_resume(client, content=pdf)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["document_id"] == first.json()["document_id"]
    assert second.json()["deduplicated"] is True
    assert first.json()["deduplicated"] is False
    assert client.get("/api/v1/resumes").json()["total"] == 1


def test_guests_do_not_get_deduped_history(client: TestClient) -> None:
    pdf = make_resume_pdf()
    first = upload_resume(client, content=pdf)
    second = upload_resume(client, content=pdf)
    assert first.json()["document_id"] != second.json()["document_id"]
    assert second.json()["deduplicated"] is False


def test_unsupported_extension_returns_error_envelope(client: TestClient) -> None:
    response = upload_resume(
        client, content=b"hello world", filename="resume.txt", content_type="text/plain"
    )
    assert response.status_code == 415
    body = response.json()
    assert body["error"]["code"] == "unsupported_extension"
    assert "PDF or DOCX" in body["error"]["message"]


def test_legacy_doc_returns_clear_error(client: TestClient) -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 128
    response = upload_resume(
        client, content=ole, filename="resume.doc", content_type="application/msword"
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "legacy_doc_unsupported"


def test_archive_disguised_as_docx_rejected(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_plain_zip(),
        filename="resume.docx",
        content_type="application/octet-stream",
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "archive_not_allowed"


def test_macro_enabled_docx_rejected(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_macro_docx(),
        filename="resume.docx",
        content_type="application/octet-stream",
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "macro_enabled_document"


def test_empty_file_rejected(client: TestClient) -> None:
    response = upload_resume(client, content=b"")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "empty_file"


def test_wrong_file_signature_rejected(client: TestClient) -> None:
    response = upload_resume(
        client, content=b"not a pdf", filename="resume.pdf", content_type="application/pdf"
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "invalid_file_signature"


def test_oversized_file_rejected(client: TestClient, settings: Settings) -> None:
    settings.max_upload_bytes = 120
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_corrupted_pdf_returns_parse_error_and_persists_nothing(
    client: TestClient, settings: Settings
) -> None:
    # Structural validation rejects garbage bytes before any row or file is created.
    response = upload_resume(
        client,
        content=b"%PDF-1.7\nthis is not a valid pdf body at all",
        filename="resume.pdf",
        content_type="application/pdf",
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "corrupted_document"
    session = _db()
    try:
        assert session.query(ResumeDocument).count() == 0
    finally:
        session.close()
    assert not any(path.is_file() for path in Path(settings.storage_dir).rglob("*"))


def test_malformed_docx_returns_parse_error(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_malformed_docx(),
        filename="resume.docx",
        content_type="application/octet-stream",
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "corrupted_document"


def test_password_protected_pdf_returns_parse_error(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_pdf([["ADA LOVELACE", "SECRET"]], encrypt_password="secret"),
        filename="resume.pdf",
        content_type="application/pdf",
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "pdf_password_protected"


def test_scanned_pdf_completes_with_warning(client: TestClient) -> None:
    response = upload_resume(client, content=make_pdf([[]]))
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "completed"
    assert "scanned_pdf_no_extractable_text" in body["metadata"]["warnings"]
    assert body["extraction"]["raw_text"] == ""


def test_empty_docx_completes_with_warning(client: TestClient) -> None:
    response = upload_resume(
        client,
        content=make_empty_docx(),
        filename="resume.docx",
        content_type="application/octet-stream",
    )
    assert response.status_code == 201
    body = response.json()
    assert "empty_document" in body["metadata"]["warnings"]
    assert body["extraction"]["raw_text"] == ""


def test_job_context_field_length_validation(client: TestClient) -> None:
    response = upload_resume(client, content=make_resume_pdf(), data={"company_name": "x" * 201})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_storage_failure_returns_503_and_cleans_up(
    app, client: TestClient, settings: Settings, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    class FailingStorage:
        def save(self, storage_path: str, source_path: Path) -> None:
            raise StorageError()

        def delete(self, storage_path: str) -> bool:
            return True

    monkeypatch.setattr(ingestion_service, "get_storage", lambda _settings: FailingStorage())
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_error"
    session = _db()
    try:
        documents = session.query(ResumeDocument).all()
        assert len(documents) == 1
        assert documents[0].processing_status == "failed"
        assert documents[0].error_code == "storage_error"
    finally:
        session.close()


def test_database_failure_returns_503_and_leaves_no_orphan_file(
    app, client: TestClient, settings: Settings
) -> None:  # type: ignore[no-untyped-def]
    session = _db()

    def failing_commit() -> None:
        from sqlalchemy.exc import OperationalError

        raise OperationalError("INSERT", {}, Exception("database down"))

    monkeypatch_commit = failing_commit
    session.commit = monkeypatch_commit  # type: ignore[method-assign]

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_error"
    assert not any(path.is_file() for path in Path(settings.storage_dir).rglob("*"))
    session.close()


def test_parser_timeout_marks_failed_and_cleans_up(
    client: TestClient, settings: Settings, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    class SlowParser:
        format = "pdf"
        extraction_method = "slow-test"

        def parse(self, file_path: Path) -> ParsedDocument:
            time.sleep(0.4)
            return ParsedDocument(
                format="pdf", pages=[], blocks=[], extraction_method="slow-test", page_count=1
            )

    settings.parser_timeout_seconds = 0.05
    monkeypatch.setitem(parser_factory._parsers, "pdf", SlowParser())
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 504
    body = response.json()
    assert body["error"]["code"] == "parser_timeout"
    document_id = body["error"]["details"]["document_id"]
    session = _db()
    try:
        document = session.get(ResumeDocument, document_id)
        assert document is not None
        assert document.processing_status == "failed"
        assert document.error_code == "parser_timeout"
    finally:
        session.close()
    assert not any(path.is_file() for path in Path(settings.storage_dir).rglob("*"))


def test_temporary_upload_directory_is_cleaned(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    created: list[Path] = []
    original = ingestion_service.TemporaryDirectory

    class TrackingTemporaryDirectory:  # type: ignore[no-untyped-def]
        def __init__(self, *args, **kwargs) -> None:
            self._inner = original(*args, **kwargs)

        def __enter__(self) -> str:
            name = self._inner.__enter__()
            created.append(Path(name))
            return name

        def __exit__(self, *args) -> None:  # type: ignore[no-untyped-def]
            self._inner.__exit__(*args)

    monkeypatch.setattr(ingestion_service, "TemporaryDirectory", TrackingTemporaryDirectory)
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 201
    assert created
    assert not created[0].exists()


def test_expired_guest_documents_are_purged_with_files(
    client: TestClient, settings: Settings
) -> None:
    upload = upload_resume(client, content=make_resume_pdf())
    document_id = upload.json()["document_id"]
    session = _db()
    try:
        document = session.get(ResumeDocument, document_id)
        assert document is not None
        document.expires_at = datetime.now(UTC) - timedelta(hours=1)
        session.commit()
        storage = ingestion_service.get_storage(settings)
        removed = ingestion_service.cleanup_expired_guests(session, storage)
        assert removed == 1
        assert session.get(ResumeDocument, document_id) is None
    finally:
        session.close()
    assert not any(path.is_file() for path in Path(settings.storage_dir).rglob("*"))


def test_max_one_file_per_request(client: TestClient) -> None:
    response = client.post(
        "/api/v1/resumes/upload",
        files=[
            ("file", ("a.pdf", make_resume_pdf(), "application/pdf")),
            ("file", ("b.pdf", make_pdf([["Grace Hopper"]]), "application/pdf")),
        ],
    )
    # The endpoint accepts a single UploadFile field; a repeated part resolves to one
    # document instead of ingesting multiple files from one request.
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["file"]["filename"] == "b.pdf"
    session = _db()
    try:
        rows = session.query(ResumeDocument).all()
        assert len(rows) == 1
        assert rows[0].id == body["document_id"]
    finally:
        session.close()


def test_health_endpoints(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_request_id_header_is_returned(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "req-123"})
    assert response.headers["x-request-id"] == "req-123"


def test_openapi_documents_upload_endpoint(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    assert "/api/v1/resumes/upload" in spec["paths"]
    assert "post" in spec["paths"]["/api/v1/resumes/upload"]

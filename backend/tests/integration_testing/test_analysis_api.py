from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.models.resume_analysis import ResumeAnalysis
from app.database.session import get_session_factory
from app.schemas.analysis_schema import EvaluationResponse, LlmEvaluationOutput
from app.services import analysis_service
from tests.conftest import authenticate, make_pdf, make_resume_pdf, upload_resume


class FakeGroqClient:
    """Server-side Groq double for API tests with a configured key."""

    def __init__(self, settings: Settings) -> None:
        self.model = settings.groq_model
        self.closed = False

    @property
    def available(self) -> bool:
        return True

    def complete_structured(self, **_kwargs: object) -> tuple[LlmEvaluationOutput, object]:
        from app.schemas.analysis_schema import UsageInfo

        return LlmEvaluationOutput(), UsageInfo(api_calls=1, model=self.model)

    def close(self) -> None:
        self.closed = True


def _db() -> Any:
    return get_session_factory()()


def _evaluate(
    client: TestClient,
    document_id: str,
    *,
    guest_token: str | None = None,
    payload: dict[str, object] | None = None,
) -> Any:
    return client.post(
        f"/api/v1/resumes/{document_id}/analyses",
        json=payload,
        headers={"X-Guest-Token": guest_token} if guest_token else {},
    )


def _create_guest_document(client: TestClient) -> tuple[str, str]:
    upload = upload_resume(
        client,
        content=make_resume_pdf(),
        data={
            "job_description": "Required: Python and SQL. Must have FastAPI experience.",
            "target_role": "Backend Engineer",
        },
    )
    assert upload.status_code == 201, upload.text
    body = upload.json()
    return body["document_id"], body["guest_access_token"]


def test_guest_evaluation_cache_history_and_degradation(
    client: TestClient, settings: Settings
) -> None:
    settings.groq_api_key = ""
    document_id, token = _create_guest_document(client)
    headers = {"X-Guest-Token": token}

    created = _evaluate(client, document_id, guest_token=token)
    assert created.status_code == 200, created.text
    first = created.json()
    assert first["cached"] is False
    report = EvaluationResponse.model_validate(first).report
    assert "overall_score" not in first["report"]
    assert report.resume_quality.score is not None
    assert report.job_compatibility.score is not None
    assert report.ats_compatibility.score is not None
    assert report.versions.rubric_version == settings.analysis_rubric_version
    assert report.usage.api_calls == 0
    assert any("Groq API key is not configured" in w for w in report.warnings)
    assert all(
        rec["requires_user_confirmation"]
        for rec in [
            r
            for dim in ("resume_quality", "job_compatibility", "ats_compatibility")
            for r in first["report"][dim]["recommendations"]
        ]
    )

    latest = client.get(f"/api/v1/resumes/{document_id}/analyses/latest", headers=headers)
    assert latest.status_code == 200
    assert latest.json()["analysis_id"] == first["analysis_id"]
    assert latest.json()["cached"] is False

    by_id = client.get(
        f"/api/v1/resumes/{document_id}/analyses/{first['analysis_id']}", headers=headers
    )
    assert by_id.status_code == 200
    assert by_id.json()["report"] == first["report"]

    history = client.get(f"/api/v1/resumes/{document_id}/analyses", headers=headers)
    assert history.status_code == 200
    assert history.json()["total"] == 1
    assert history.json()["items"][0]["analysis_id"] == first["analysis_id"]
    assert history.json()["items"][0]["rubric_version"] == report.versions.rubric_version

    # Degraded reports are persisted for history but never reused as a cache hit,
    # so a retry can recover semantic classification.
    repeated = _evaluate(client, document_id, guest_token=token)
    assert repeated.status_code == 200
    assert repeated.json()["cached"] is False
    assert repeated.json()["analysis_id"] != first["analysis_id"]
    assert (
        client.get(f"/api/v1/resumes/{document_id}/analyses", headers=headers).json()["total"] == 2
    )
    session = _db()
    try:
        rows = session.query(ResumeAnalysis).all()
        assert all(row.cacheable is False for row in rows)
    finally:
        session.close()

    # A different JD must produce a new, non-cached evaluation.
    changed = _evaluate(
        client,
        document_id,
        guest_token=token,
        payload={
            "job_description": "Required: Kubernetes, Terraform, and GraphQL.",
            "target_role": "Platform Engineer",
        },
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["cached"] is False
    assert changed.json()["analysis_id"] != first["analysis_id"]
    latest_after = client.get(f"/api/v1/resumes/{document_id}/analyses/latest", headers=headers)
    assert latest_after.json()["analysis_id"] == changed.json()["analysis_id"]
    assert (
        client.get(f"/api/v1/resumes/{document_id}/analyses", headers=headers).json()["total"] == 3
    )


def test_degraded_evaluation_is_retryable_once_semantic_service_recovers(
    app, client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    settings.groq_api_key = "test-key"
    should_fail = True

    class FlakyGroqClient(FakeGroqClient):
        def complete_structured(self, **kwargs: object) -> tuple[LlmEvaluationOutput, object]:
            if should_fail:
                from app.domain.analysis_errors import AiProviderError

                raise AiProviderError()
            return super().complete_structured(**kwargs)

    monkeypatch.setattr(analysis_service, "GroqClient", FlakyGroqClient)
    document_id, token = _create_guest_document(client)

    degraded = _evaluate(client, document_id, guest_token=token)
    assert degraded.status_code == 200, degraded.text
    assert degraded.json()["report"]["usage"]["api_calls"] == 0
    assert degraded.json()["report"]["cacheable"] is False

    should_fail = False
    recovered = _evaluate(client, document_id, guest_token=token)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["cached"] is False
    assert recovered.json()["report"]["cacheable"] is True
    assert recovered.json()["report"]["usage"]["api_calls"] == 1
    assert not recovered.json()["report"]["warnings"]

    # Complete semantic report is now cacheable.
    cached = _evaluate(client, document_id, guest_token=token)
    assert cached.json()["cached"] is True
    assert cached.json()["analysis_id"] == recovered.json()["analysis_id"]

    session = _db()
    try:
        rows = session.query(ResumeAnalysis).all()
        assert len(rows) == 2
        assert sorted(row.cacheable for row in rows) == [False, True]
    finally:
        session.close()


def test_analysis_endpoints_enforce_ownership_and_error_envelope(
    app, client: TestClient, settings: Settings
) -> None:  # type: ignore[no-untyped-def]
    settings.groq_api_key = ""
    authenticate(app, "user-a")
    document_id, _ = _create_guest_document(client)
    created = _evaluate(client, document_id)
    assert created.status_code == 200
    analysis_id = created.json()["analysis_id"]

    # Unauthorized guest and other users cannot access private analyses.
    authenticate(app, None)
    for token in (None, "wrong-token"):
        denied = _evaluate(client, document_id, guest_token=token)
        assert denied.status_code == 404
        assert denied.json()["error"]["code"] == "not_found"
    assert client.get(f"/api/v1/resumes/{document_id}/analyses/latest").status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}/analyses/{analysis_id}").status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}/analyses").status_code == 404

    authenticate(app, "user-b")
    assert _evaluate(client, document_id).status_code == 404
    assert client.get(f"/api/v1/resumes/{document_id}/analyses/latest").status_code == 404

    authenticate(app, None)
    assert _evaluate(client, document_id).status_code == 404

    authenticate(app, "user-a")
    missing = _evaluate(client, "00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"

    wrong_doc_analysis = client.get(f"/api/v1/resumes/{document_id}/analyses/not-this-doc-analysis")
    assert wrong_doc_analysis.status_code == 404
    assert wrong_doc_analysis.json()["error"]["code"] == "not_found"

    invalid_body = _evaluate(client, document_id, payload={"overall_score": 99})
    assert invalid_body.status_code == 422
    assert invalid_body.json()["error"]["code"] == "validation_error"
    assert "x-request-id" in invalid_body.headers


def test_analysis_cascade_delete_with_document(app, client: TestClient, settings: Settings) -> None:  # type: ignore[no-untyped-def]
    settings.groq_api_key = ""
    authenticate(app, "user-a")
    document_id, _ = _create_guest_document(client)
    assert _evaluate(client, document_id).status_code == 200
    session = _db()
    try:
        assert session.query(ResumeAnalysis).count() == 1
    finally:
        session.close()
    assert client.delete(f"/api/v1/resumes/{document_id}").status_code == 204
    session = _db()
    try:
        assert session.query(ResumeAnalysis).count() == 0
    finally:
        session.close()


def test_authenticated_evaluation_uses_explicit_context_and_fake_groq(
    app, client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    settings.groq_api_key = "test-key"
    created_clients: list[FakeGroqClient] = []

    def fake_factory(_settings: Settings) -> FakeGroqClient:
        client_double = FakeGroqClient(_settings)
        created_clients.append(client_double)
        return client_double

    monkeypatch.setattr(analysis_service, "GroqClient", fake_factory)
    authenticate(app, "user-a")
    document_id, _ = _create_guest_document(client)
    response = _evaluate(
        client,
        document_id,
        payload={
            "job_description": "Required: Python, FastAPI, PostgreSQL, and Docker.",
            "target_role": "Senior Backend Engineer",
            "experience_level": "senior-level",
            "use_stored_job_context": False,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["report"]["usage"]["api_calls"] == 1
    assert body["report"]["versions"]["model"] == settings.groq_model
    assert body["report"]["input_context"]["job_description"].startswith("Required: Python")
    assert len(created_clients) == 1
    assert created_clients[0].closed is True

    # Same explicit context hits cache without calling Groq again.
    cached = _evaluate(
        client,
        document_id,
        payload={
            "job_description": "Required: Python, FastAPI, PostgreSQL, and Docker.",
            "target_role": "Senior Backend Engineer",
            "experience_level": "senior-level",
            "use_stored_job_context": False,
        },
    )
    assert cached.json()["cached"] is True
    assert len(created_clients) == 1


def test_scanned_pdf_returns_low_confidence_report_and_invalid_weights_return_503(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.groq_api_key = ""
    upload = upload_resume(client, content=make_pdf([[]]))
    document_id = upload.json()["document_id"]
    token = upload.json()["guest_access_token"]
    response = _evaluate(client, document_id, guest_token=token)
    assert response.status_code == 200, response.text
    report = response.json()["report"]
    assert report["resume_quality"]["status"] == "low_confidence"
    assert report["ats_compatibility"]["status"] == "low_confidence"
    assert report["ats_compatibility"]["confidence"] <= 0.25
    assert report["usage"]["api_calls"] == 0

    monkeypatch.setenv("EVALUATION_WEIGHTS_JSON", '{"resume_quality": {"bogus": 10}}')
    settings.evaluation_weights_json = '{"resume_quality": {"bogus": 10}}'
    unavailable = _evaluate(client, document_id, guest_token=token)
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "evaluation_unavailable"

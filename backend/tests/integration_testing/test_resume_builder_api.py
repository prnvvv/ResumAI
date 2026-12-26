from __future__ import annotations

import copy
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import Settings
from app.database.base import utcnow
from app.database.models.resume_builder import (
    Resume,
    ResumeData,
    ResumeVersion,
    UserInputHistory,
)
from app.database.session import get_session_factory
from app.schemas.resume_builder_schema import DEFAULT_SECTION_ORDER
from tests.conftest import authenticate

BUILDER_BASE = "/api/v1/resume-builder/resumes"
HISTORY_BASE = "/api/v1/input-history"


def _create(client: TestClient, **overrides: Any) -> Any:
    payload: dict[str, Any] = {"resume_name": "Test Resume"}
    payload.update(overrides)
    return client.post(BUILDER_BASE, json=payload)


def _get(client: TestClient, resume_id: str) -> Any:
    return client.get(f"{BUILDER_BASE}/{resume_id}")


def _put(client: TestClient, resume_id: str, **payload: Any) -> Any:
    return client.put(f"{BUILDER_BASE}/{resume_id}", json=payload)


def _partial_content(**personal: Any) -> dict[str, Any]:
    content: dict[str, Any] = {
        "personal_info": {
            "full_name": "Ada Lovelace",
            "email": "ada@example.com",
            "phone": "",
            "professional_title": "",
            "location": "",
            "linkedin_url": "",
            "github_url": "",
            "portfolio_url": "",
            "website_url": "",
            "other_links": [],
        },
        "summary": {"summary": "", "additional_context": ""},
        "education": [],
        "experience": [],
        "internships": [],
        "projects": [],
        "skills": [],
        "certifications": [],
        "achievements": [],
        "leadership": [],
        "publications": [],
        "volunteer_experience": [],
        "languages": [],
        "interests": [],
        "references": [],
        "custom_sections": [],
    }
    content["personal_info"].update(personal)
    return content


def _education_entry(entry_id: str = "edu-1", **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": entry_id,
        "institution": "University of London",
        "degree": "B.S. Computer Science",
        "specialization": "Distributed Systems",
        "start_date": "2020-09",
        "end_date": "2024-06",
        "currently_pursuing": False,
        "grade": "3.8",
        "location": "London",
        "relevant_coursework": "",
        "additional_details": "",
    }
    entry.update(overrides)
    return entry


def _experience_entry(entry_id: str = "exp-1", **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": entry_id,
        "company": "Analytical Engines",
        "job_title": "Software Engineer",
        "employment_type": "Full-time",
        "location": "Remote",
        "start_date": "2024-07",
        "end_date": "",
        "currently_working": True,
        "description": [{"id": "b-1", "text": "Built ingestion services."}],
        "achievements": [],
        "technologies": ["Python", "FastAPI"],
    }
    entry.update(overrides)
    return entry


def _db_counts() -> dict[str, int]:
    session = get_session_factory()()
    try:
        return {
            table.__tablename__: int(session.scalar(select(func.count()).select_from(table)) or 0)
            for table in (Resume, ResumeData, ResumeVersion, UserInputHistory)
        }
    finally:
        session.close()


# ---- auth & ownership ---------------------------------------------------
def test_builder_and_history_require_authentication(client: TestClient) -> None:
    calls = [
        ("post", BUILDER_BASE, {"resume_name": "No auth"}),
        ("get", BUILDER_BASE, None),
        ("get", f"{BUILDER_BASE}/resume-x", None),
        ("put", f"{BUILDER_BASE}/resume-x", {}),
        ("delete", f"{BUILDER_BASE}/resume-x", None),
        ("post", f"{BUILDER_BASE}/resume-x/duplicate", None),
        ("get", f"{BUILDER_BASE}/resume-x/versions", None),
        ("get", f"{BUILDER_BASE}/resume-x/versions/v1", None),
        ("post", f"{BUILDER_BASE}/resume-x/restore/v1", None),
        ("get", f"{HISTORY_BASE}/preferences.target_role", None),
        ("post", HISTORY_BASE, {"field_key": "preferences.target_role", "value": "Dev"}),
        ("delete", f"{HISTORY_BASE}/hist-1", None),
    ]
    for method, url, body in calls:
        response = (
            getattr(client, method)(url, json=body)
            if body is not None
            else getattr(client, method)(url)
        )
        assert response.status_code == 401, (method, url, response.text)
        assert response.json()["error"]["code"] == "unauthorized"


def test_ownership_isolation_returns_not_found(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    created = _create(
        client,
        original_content=_partial_content(),
        preferences={"target_role": "Backend Engineer", "target_company": "Acme"},
    )
    assert created.status_code == 201, created.text
    resume_id = created.json()["resume_id"]
    version_id = created.json()["current_version_id"]

    authenticate(app, "user-2")
    assert client.get(BUILDER_BASE).json() == {"items": [], "total": 0}
    assert _get(client, resume_id).status_code == 404
    assert _put(client, resume_id, status="draft").status_code == 404
    assert client.delete(f"{BUILDER_BASE}/{resume_id}").status_code == 404
    assert client.post(f"{BUILDER_BASE}/{resume_id}/duplicate").status_code == 404
    assert client.get(f"{BUILDER_BASE}/{resume_id}/versions").status_code == 404
    assert client.get(f"{BUILDER_BASE}/{resume_id}/versions/{version_id}").status_code == 404
    assert client.post(f"{BUILDER_BASE}/{resume_id}/restore/{version_id}").status_code == 404
    for response in (
        _get(client, resume_id),
        _put(client, resume_id, status="draft"),
        client.delete(f"{BUILDER_BASE}/{resume_id}"),
        client.get(f"{BUILDER_BASE}/{resume_id}/versions"),
    ):
        assert response.json()["error"]["code"] == "resume_not_found"
    assert client.get(f"{HISTORY_BASE}/preferences.target_role").json()["suggestions"] == []

    authenticate(app, "user-1")
    assert _get(client, resume_id).status_code == 200


# ---- create / read ------------------------------------------------------
def test_create_partial_draft_and_list(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    created = _create(client, resume_name="  Backend Resume  ")
    assert created.status_code == 201, created.text
    body = created.json()

    assert body["resume_name"] == "Backend Resume"
    assert body["status"] == "draft"
    assert body["revision_number"] == 1
    assert body["current_version_number"] == 1
    assert body["current_version_id"]
    assert body["preferences"]["page_count"] == 1
    assert body["preferences"]["colors"]["palette"] == "professional_blue"
    assert body["section_configuration"]["section_order"] == list(DEFAULT_SECTION_ORDER)
    assert body["instructions"] == []
    assert body["original_content"]["personal_info"]["full_name"] == ""

    fetched = _get(client, body["resume_id"])
    assert fetched.status_code == 200
    assert fetched.json() == body

    listed = client.get(BUILDER_BASE)
    assert listed.status_code == 200
    listing = listed.json()
    assert listing["total"] == 1
    item = listing["items"][0]
    assert item["resume_id"] == body["resume_id"]
    assert item["revision_number"] == 1
    assert item["current_version_number"] == 1


def test_ready_for_generation_requires_minimum_information(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    missing = _create(client, status="ready_for_generation")
    assert missing.status_code == 422
    fields = missing.json()["error"]["details"]["fields"]
    assert any(key.endswith("personal_info.full_name") for key in fields)
    assert any(key.endswith("personal_info.email") for key in fields)

    draft = _create(client, resume_name="Draft")
    assert draft.status_code == 201
    resume_id = draft.json()["resume_id"]
    not_ready = _put(client, resume_id, status="ready_for_generation")
    assert not_ready.status_code == 422

    ready = _put(
        client,
        resume_id,
        status="ready_for_generation",
        original_content=_partial_content(phone="+1 555 0100", email=""),
        expected_revision_number=1,
    )
    assert ready.status_code == 200, ready.text
    assert ready.json()["status"] == "ready_for_generation"
    assert ready.json()["revision_number"] == 2

    with_email = _create(
        client,
        resume_name="Ready with email",
        status="ready_for_generation",
        original_content=_partial_content(),
    )
    assert with_email.status_code == 201
    assert with_email.json()["status"] == "ready_for_generation"


# ---- updates, revisions, snapshots --------------------------------------
def test_autosave_revision_policy_conflict_and_history(
    client: TestClient, app: Any, settings: Settings
) -> None:
    settings.resume_snapshot_every_revisions = 10
    settings.resume_snapshot_interval_minutes = 60
    authenticate(app, "user-1")
    created = _create(client, resume_name="Autosave Resume")
    assert created.status_code == 201
    body = created.json()
    resume_id = body["resume_id"]
    preferences = copy.deepcopy(body["preferences"])
    preferences["target_role"] = "Backend Engineer"
    preferences["target_company"] = "Acme"
    preferences["target_industry"] = "SaaS"

    saved = _put(
        client,
        resume_id,
        preferences=preferences,
        original_content=_partial_content(professional_title="Backend Developer"),
        expected_revision_number=1,
    )
    assert saved.status_code == 200, saved.text
    first_save = saved.json()
    assert first_save["revision_number"] == 2
    assert first_save["current_version_number"] == 1
    assert first_save["preferences"]["target_role"] == "Backend Engineer"
    assert first_save["original_content"]["personal_info"]["professional_title"] == (
        "Backend Developer"
    )

    config = copy.deepcopy(first_save["section_configuration"])
    config["hidden_sections"] = ["summary"]
    second = _put(
        client,
        resume_id,
        section_configuration=config,
        expected_revision_number=2,
    )
    assert second.status_code == 200, second.text
    assert second.json()["revision_number"] == 3
    assert second.json()["current_version_number"] == 1
    # Partial updates keep unrelated fields untouched.
    assert second.json()["preferences"]["target_role"] == "Backend Engineer"
    assert second.json()["original_content"]["personal_info"]["professional_title"] == (
        "Backend Developer"
    )
    assert second.json()["section_configuration"]["hidden_sections"] == ["summary"]

    explicit = _put(
        client,
        resume_id,
        create_version=True,
        change_summary="  Added summary layout  ",
        expected_revision_number=3,
    )
    assert explicit.status_code == 200, explicit.text
    assert explicit.json()["revision_number"] == 4
    assert explicit.json()["current_version_number"] == 2

    stale = _put(client, resume_id, status="ready_for_generation", expected_revision_number=2)
    assert stale.status_code == 409
    error = stale.json()["error"]
    assert error["code"] == "revision_conflict"
    assert error["details"] == {
        "expected_revision_number": 2,
        "current_revision_number": 4,
    }
    unchanged = _get(client, resume_id).json()
    assert unchanged["revision_number"] == 4
    assert unchanged["status"] == "draft"

    # Every-N-revisions snapshot policy.
    settings.resume_snapshot_every_revisions = 2
    settings.resume_snapshot_interval_minutes = 600
    fifth = _put(client, resume_id, expected_revision_number=4)
    assert fifth.json()["revision_number"] == 5
    assert fifth.json()["current_version_number"] == 2
    sixth = _put(client, resume_id, expected_revision_number=5)
    assert sixth.json()["revision_number"] == 6
    assert sixth.json()["current_version_number"] == 3

    # Interval-based snapshot policy (latest snapshot older than the interval).
    settings.resume_snapshot_every_revisions = 1000
    settings.resume_snapshot_interval_minutes = 5
    session = get_session_factory()()
    try:
        latest = session.scalars(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.desc())
            .limit(1)
        ).one()
        latest.created_at = utcnow() - timedelta(minutes=10)
        session.commit()
    finally:
        session.close()
    seventh = _put(client, resume_id, expected_revision_number=6)
    assert seventh.json()["revision_number"] == 7
    assert seventh.json()["current_version_number"] == 4

    versions = client.get(f"{BUILDER_BASE}/{resume_id}/versions").json()
    assert versions["total"] == 4
    numbers = [item["version_number"] for item in versions["items"]]
    assert numbers == [4, 3, 2, 1]
    assert versions["items"][0]["change_summary"] == "Autosaved revision 7"
    assert versions["items"][1]["change_summary"] == "Autosaved revision 6"
    latest_detail = client.get(
        f"{BUILDER_BASE}/{resume_id}/versions/{versions['items'][0]['version_id']}"
    )
    assert latest_detail.status_code == 200
    assert latest_detail.json()["snapshot"]["section_configuration"]["hidden_sections"] == [
        "summary"
    ]
    v2 = client.get(
        f"{BUILDER_BASE}/{resume_id}/versions/{versions['items'][2]['version_id']}"
    ).json()
    assert v2["change_summary"] == "Added summary layout"
    assert v2["version_number"] == 2

    # History recorded after saves: most recent first.
    suggestions = client.get(f"{HISTORY_BASE}/preferences.target_role").json()
    assert [item["value"] for item in suggestions["suggestions"]] == ["Backend Engineer"]
    assert suggestions["suggestions"][0]["usage_count"] >= 1


# ---- validation ---------------------------------------------------------
def test_validation_errors_are_field_specific(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    assert _create(client, resume_name="").status_code == 422

    bad_email = _create(client, original_content=_partial_content(email="not-an-email"))
    assert bad_email.status_code == 422
    email_fields = bad_email.json()["error"]["details"]["fields"]
    assert any(key.endswith("personal_info.email") for key in email_fields)
    assert "valid email" in next(
        value for key, value in email_fields.items() if key.endswith("personal_info.email")
    )

    bad_url = _create(client, original_content=_partial_content(linkedin_url="linkedin.com/in/ada"))
    assert bad_url.status_code == 422
    assert "valid URL" in next(
        value
        for key, value in bad_url.json()["error"]["details"]["fields"].items()
        if key.endswith("personal_info.linkedin_url")
    )

    preferences = {
        "colors": {"primary": "blue", "palette": "custom"},
        "font": "Comic Sans",
        "page_count": 4,
    }
    bad_preferences = _create(client, preferences=preferences)
    assert bad_preferences.status_code == 422

    custom_purpose = _create(client, preferences={"resume_purpose": "other", "custom_purpose": ""})
    assert custom_purpose.status_code == 422

    bad_hex = _create(
        client,
        preferences={
            "page_count": 2,
            "font": "Lato",
            "colors": {"primary": "blue"},
        },
    )
    assert bad_hex.status_code == 422
    assert "HEX" in str(bad_hex.json()["error"]["details"]["fields"])

    bad_date = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry(start_date="2024-13")],
        },
    )
    assert bad_date.status_code == 422
    assert "YYYY-MM" in str(bad_date.json()["error"]["details"]["fields"])

    bad_range = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry(start_date="2024-06", end_date="2020-01")],
        },
    )
    assert bad_range.status_code == 422
    assert "End date" in str(bad_range.json()["error"]["details"]["fields"])

    pursuing_with_end = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry(currently_pursuing=True)],
        },
    )
    assert pursuing_with_end.status_code == 422
    assert "currently pursuing" in str(pursuing_with_end.json()["error"]["details"]["fields"])

    duplicate_entry_ids = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry("same"), _education_entry("same")],
        },
    )
    assert duplicate_entry_ids.status_code == 422
    assert "duplicate id" in str(duplicate_entry_ids.json()["error"]["details"]["fields"])

    duplicate_bullets = _create(
        client,
        original_content={
            **_partial_content(),
            "experience": [
                _experience_entry(
                    description=[
                        {"id": "b-1", "text": "One"},
                        {"id": "b-1", "text": "Two"},
                    ]
                )
            ],
        },
    )
    assert duplicate_bullets.status_code == 422
    assert "duplicate id" in str(duplicate_bullets.json()["error"]["details"]["fields"])

    duplicate_instructions = _create(
        client,
        instructions=[{"id": "i-1", "text": "A"}, {"id": "i-1", "text": "B"}],
    )
    assert duplicate_instructions.status_code == 422

    empty_custom_heading = _create(
        client,
        original_content={
            **_partial_content(),
            "custom_sections": [{"id": "custom_1", "heading": "  ", "entries": []}],
        },
    )
    assert empty_custom_heading.status_code == 422

    custom_entry_partial = _create(
        client,
        original_content={
            **_partial_content(),
            "custom_sections": [
                {
                    "id": "custom_1",
                    "heading": "Volunteering",
                    "entries": [{"id": "c-1", "title": ""}],
                }
            ],
        },
    )
    # Drafts allow partial entry content while the custom section heading stays valid.
    assert custom_entry_partial.status_code == 201

    bad_custom_id = _create(
        client,
        original_content={
            **_partial_content(),
            "custom_sections": [{"id": "nope", "heading": "Awards", "entries": []}],
        },
    )
    assert bad_custom_id.status_code == 422

    duplicate_tech = _create(
        client,
        original_content={
            **_partial_content(),
            "projects": [
                {
                    "id": "p-1",
                    "name": "ResumeAI",
                    "technologies": ["Python", "Python"],
                }
            ],
        },
    )
    assert duplicate_tech.status_code == 422

    unknown_field = _create(client, unexpected="value")
    assert unknown_field.status_code == 422

    created = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry()],
            "projects": [
                {
                    "id": "p-1",
                    "name": "ResumeAI",
                    "technologies": ["Python"],
                }
            ],
            "custom_sections": [{"id": "custom_1", "heading": "Awards", "entries": []}],
        },
    )
    assert created.status_code == 201, created.text
    config = copy.deepcopy(created.json()["section_configuration"])
    resume_id = created.json()["resume_id"]

    unknown_section = _put(
        client,
        resume_id,
        section_configuration={**config, "section_order": ["personal_info", "bogus"]},
    )
    assert unknown_section.status_code == 422
    unknown_fields = unknown_section.json()["error"]["details"]["fields"]
    assert (
        unknown_fields["section_configuration.section_order.1"]
        == "Unknown section identifier: bogus."
    )

    # Combining non-combinable sections, duplicate membership, and stale entry refs.
    non_combinable = _put(
        client,
        resume_id,
        section_configuration={
            **config,
            "combined_sections": [
                {
                    "id": "combo_1",
                    "heading": "Combined",
                    "section_ids": ["skills", "education"],
                    "entry_order": [],
                }
            ],
        },
    )
    assert non_combinable.status_code == 422
    assert (
        non_combinable.json()["error"]["details"]["fields"][
            "section_configuration.combined_sections.0.section_ids.0"
        ]
        == "The skills section cannot be combined."
    )

    stale_ref = _put(
        client,
        resume_id,
        section_configuration={
            **config,
            "combined_sections": [
                {
                    "id": "combo_1",
                    "heading": "Combined",
                    "section_ids": ["education", "projects"],
                    "entry_order": [{"section_id": "education", "entry_id": "missing-entry"}],
                }
            ],
        },
    )
    assert stale_ref.status_code == 422
    assert (
        "no longer exists"
        in (
            stale_ref.json()["error"]["details"]["fields"][
                "section_configuration.combined_sections.0.entry_order.0"
            ]
        )
    )

    duplicate_membership = _put(
        client,
        resume_id,
        section_configuration={
            **config,
            "combined_sections": [
                {
                    "id": "combo_1",
                    "heading": "One",
                    "section_ids": ["education", "projects"],
                    "entry_order": [],
                },
                {
                    "id": "combo_2",
                    "heading": "Two",
                    "section_ids": ["education", "projects"],
                    "entry_order": [],
                },
            ],
        },
    )
    assert duplicate_membership.status_code == 422
    membership_fields = duplicate_membership.json()["error"]["details"]["fields"]
    assert (
        "already part of another combined section"
        in (membership_fields["section_configuration.combined_sections.1.section_ids.0"])
    )


def test_combine_normalizes_order_appends_new_entries_and_custom_sections(
    client: TestClient, app: Any
) -> None:
    authenticate(app, "user-1")
    created = _create(
        client,
        original_content={
            **_partial_content(),
            "education": [_education_entry("edu-1"), _education_entry("edu-2")],
            "projects": [
                {
                    "id": "proj-1",
                    "name": "ResumeAI",
                    "technologies": ["Python"],
                }
            ],
            "custom_sections": [
                {
                    "id": "custom_awards",
                    "heading": "Awards",
                    "entries": [
                        {
                            "id": "award-1",
                            "title": "Hackathon winner",
                            "organization": "Example Org",
                        }
                    ],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    resume_id = body["resume_id"]

    # Omit sections and custom section from order -> backend appends them.
    combined_config = {
        "section_order": ["personal_info", "summary", "experience"],
        "hidden_sections": ["summary", "combo_core"],
        "custom_headings": {"education": "Academic Background", "custom_awards": "Honors"},
        "combined_sections": [
            {
                "id": "combo_core",
                "heading": "Core Experience",
                "section_ids": ["education", "projects", "custom_awards"],
                "entry_order": [
                    {"section_id": "projects", "entry_id": "proj-1"},
                    {"section_id": "education", "entry_id": "edu-2"},
                ],
            }
        ],
    }
    updated = _put(
        client,
        resume_id,
        section_configuration=combined_config,
        expected_revision_number=1,
    )
    assert updated.status_code == 200, updated.text
    normalized = updated.json()["section_configuration"]
    order = normalized["section_order"]
    assert order[:3] == ["personal_info", "summary", "experience"]
    for section_id in (*DEFAULT_SECTION_ORDER, "custom_awards"):
        assert section_id in order
    combo = normalized["combined_sections"][0]
    assert combo["entry_order"] == [
        {"section_id": "projects", "entry_id": "proj-1"},
        {"section_id": "education", "entry_id": "edu-2"},
        {"section_id": "education", "entry_id": "edu-1"},
        {"section_id": "custom_awards", "entry_id": "award-1"},
    ]

    # New entries appended to combined sections while original identity is preserved.
    new_content = copy.deepcopy(updated.json()["original_content"])
    new_content["education"].append(_education_entry("edu-3"))
    resaved = _put(
        client,
        resume_id,
        original_content=new_content,
        expected_revision_number=2,
    )
    assert resaved.status_code == 200, resaved.text
    combo = resaved.json()["section_configuration"]["combined_sections"][0]
    assert combo["entry_order"][-1] == {"section_id": "education", "entry_id": "edu-3"}
    assert combo["section_ids"] == ["education", "projects", "custom_awards"]
    assert [entry["id"] for entry in resaved.json()["original_content"]["education"]] == [
        "edu-1",
        "edu-2",
        "edu-3",
    ]

    # Splitting = remove combined section from configuration via PUT; data untouched.
    split_config = copy.deepcopy(resaved.json()["section_configuration"])
    split_config["combined_sections"] = []
    split_config["hidden_sections"] = [
        section_id for section_id in split_config["hidden_sections"] if section_id != "combo_core"
    ]
    split = _put(
        client,
        resume_id,
        section_configuration=split_config,
        expected_revision_number=3,
    )
    assert split.status_code == 200, split.text
    assert split.json()["section_configuration"]["combined_sections"] == []
    assert [entry["id"] for entry in split.json()["original_content"]["education"]] == [
        "edu-1",
        "edu-2",
        "edu-3",
    ]
    assert split.json()["original_content"]["custom_sections"][0]["heading"] == "Awards"


# ---- duplicate / archive / delete ---------------------------------------
def test_duplicate_archive_and_delete(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    source = _create(
        client,
        resume_name="Master Resume",
        original_content=_partial_content(professional_title="Engineer"),
    )
    assert source.status_code == 201
    source_body = source.json()
    source_id = source_body["resume_id"]

    duplicate = client.post(f"{BUILDER_BASE}/{source_id}/duplicate", json={})
    assert duplicate.status_code == 201, duplicate.text
    copy_body = duplicate.json()
    assert copy_body["resume_id"] != source_id
    assert copy_body["resume_name"] == "Master Resume (Copy)"
    assert copy_body["status"] == "draft"
    assert copy_body["revision_number"] == 1
    assert copy_body["current_version_number"] == 1
    assert copy_body["original_content"] == source_body["original_content"]

    named = client.post(
        f"{BUILDER_BASE}/{source_id}/duplicate",
        json={"resume_name": "Company Specific"},
    )
    assert named.status_code == 201
    assert named.json()["resume_name"] == "Company Specific"
    no_body = client.post(f"{BUILDER_BASE}/{source_id}/duplicate")
    assert no_body.status_code == 201
    assert no_body.json()["resume_name"] == "Master Resume (Copy)"

    # Editing the copy never touches the source.
    edit_copy = _put(
        client,
        copy_body["resume_id"],
        resume_name="Master Resume (Copy) v2",
        expected_revision_number=1,
    )
    assert edit_copy.status_code == 200
    assert _get(client, source_id).json()["resume_name"] == "Master Resume"
    assert _get(client, source_id).json()["revision_number"] == 1

    listing = client.get(BUILDER_BASE).json()
    assert listing["total"] == 4

    archived = client.delete(f"{BUILDER_BASE}/{copy_body['resume_id']}")
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "archived"
    assert archived.json()["resume_name"] == "Master Resume (Copy) v2"
    assert client.get(BUILDER_BASE).json()["total"] == 3
    with_archived = client.get(BUILDER_BASE, params={"include_archived": "true"}).json()
    assert with_archived["total"] == 4
    archived_ids = {item["resume_id"]: item["status"] for item in with_archived["items"]}
    assert archived_ids[copy_body["resume_id"]] == "archived"

    named_id = named.json()["resume_id"]
    deleted = client.delete(f"{BUILDER_BASE}/{named_id}", params={"archive": "false"})
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert _get(client, named_id).status_code == 404
    assert (
        client.delete(f"{BUILDER_BASE}/{named_id}", params={"archive": "false"}).status_code == 404
    )
    session = get_session_factory()()
    try:
        assert session.scalar(select(func.count()).where(Resume.id == named_id)) == 0
        assert session.scalar(select(func.count()).where(ResumeData.resume_id == named_id)) == 0
        assert session.scalar(select(func.count()).where(ResumeVersion.resume_id == named_id)) == 0
    finally:
        session.close()
    counts = _db_counts()
    assert counts["resumes"] == 3
    assert counts["resume_data"] == 3
    assert counts["resume_versions"] == 3


# ---- versions & restore -------------------------------------------------
def test_restore_creates_new_revision_and_preserves_history(client: TestClient, app: Any) -> None:
    authenticate(app, "user-1")
    created = _create(
        client,
        resume_name="Original Name",
        original_content=_partial_content(professional_title="Original Title"),
    )
    assert created.status_code == 201
    original = created.json()
    resume_id = original["resume_id"]

    preferences = copy.deepcopy(original["preferences"])
    preferences["target_role"] = "Staff Engineer"
    assert original["current_version_number"] == 1
    first_version_id = original["current_version_id"]

    updated = _put(
        client,
        resume_id,
        resume_name="Updated Name",
        status="ready_for_generation",
        preferences=preferences,
        original_content=_partial_content(professional_title="Updated Title"),
        create_version=True,
        change_summary="Tailored application",
        expected_revision_number=1,
    )
    assert updated.status_code == 200, updated.text
    updated_body = updated.json()
    assert updated_body["revision_number"] == 2
    assert updated_body["current_version_number"] == 2
    second_version_id = updated_body["current_version_id"]

    stale_restore = client.post(
        f"{BUILDER_BASE}/{resume_id}/restore/{first_version_id}",
        json={"expected_revision_number": 1},
    )
    assert stale_restore.status_code == 409
    assert stale_restore.json()["error"]["code"] == "revision_conflict"

    restored = client.post(
        f"{BUILDER_BASE}/{resume_id}/restore/{first_version_id}",
        json={"expected_revision_number": 2},
    )
    assert restored.status_code == 200, restored.text
    restored_body = restored.json()
    assert restored_body["revision_number"] == 3
    assert restored_body["resume_name"] == "Original Name"
    assert restored_body["status"] == "draft"
    assert restored_body["preferences"]["target_role"] == ""
    assert (
        restored_body["original_content"]["personal_info"]["professional_title"] == "Original Title"
    )
    assert restored_body["current_version_id"] not in {
        first_version_id,
        second_version_id,
    }
    assert restored_body["current_version_number"] == 3

    versions = client.get(f"{BUILDER_BASE}/{resume_id}/versions").json()
    assert versions["total"] == 3
    by_number = {item["version_number"]: item for item in versions["items"]}
    assert by_number[1]["version_id"] == first_version_id
    assert by_number[2]["version_id"] == second_version_id
    assert by_number[2]["change_summary"] == "Tailored application"
    assert by_number[3]["change_summary"] == "Restored from version 1"

    # Previous state is preserved in its historical version.
    detail_v2 = client.get(f"{BUILDER_BASE}/{resume_id}/versions/{second_version_id}")
    assert detail_v2.status_code == 200
    snapshot_v2 = detail_v2.json()["snapshot"]
    assert snapshot_v2["resume_name"] == "Updated Name"
    assert snapshot_v2["status"] == "ready_for_generation"
    assert snapshot_v2["preferences"]["target_role"] == "Staff Engineer"
    assert snapshot_v2["original_content"]["personal_info"]["professional_title"] == "Updated Title"

    detail_v1 = client.get(f"{BUILDER_BASE}/{resume_id}/versions/{first_version_id}").json()
    assert detail_v1["snapshot"]["resume_name"] == "Original Name"

    missing_version = client.get(f"{BUILDER_BASE}/{resume_id}/versions/does-not-exist")
    assert missing_version.status_code == 404
    assert missing_version.json()["error"]["code"] == "version_not_found"
    missing_restore = client.post(f"{BUILDER_BASE}/{resume_id}/restore/does-not-exist", json={})
    assert missing_restore.status_code == 404
    assert missing_restore.json()["error"]["code"] == "version_not_found"

    # Another resume's version id is not visible through this resume.
    other = _create(client, resume_name="Other Resume").json()
    cross = client.get(f"{BUILDER_BASE}/{resume_id}/versions/{other['current_version_id']}")
    assert cross.status_code == 404
    cross_restore = client.post(f"{BUILDER_BASE}/{resume_id}/restore/{other['current_version_id']}")
    assert cross_restore.status_code == 404

    # Restore without a body uses the current revision.
    latest_restore = client.post(f"{BUILDER_BASE}/{resume_id}/restore/{second_version_id}")
    assert latest_restore.status_code == 200, latest_restore.text
    latest_body = latest_restore.json()
    assert latest_body["revision_number"] == 4
    assert latest_body["resume_name"] == "Updated Name"
    assert latest_body["status"] == "ready_for_generation"
    assert latest_body["current_version_number"] == 4
    versions_after = client.get(f"{BUILDER_BASE}/{resume_id}/versions").json()
    assert versions_after["total"] == 4
    assert versions_after["items"][0]["change_summary"] == "Restored from version 2"


# ---- input history ------------------------------------------------------
def test_input_history_last_five_recency_isolation_and_management(
    client: TestClient, app: Any
) -> None:
    authenticate(app, "user-1")
    empty = client.get(f"{HISTORY_BASE}/preferences.target_role")
    assert empty.status_code == 200
    assert empty.json() == {"field_key": "preferences.target_role", "suggestions": []}

    first = _create(
        client,
        resume_name="Role 1",
        preferences={
            "target_role": "Backend Engineer",
            "target_company": "Acme",
            "target_industry": "SaaS",
        },
        original_content=_partial_content(
            professional_title="Backend Developer",
            location="London",
        ),
    )
    assert first.status_code == 201, first.text

    roles = client.get(f"{HISTORY_BASE}/preferences.target_role").json()["suggestions"]
    assert [(item["value"], item["usage_count"]) for item in roles] == [("Backend Engineer", 1)]
    for field_key in (
        "preferences.target_company",
        "preferences.target_industry",
        "personal_info.professional_title",
        "personal_info.location",
    ):
        suggestions = client.get(f"{HISTORY_BASE}/{field_key}").json()["suggestions"]
        assert len(suggestions) == 1, field_key

    # New distinct values rotate to the front and only five are kept.
    for index in range(2, 8):
        response = _create(
            client, resume_name=f"Role {index}", preferences={"target_role": f"Role {index}"}
        )
        assert response.status_code == 201
    recent = client.get(f"{HISTORY_BASE}/preferences.target_role").json()["suggestions"]
    assert [item["value"] for item in recent] == [
        "Role 7",
        "Role 6",
        "Role 5",
        "Role 4",
        "Role 3",
    ]
    assert len(recent) == 5

    # Reusing an existing value refreshes recency and increments usage count.
    reused = _create(client, resume_name="Reuse", preferences={"target_role": "Role 5"})
    assert reused.status_code == 201
    refreshed = client.get(f"{HISTORY_BASE}/preferences.target_role").json()["suggestions"]
    assert [item["value"] for item in refreshed] == [
        "Role 5",
        "Role 7",
        "Role 6",
        "Role 4",
        "Role 3",
    ]
    assert refreshed[0]["usage_count"] == 2

    # Manual POST upserts, increments usage, and supports eligible fields.
    posted = client.post(
        HISTORY_BASE,
        json={"field_key": "projects.technologies", "value": "Python"},
    )
    assert posted.status_code == 200, posted.text
    assert posted.json()["value"] == "Python"
    assert posted.json()["usage_count"] == 1
    again = client.post(
        HISTORY_BASE,
        json={"field_key": "projects.technologies", "value": " Python "},
    )
    assert again.status_code == 200
    assert again.json()["id"] == posted.json()["id"]
    assert again.json()["usage_count"] == 2
    techs = client.get(f"{HISTORY_BASE}/projects.technologies").json()["suggestions"]
    assert [(item["value"], item["usage_count"]) for item in techs] == [("Python", 2)]

    # Sensitive or unknown fields are rejected.
    for field_key in (
        "personal_info.email",
        "personal_info.phone",
        "personal_info.linkedin_url",
        "personal_info.github_url",
        "references.contact_details",
        "not.a.field",
    ):
        assert client.get(f"{HISTORY_BASE}/{field_key}").status_code == 422, field_key
        post_sensitive = client.post(HISTORY_BASE, json={"field_key": field_key, "value": "secret"})
        assert post_sensitive.status_code == 422, field_key
        assert post_sensitive.json()["error"]["code"] == "validation_error"

    blank = client.post(HISTORY_BASE, json={"field_key": "projects.technologies", "value": "   "})
    assert blank.status_code == 422

    # History is per-user and deletion requires ownership.
    authenticate(app, "user-2")
    assert client.get(f"{HISTORY_BASE}/preferences.target_role").json()["suggestions"] == []
    assert client.delete(f"{HISTORY_BASE}/{posted.json()['id']}").status_code == 404
    assert (
        client.delete(f"{HISTORY_BASE}/{posted.json()['id']}").json()["error"]["code"]
        == "input_history_not_found"
    )

    authenticate(app, "user-1")
    deleted = client.delete(f"{HISTORY_BASE}/{posted.json()['id']}")
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.delete(f"{HISTORY_BASE}/{posted.json()['id']}").status_code == 404
    assert client.get(f"{HISTORY_BASE}/projects.technologies").json()["suggestions"] == []

    # No sensitive field keys were ever stored.
    session = get_session_factory()()
    try:
        stored_keys = set(session.scalars(select(UserInputHistory.field_key)).all())
    finally:
        session.close()
    assert "personal_info.email" not in stored_keys
    assert "personal_info.linkedin_url" not in stored_keys
    assert "preferences.target_role" in stored_keys


def test_repository_revision_guard_rejects_stale_writes(client: TestClient, app: Any) -> None:
    from app.database.repositories.resume_builder_repository import ResumeBuilderRepository

    authenticate(app, "user-1")
    created = _create(client, resume_name="Guarded Resume")
    assert created.status_code == 201
    resume_id = created.json()["resume_id"]

    session = get_session_factory()()
    try:
        repo = ResumeBuilderRepository(session)
        data = repo.get_data(resume_id)
        assert data is not None
        assert data.revision_number == 1
        assert repo.get_revision_number(resume_id) == 1

        stale = repo.update_data_if_revision(
            data_id=data.id,
            expected_revision=0,
            values={"revision_number": 2},
        )
        assert stale == 0
        session.rollback()
        assert repo.get_revision_number(resume_id) == 1

        updated = repo.update_data_if_revision(
            data_id=data.id,
            expected_revision=1,
            values={"revision_number": 2},
        )
        assert updated == 1
        session.commit()
        assert repo.get_revision_number(resume_id) == 2
    finally:
        session.close()

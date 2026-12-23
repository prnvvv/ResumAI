from __future__ import annotations

from typing import Any

# Fixed, synthetic fixtures used by scoring/regression tests. No real personal data.

STRONG_RESUME_TEXT = """JANE DOE
jane.doe@example.com | +1 555 0199 | github.com/janedoe | linkedin.com/in/janedoe
SUMMARY
Backend engineer with 6 years of experience building Python and FastAPI services.
EXPERIENCE
Senior Software Engineer, Northwind Data (2019 - Present)
- Built Python FastAPI ingestion services and reduced p95 latency by 35%.
- Designed PostgreSQL schemas and improved query throughput by 45%.
- Migrated monolithic workers to Docker and Kubernetes, cutting deploy time by 50%.
- Mentored junior engineers and led weekly design reviews.
Software Engineer, Acme Systems (2017 - 2019)
- Implemented ETL pipelines in Python and SQL, processing 2M records daily.
- Automated regression tests and reduced production incidents by 20%.
PROJECTS
Resume Parser
- Developed a document parser using PyMuPDF and python-docx with 98% extraction accuracy.
SKILLS
Python, FastAPI, PostgreSQL, Docker, Kubernetes, SQL, ETL, Git
EDUCATION
B.S. Computer Science, State University (2013 - 2017)
CERTIFICATIONS
AWS Certified Developer (2022)
"""

STRONG_SECTIONS = [
    {
        "heading": "Header",
        "content": "JANE DOE\njane.doe@example.com | +1 555 0199 | github.com/janedoe",
        "page_number": 1,
    },
    {
        "heading": "Summary",
        "content": "Backend engineer with 6 years of experience building Python and FastAPI services.",
        "page_number": 1,
    },
    {
        "heading": "Experience",
        "content": (
            "Senior Software Engineer, Northwind Data (2019 - Present)\n"
            "- Built Python FastAPI ingestion services and reduced p95 latency by 35%.\n"
            "- Designed PostgreSQL schemas and improved query throughput by 45%.\n"
            "- Migrated monolithic workers to Docker and Kubernetes, cutting deploy time by 50%.\n"
            "- Mentored junior engineers and led weekly design reviews.\n"
            "Software Engineer, Acme Systems (2017 - 2019)\n"
            "- Implemented ETL pipelines in Python and SQL, processing 2M records daily.\n"
            "- Automated regression tests and reduced production incidents by 20%."
        ),
        "page_number": 1,
    },
    {
        "heading": "Projects",
        "content": (
            "Resume Parser\n"
            "- Developed a document parser using PyMuPDF and python-docx with 98% extraction accuracy."
        ),
        "page_number": 1,
    },
    {
        "heading": "Skills",
        "content": "Python, FastAPI, PostgreSQL, Docker, Kubernetes, SQL, ETL, Git",
        "page_number": 1,
    },
    {
        "heading": "Education",
        "content": "B.S. Computer Science, State University (2013 - 2017)",
        "page_number": 1,
    },
    {
        "heading": "Certifications",
        "content": "AWS Certified Developer (2022)",
        "page_number": 1,
    },
]

WEAK_RESUME_TEXT = """JOHN SMITH
Summary
Looking for a software role.
Skills
Python, Kubernetes, FastAPI
Education
B.A. History, City College
"""

WEAK_SECTIONS = [
    {"heading": "Header", "content": "JOHN SMITH", "page_number": 1},
    {"heading": "Summary", "content": "Looking for a software role.", "page_number": 1},
    {"heading": "Skills", "content": "Python, Kubernetes, FastAPI", "page_number": 1},
    {"heading": "Education", "content": "B.A. History, City College", "page_number": 1},
]

TARGET_JD = """Senior Backend Engineer
Requirements:
- Must have 5+ years of experience with Python and FastAPI.
- Required: strong PostgreSQL and SQL skills.
- Experience with Docker and Kubernetes is required.
- Design and build ETL pipelines with measurable reliability improvements.
Preferred:
- Nice to have AWS certification.
- Familiarity with GraphQL is a plus.
"""

EXPECTED_CLASSIFICATIONS = {
    "REQ-001": "explicit",  # Python and FastAPI
    "REQ-002": "explicit",  # PostgreSQL and SQL
    "REQ-003": "explicit",  # Docker and Kubernetes
    "REQ-004": "explicit",  # ETL pipelines (exact terms; semantic LLM evidence for reliability)
    "REQ-005": "explicit",  # AWS certification
    "REQ-006": "not_detected",  # GraphQL
}

EXPECTED_EVIDENCE = {
    "REQ-001": "Built Python FastAPI ingestion services and reduced p95 latency by 35%.",
    "REQ-002": "Designed PostgreSQL schemas and improved query throughput by 45%.",
    "REQ-003": "Migrated monolithic workers to Docker and Kubernetes, cutting deploy time by 50%.",
    "REQ-005": "AWS Certified Developer (2022)",
}


def make_payload(
    *,
    raw_text: str = STRONG_RESUME_TEXT,
    sections: list[dict[str, Any]] | None = None,
    warnings: list[str] | None = None,
    job_description: str | None = TARGET_JD,
    experience_level: str | None = None,
    document_id: str = "11111111-1111-1111-1111-111111111111",
    method: str = "pymupdf",
) -> dict[str, Any]:
    """Build an integration-payload-shaped dict for evaluation unit tests."""
    return {
        "document_id": document_id,
        "raw_text": raw_text,
        "pages": [{"page_number": 1, "text": raw_text}],
        "sections": sections if sections is not None else STRONG_SECTIONS,
        "tables": [],
        "job_context": {
            "job_description": job_description,
            "target_role": "Senior Backend Engineer" if job_description else None,
            "company_name": None,
            "experience_level": experience_level,
            "additional_context": None,
        },
        "metadata": {
            "format": "pdf",
            "page_count": 1,
            "warnings": warnings or [],
            "extraction_method": method,
        },
    }

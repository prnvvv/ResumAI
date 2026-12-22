from __future__ import annotations

import re
from collections.abc import Iterable

from app.schemas.analysis_schema import EvidenceRef

_WHITESPACE = re.compile(r"\s+")
_WORD = re.compile(r"[a-z0-9+#./-]{2,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "have",
        "has",
        "are",
        "was",
        "were",
        "will",
        "you",
        "our",
        "their",
        "your",
        "into",
        "about",
        "over",
        "such",
        "who",
        "how",
        "can",
        "all",
        "any",
        "not",
        "but",
        "its",
        "they",
        "them",
        "then",
        "than",
        "also",
        "work",
        "team",
        "role",
        "job",
        "using",
        "used",
        "including",
        "strong",
        "good",
        "ability",
        "skills",
        "experience",
        "years",
        "year",
        "etc",
    }
)


def normalize_whitespace(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def normalize_token(token: str) -> str:
    """Conservative normalization for exact keyword matching (no semantic claims)."""
    value = token.lower().strip(".,;:()[]{}\"'")
    if len(value) > 4 and value.endswith("s") and not value.endswith("ss"):
        value = value[:-1]
    return value


def tokenize(text: str, *, remove_stopwords: bool = True) -> list[str]:
    tokens = [
        normalize_token(match.group(0))
        for match in _WORD.finditer(text.lower())
        if normalize_token(match.group(0))
    ]
    if remove_stopwords:
        tokens = [token for token in tokens if token not in _STOPWORDS]
    return tokens


def keyword_hits(keywords: Iterable[str], text: str) -> list[str]:
    """Return distinct keywords found via exact/normalized boundaries in text."""
    normalized_text = normalize_whitespace(text).lower()
    tokens = set(tokenize(normalized_text, remove_stopwords=False))
    hits: list[str] = []
    seen: set[str] = set()
    for keyword in keywords:
        cleaned = normalize_whitespace(keyword).strip(" .,;:()[]{}\"'")
        if not cleaned or cleaned.lower() in seen:
            continue
        lowered = cleaned.lower()
        if " " in lowered or "/" in lowered or "+" in lowered or "#" in lowered:
            found = lowered in normalized_text
        else:
            found = lowered in tokens
        if found:
            seen.add(lowered)
            hits.append(cleaned)
    return hits


class EvidenceIndex:
    """Verifies that quoted evidence actually appears in the source extraction."""

    def __init__(
        self,
        *,
        raw_text: str,
        sections: list[dict[str, object]],
        pages: list[dict[str, object]],
        job_description: str | None = None,
    ) -> None:
        self.raw_text = raw_text
        self.raw_text_normalized = normalize_whitespace(raw_text)
        self.sections = sections
        self.pages = pages
        self.job_description = job_description
        self.job_description_normalized = (
            normalize_whitespace(job_description) if job_description else ""
        )
        self._used_quotes: set[str] = set()

    def claim_quote(self, quote: str) -> bool:
        """Track evidence use so one quote is not double-counted within a dimension."""
        key = normalize_whitespace(quote).lower()
        if not key or key in self._used_quotes:
            return False
        self._used_quotes.add(key)
        return True

    def reset_claims(self) -> None:
        self._used_quotes.clear()

    def find(self, quote: str, *, source: str = "resume") -> EvidenceRef | None:
        """Return a verified EvidenceRef when quote is present in the source, else None."""
        cleaned = normalize_whitespace(quote)
        if not cleaned or len(cleaned) < 3:
            return None
        haystack = (
            self.job_description_normalized
            if source == "job_description"
            else self.raw_text_normalized
        )
        if normalize_whitespace(cleaned).lower() not in haystack.lower():
            return None
        section_name: str | None = None
        page_number: int | None = None
        if source == "resume":
            for section in self.sections:
                content = normalize_whitespace(str(section.get("content") or ""))
                if cleaned.lower() in content.lower():
                    section_name = str(section.get("heading") or "Header")
                    page = section.get("page_number")
                    page_number = int(page) if isinstance(page, int) else None
                    break
            for page in self.pages:
                text = normalize_whitespace(str(page.get("text") or ""))
                if cleaned.lower() in text.lower():
                    number = page.get("page_number")
                    page_number = int(number) if isinstance(number, int) else page_number
                    break
        return EvidenceRef(
            quote=cleaned[:400],
            section=section_name,
            page_number=page_number,
            source="job_description" if source == "job_description" else "resume",
        )

    def verify(
        self, quotes: Iterable[str], *, source: str = "resume", max_items: int = 3
    ) -> list[EvidenceRef]:
        """Verify a list of quotes, dropping unsupported ones."""
        verified: list[EvidenceRef] = []
        for quote in quotes:
            ref = self.find(quote, source=source)
            if ref is not None and self.claim_quote(ref.quote):
                verified.append(ref)
                if len(verified) >= max_items:
                    break
        return verified

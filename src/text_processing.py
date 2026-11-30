"""Text normalization and deterministic ticket identifiers."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")
_SPACE = re.compile(r"\s+")


def compact_whitespace(value: str) -> str:
    return _SPACE.sub(" ", value).strip()


def normalize_text(value: str) -> str:
    """Normalize text for whole-phrase matching.

    Punctuation becomes spaces, so ``Wi-Fi`` and ``wi fi`` match the same
    configured phrase. Matching is intentionally lexical and deterministic.
    """
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = _NON_ALPHANUMERIC.sub(" ", normalized)
    return compact_whitespace(normalized)


def contains_phrase(normalized_text: str, phrase: str) -> bool:
    """Match a complete normalized phrase, never a partial word."""
    normalized_phrase = normalize_text(phrase)
    if not normalized_phrase:
        return False
    return f" {normalized_phrase} " in f" {normalized_text} "


def make_ticket_id(subject: str, body: str) -> str:
    """Create a stable fallback ID when a ticket does not provide one."""
    digest = hashlib.sha256(f"{subject}\n{body}".encode("utf-8")).hexdigest()
    return f"TKT-{digest[:10].upper()}"


def first_sentence(text: str, limit: int) -> str:
    """Use the first line or sentence as a compact subject fallback."""
    candidate = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not candidate:
        candidate = text.strip()
    candidate = re.split(r"(?<=[.!?])\s+", candidate, maxsplit=1)[0]
    candidate = compact_whitespace(candidate)
    if len(candidate) > limit:
        candidate = candidate[: limit - 3].rstrip() + "..."
    return candidate

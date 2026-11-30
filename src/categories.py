"""Load and validate the school support category catalog."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .config import DEFAULT_CATEGORIES_PATH
from .errors import ValidationError

CATEGORY_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")


def load_categories(path: str | Path | None = None) -> dict:
    categories_path = Path(path) if path is not None else DEFAULT_CATEGORIES_PATH
    try:
        text = categories_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValidationError(
            f"Category file is not valid UTF-8: {categories_path.name}",
        ) from None
    except OSError as exc:
        raise ValidationError(
            f"Could not read category file: {categories_path.name}",
            details=str(exc),
        ) from None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"Category file is not valid JSON: {categories_path.name}",
            details=f"line {exc.lineno}, column {exc.colno}",
        ) from None
    return validate_categories(raw)


def _require_nonempty_string(item: dict, key: str, context: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{context}.{key} must be a non-empty string.")
    return value.strip()


def _require_string_list(
    item: dict,
    key: str,
    context: str,
    *,
    allow_empty: bool = False,
) -> list[str]:
    value = item.get(key)
    if not isinstance(value, list):
        raise ValidationError(f"{context}.{key} must be a list.")
    if not value and not allow_empty:
        raise ValidationError(f"{context}.{key} must not be empty.")
    result: list[str] = []
    for entry in value:
        if not isinstance(entry, str) or not entry.strip():
            raise ValidationError(f"{context}.{key} must contain non-empty strings.")
        result.append(entry.strip())
    return result


def validate_categories(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValidationError("Category file must be a JSON object.")
    for key in ("version", "fallback", "categories"):
        if key not in raw:
            raise ValidationError(f"Category file is missing required key: {key}")

    fallback = raw["fallback"]
    if not isinstance(fallback, dict):
        raise ValidationError("Category fallback must be an object.")
    _require_nonempty_string(fallback, "department", "fallback")
    _require_nonempty_string(fallback, "prompt", "fallback")
    _require_string_list(fallback, "questions", "fallback")

    categories = raw["categories"]
    if not isinstance(categories, list) or not categories:
        raise ValidationError("Category categories must be a non-empty list.")

    seen_ids: set[str] = set()
    for index, category in enumerate(categories):
        context = f"categories[{index}]"
        if not isinstance(category, dict):
            raise ValidationError(f"{context} must be an object.")
        category_id = _require_nonempty_string(category, "id", context)
        if not CATEGORY_ID_RE.fullmatch(category_id):
            raise ValidationError(
                f"{context}.id must be lowercase letters, digits and underscores."
            )
        if category_id in seen_ids:
            raise ValidationError(f"Duplicate category id: {category_id}")
        seen_ids.add(category_id)
        _require_nonempty_string(category, "name", context)
        _require_nonempty_string(category, "department", context)
        _require_nonempty_string(category, "prompt", context)
        _require_string_list(category, "phrases", context)
        _require_string_list(category, "keywords", context)
        _require_string_list(category, "follow_up_questions", context)
        _require_string_list(
            category, "negative_phrases", context, allow_empty=True
        )

    return raw


def category_index(categories: dict) -> dict[str, dict]:
    return {category["id"]: category for category in categories["categories"]}

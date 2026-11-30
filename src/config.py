"""Configuration loading and validation."""

from __future__ import annotations

import json
from pathlib import Path

from .errors import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"
DEFAULT_CATEGORIES_PATH = PROJECT_ROOT / "data" / "categories.json"


def resolve_project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_config(path: str | Path | None = None) -> dict:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    try:
        text = config_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValidationError(
            f"Config file is not valid UTF-8: {config_path.name}",
        ) from None
    except OSError as exc:
        raise ValidationError(
            f"Could not read config file: {config_path.name}",
            details=str(exc),
        ) from None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"Config file is not valid JSON: {config_path.name}",
            details=f"line {exc.lineno}, column {exc.colno}",
        ) from None
    return validate_config(raw)


def _require_object(raw: dict, key: str) -> dict:
    value = raw.get(key)
    if not isinstance(value, dict):
        raise ValidationError(f"Config {key} must be an object.")
    return value


def _require_positive_int(section: dict, key: str, section_name: str) -> int:
    value = section.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValidationError(
            f"Config {section_name}.{key} must be a positive whole number."
        )
    return value


def _require_number(
    section: dict,
    key: str,
    section_name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    value = section.get(key)
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"Config {section_name}.{key} must be a number.")
    number = float(value)
    if minimum is not None and number < minimum:
        raise ValidationError(
            f"Config {section_name}.{key} must be at least {minimum}."
        )
    if maximum is not None and number > maximum:
        raise ValidationError(
            f"Config {section_name}.{key} must be at most {maximum}."
        )
    return number


def validate_config(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValidationError("Config must be a JSON object.")
    for key in ("version", "input", "classification", "routing", "storage"):
        if key not in raw:
            raise ValidationError(f"Config is missing required key: {key}")

    input_config = _require_object(raw, "input")
    for key in (
        "min_body_characters",
        "max_body_characters",
        "max_subject_characters",
        "max_file_characters",
        "max_tickets_per_file",
        "max_requester_characters",
        "max_school_characters",
    ):
        _require_positive_int(input_config, key, "input")
    if input_config["min_body_characters"] >= input_config["max_body_characters"]:
        raise ValidationError(
            "Config input.min_body_characters must be less than max_body_characters."
        )
    extensions = input_config.get("allowed_extensions")
    if not isinstance(extensions, list) or not extensions:
        raise ValidationError("Config input.allowed_extensions must be a non-empty list.")
    if any(
        not isinstance(item, str) or not item.startswith(".") or len(item) < 2
        for item in extensions
    ):
        raise ValidationError("Config allowed extensions must start with a dot.")
    if len({item.lower() for item in extensions}) != len(extensions):
        raise ValidationError("Config allowed_extensions must not contain duplicates.")

    classification = _require_object(raw, "classification")
    _require_number(classification, "phrase_weight", "classification", minimum=1)
    _require_number(classification, "keyword_weight", "classification", minimum=1)
    _require_number(classification, "negative_weight", "classification", maximum=0)
    _require_number(classification, "evidence_scale", "classification", minimum=0.1)
    separation = _require_number(
        classification, "separation_weight", "classification", minimum=0, maximum=1
    )
    evidence = _require_number(
        classification, "evidence_weight", "classification", minimum=0, maximum=1
    )
    if abs((separation + evidence) - 1.0) > 1e-9:
        raise ValidationError(
            "Config classification.separation_weight and evidence_weight must sum to 1."
        )
    auto_threshold = _require_number(
        classification, "auto_route_threshold", "classification", minimum=0, maximum=1
    )
    review_threshold = _require_number(
        classification, "review_threshold", "classification", minimum=0, maximum=1
    )
    if review_threshold >= auto_threshold:
        raise ValidationError(
            "Config review_threshold must be less than auto_route_threshold."
        )
    _require_number(
        classification, "minimum_margin", "classification", minimum=0, maximum=1
    )
    max_followups = _require_positive_int(
        classification, "max_followups", "classification"
    )
    if max_followups > 10:
        raise ValidationError("Config classification.max_followups must be 10 or less.")

    routing = _require_object(raw, "routing")
    review_department = routing.get("review_department")
    if not isinstance(review_department, str) or not review_department.strip():
        raise ValidationError(
            "Config routing.review_department must be a non-empty string."
        )

    storage = _require_object(raw, "storage")
    for key in ("tickets_dir", "event_log"):
        value = storage.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"Config storage.{key} must be a non-empty path string.")

    return raw

"""Parse and validate helpdesk tickets from JSON, text, or Markdown files."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .errors import ParseError
from .text_processing import (
    compact_whitespace,
    first_sentence,
    make_ticket_id,
)

TICKET_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,63}$")
HEADER_SEPARATOR_RE = re.compile(r"^\s*-{3,}\s*$")

ROLE_ALIASES = {
    "student": "student",
    "parent": "parent",
    "guardian": "guardian",
    "parent/guardian": "parent",
    "caregiver": "parent",
    "teacher": "teacher",
    "staff": "staff",
    "staff member": "staff",
    "administrator": "administrator",
    "admin": "administrator",
    "other": "other",
}

CHANNEL_ALIASES = {
    "email": "email",
    "phone": "phone",
    "phone call": "phone",
    "walk in": "walk_in",
    "walk-in": "walk_in",
    "portal": "portal",
    "web": "portal",
    "online": "portal",
    "other": "other",
}

URGENCY_ALIASES = {
    "low": "low",
    "normal": "normal",
    "medium": "normal",
    "high": "high",
    "urgent": "urgent",
    "critical": "urgent",
}

HEADER_ALIASES = {
    "ticket id": "ticket_id",
    "ticket_id": "ticket_id",
    "id": "ticket_id",
    "subject": "subject",
    "title": "subject",
    "requester": "requester_name",
    "requester name": "requester_name",
    "requester_name": "requester_name",
    "name": "requester_name",
    "role": "requester_role",
    "requester role": "requester_role",
    "requester_role": "requester_role",
    "school": "school",
    "location": "school",
    "urgency": "urgency",
    "priority": "urgency",
    "channel": "channel",
    "source": "channel",
    "submitted at": "submitted_at",
    "submitted_at": "submitted_at",
    "date": "submitted_at",
    "body": "body",
    "description": "body",
    "message": "body",
    "text": "body",
}


def parse_ticket_payload(
    raw: dict,
    config: dict,
    source_name: str = "api.json",
) -> dict:
    """Parse a single in-memory ticket using the same validation as files.

    The browser API accepts JSON from a request body instead of a file. This
    wrapper keeps that path on the existing parser rather than duplicating
    field validation in the web layer.
    """
    if not isinstance(raw, dict):
        raise ParseError("Ticket must be a JSON object.", field="ticket")
    return _build_ticket(raw, config, source_name)


def load_ticket_file(path: str | Path, config: dict) -> list[dict]:
    """Load one or more tickets from a supported input file."""
    ticket_path = Path(path)
    extension = ticket_path.suffix.lower()
    allowed = {item.lower() for item in config["input"]["allowed_extensions"]}
    if extension not in allowed:
        raise ParseError(
            f"Unsupported ticket file type: {extension or '(none)'}",
            field="ticket_file",
            details={"allowed_extensions": sorted(allowed)},
        )
    limit = config["input"]["max_file_characters"]
    try:
        with ticket_path.open("r", encoding="utf-8-sig") as handle:
            text = handle.read(limit + 1)
    except FileNotFoundError:
        raise ParseError(
            f"Ticket file not found: {ticket_path.name}",
            field="ticket_file",
        ) from None
    except UnicodeDecodeError:
        raise ParseError(
            f"Ticket file is not valid UTF-8: {ticket_path.name}",
            field="ticket_file",
        ) from None
    except OSError as exc:
        raise ParseError(
            f"Could not read ticket file: {ticket_path.name}",
            field="ticket_file",
            details=str(exc),
        ) from None
    if not text.strip():
        raise ParseError("Ticket file is empty.", field="ticket_file")
    if len(text) > limit:
        raise ParseError(
            f"Ticket file exceeds {limit} characters.",
            field="ticket_file",
        )

    if extension == ".json":
        tickets = _parse_json_tickets(text, ticket_path.name, config)
    else:
        tickets = [_parse_text_ticket(text, ticket_path.name, config)]

    seen: set[str] = set()
    for ticket in tickets:
        key = ticket["ticket_id"].casefold()
        if key in seen:
            raise ParseError(
                f"Duplicate ticket id in file: {ticket['ticket_id']}",
                field="ticket_id",
            )
        seen.add(key)
    return tickets


def _parse_json_tickets(text: str, source_name: str, config: dict) -> list[dict]:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(
            f"Ticket file is not valid JSON: {source_name}",
            details=f"line {exc.lineno}, column {exc.colno}",
        ) from None

    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict) and "tickets" in raw:
        items = raw["tickets"]
        if not isinstance(items, list):
            raise ParseError("JSON 'tickets' value must be a list.", field="tickets")
    elif isinstance(raw, dict):
        items = [raw]
    else:
        raise ParseError(
            "JSON ticket input must be an object or a list of objects.",
            field="ticket_file",
        )

    if not items:
        raise ParseError("No tickets found in JSON file.", field="tickets")
    if len(items) > config["input"]["max_tickets_per_file"]:
        raise ParseError(
            f"Ticket file contains more than {config['input']['max_tickets_per_file']} tickets.",
            field="tickets",
        )
    tickets: list[dict] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ParseError(
                f"Ticket at index {index} must be a JSON object.",
                field="tickets",
            )
        tickets.append(_build_ticket(item, config, source_name))
    return tickets


def _parse_text_ticket(text: str, source_name: str, config: dict) -> dict:
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").strip("\ufeff")
    lines = cleaned.split("\n")
    separator_index = next(
        (index for index, line in enumerate(lines) if HEADER_SEPARATOR_RE.match(line)),
        None,
    )
    if separator_index is not None:
        headers = _parse_header_lines(lines[:separator_index], source_name)
        trailing_body = "\n".join(lines[separator_index + 1 :]).strip()
        if "body" in headers and trailing_body:
            headers["body"] = f"{headers['body']}\n\n{trailing_body}"
        elif "body" not in headers:
            headers["body"] = trailing_body
        return _build_ticket(headers, config, source_name)

    headers, body_start = _leading_headers(lines)
    if headers:
        headers = _parse_header_lines(lines[:body_start], source_name)
        trailing_body = "\n".join(lines[body_start:]).strip()
        if "body" in headers and trailing_body:
            headers["body"] = f"{headers['body']}\n\n{trailing_body}"
        elif "body" not in headers:
            headers["body"] = trailing_body
        return _build_ticket(headers, config, source_name)

    return _build_ticket({"body": cleaned}, config, source_name)


def _leading_headers(lines: list[str]) -> tuple[bool, int]:
    """Return whether a recognizable header block exists and where it ends."""
    saw_header = False
    body_start = 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            if saw_header:
                body_start = index + 1
                break
            continue
        if ":" not in stripped:
            body_start = index
            break
        key = stripped.split(":", 1)[0].strip().casefold()
        if key not in HEADER_ALIASES:
            body_start = index
            break
        saw_header = True
        body_start = index + 1
    return saw_header, body_start


def _parse_header_lines(lines: list[str], source_name: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if ":" not in stripped:
            raise ParseError(
                f"Invalid header line in {source_name}: {stripped[:80]}",
                field="ticket_file",
            )
        key, value = stripped.split(":", 1)
        canonical = HEADER_ALIASES.get(key.strip().casefold())
        if canonical is None:
            raise ParseError(
                f"Unknown ticket header in {source_name}: {key.strip()}",
                field="ticket_file",
            )
        if canonical in headers:
            raise ParseError(
                f"Duplicate ticket header in {source_name}: {key.strip()}",
                field="ticket_file",
            )
        headers[canonical] = value.strip()
    return headers


def _build_ticket(raw: dict, config: dict, source_name: str) -> dict:
    input_config = config["input"]
    body = _text_value(
        raw,
        ("body", "description", "message", "text"),
        "body",
        preserve_whitespace=True,
    )
    if not body:
        raise ParseError("Ticket body is required.", field="body")
    if len(body) < input_config["min_body_characters"]:
        raise ParseError(
            f"Ticket body must be at least {input_config['min_body_characters']} characters.",
            field="body",
        )
    if len(body) > input_config["max_body_characters"]:
        raise ParseError(
            f"Ticket body must be at most {input_config['max_body_characters']} characters.",
            field="body",
        )

    subject = _text_value(raw, ("subject", "title"), "subject")
    if not subject:
        subject = first_sentence(body, input_config["max_subject_characters"])
    subject = compact_whitespace(subject)
    if len(subject) < 3:
        raise ParseError("Ticket subject must be at least 3 characters.", field="subject")
    if len(subject) > input_config["max_subject_characters"]:
        raise ParseError(
            f"Ticket subject must be at most {input_config['max_subject_characters']} characters.",
            field="subject",
        )

    ticket_id = _text_value(raw, ("ticket_id", "id", "ticket id"), "ticket_id")
    if ticket_id:
        ticket_id = ticket_id.upper()
        if not TICKET_ID_RE.fullmatch(ticket_id):
            raise ParseError(
                "Ticket id must be 2-64 characters using letters, digits, hyphens or underscores.",
                field="ticket_id",
            )
    else:
        ticket_id = make_ticket_id(subject, body)

    requester_name = _text_value(
        raw,
        ("requester_name", "requester", "name"),
        "requester_name",
    )
    if len(requester_name) > input_config["max_requester_characters"]:
        raise ParseError(
            f"Requester name must be at most {input_config['max_requester_characters']} characters.",
            field="requester_name",
        )

    school = _text_value(raw, ("school", "location"), "school")
    if len(school) > input_config["max_school_characters"]:
        raise ParseError(
            f"School must be at most {input_config['max_school_characters']} characters.",
            field="school",
        )

    requester_role = _alias_value(
        raw,
        ("requester_role", "role"),
        "requester_role",
        ROLE_ALIASES,
        "other",
    )
    channel = _alias_value(
        raw,
        ("channel", "source"),
        "channel",
        CHANNEL_ALIASES,
        "portal",
    )
    urgency = _alias_value(
        raw,
        ("urgency", "priority"),
        "urgency",
        URGENCY_ALIASES,
        "normal",
    )
    submitted_at = _text_value(
        raw,
        ("submitted_at", "submitted at", "date"),
        "submitted_at",
    )
    if len(submitted_at) > 64:
        raise ParseError("Submitted date must be at most 64 characters.", field="submitted_at")

    return {
        "ticket_id": ticket_id,
        "subject": subject,
        "body": body,
        "requester_name": requester_name,
        "requester_role": requester_role,
        "school": school,
        "urgency": urgency,
        "channel": channel,
        "submitted_at": submitted_at or None,
        "source_file": source_name,
    }


def _text_value(
    raw: dict,
    keys: tuple[str, ...],
    field: str,
    *,
    preserve_whitespace: bool = False,
) -> str:
    for key in keys:
        if key not in raw or raw[key] is None:
            continue
        value = raw[key]
        if not isinstance(value, str):
            raise ParseError(f"Ticket {field} must be a string.", field=field)
        if preserve_whitespace:
            return value.strip()
        return compact_whitespace(value)
    return ""


def _alias_value(
    raw: dict,
    keys: tuple[str, ...],
    field: str,
    aliases: dict[str, str],
    default: str,
) -> str:
    value = _text_value(raw, keys, field).casefold()
    if not value:
        return default
    if value not in aliases:
        allowed = ", ".join(sorted(aliases))
        raise ParseError(
            f"Ticket {field} must be one of: {allowed}.",
            field=field,
        )
    return aliases[value]

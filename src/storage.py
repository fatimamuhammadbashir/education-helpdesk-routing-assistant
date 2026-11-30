"""Ticket record storage and a privacy-conscious JSONL event log."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .config import PROJECT_ROOT, resolve_project_path
from .errors import StorageError
from .ticket_parser import TICKET_ID_RE
from .time_utils import utc_timestamp

_SENSITIVE_EVENT_KEYS = {
    "body",
    "subject",
    "reason",
    "note",
    "question",
    "questions",
    "ticket_body",
}


class TicketStore:
    def __init__(
        self,
        root: str | Path | None = None,
        *,
        tickets_dir: str | Path | None = None,
        event_log: str | Path | None = None,
    ) -> None:
        base = Path(root) if root else PROJECT_ROOT / "var"
        self.root = base
        self.tickets_dir = Path(tickets_dir) if tickets_dir else base / "tickets"
        self.event_log = (
            Path(event_log) if event_log else base / "logs" / "events.jsonl"
        )

    @classmethod
    def from_config(cls, config: dict) -> "TicketStore":
        return cls(
            tickets_dir=resolve_project_path(config["storage"]["tickets_dir"]),
            event_log=resolve_project_path(config["storage"]["event_log"]),
        )

    def ticket_path(self, ticket_id: str) -> Path:
        normalized = _safe_ticket_id(ticket_id)
        return self.tickets_dir / f"{normalized}.json"

    def exists(self, ticket_id: str) -> bool:
        return self.ticket_path(ticket_id).exists()

    def save_ticket(self, record: dict, *, overwrite: bool = False) -> Path:
        validate_record(record)
        ticket_id = record["ticket"]["ticket_id"]
        target = self.ticket_path(ticket_id)
        if target.exists() and not overwrite:
            raise StorageError(
                f"Ticket already exists: {ticket_id}. Use --replace to overwrite it.",
                field="ticket_id",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        try:
            temporary.write_text(
                json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            os.replace(temporary, target)
        except OSError as exc:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
            raise StorageError(
                f"Could not save ticket: {ticket_id}",
                details=str(exc),
            ) from None
        return target

    def load_ticket(self, ticket_id: str) -> dict:
        target = self.ticket_path(ticket_id)
        try:
            text = target.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise StorageError(
                f"Ticket not found: {_safe_ticket_id(ticket_id)}",
                field="ticket_id",
            ) from None
        except OSError as exc:
            raise StorageError(
                f"Could not read ticket: {target.name}",
                details=str(exc),
            ) from None
        try:
            record = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"Ticket file is not valid JSON: {target.name}",
                details=f"line {exc.lineno}, column {exc.colno}",
            ) from None
        validate_record(record)
        return record

    def list_tickets(self) -> list[dict]:
        if not self.tickets_dir.exists():
            return []
        records: list[dict] = []
        for target in sorted(self.tickets_dir.glob("*.json")):
            try:
                text = target.read_text(encoding="utf-8")
                record = json.loads(text)
                validate_record(record)
            except (OSError, json.JSONDecodeError, StorageError) as exc:
                raise StorageError(
                    f"Could not load ticket file: {target.name}",
                    details=str(exc),
                ) from None
            records.append(record)
        records.sort(key=lambda item: (item["processed_at"], item["ticket"]["ticket_id"]))
        return records

    def append_event(self, event: dict) -> None:
        if not isinstance(event, dict):
            raise StorageError("Event must be an object.", field="event")
        if not isinstance(event.get("event"), str) or not event["event"].strip():
            raise StorageError("Event requires a non-empty event name.", field="event")
        safe_event = {
            key: _sanitize_event(value)
            for key, value in event.items()
            if key not in _SENSITIVE_EVENT_KEYS
        }
        safe_event.setdefault("timestamp_utc", utc_timestamp())
        try:
            self.event_log.parent.mkdir(parents=True, exist_ok=True)
            with self.event_log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(safe_event, ensure_ascii=False) + "\n")
        except OSError as exc:
            raise StorageError("Could not write event log.", details=str(exc)) from None

    def read_events(self, limit: int = 20) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise StorageError("Limit must be a positive whole number.", field="limit")
        if not self.event_log.exists():
            return []
        try:
            lines = self.event_log.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise StorageError("Could not read event log.", details=str(exc)) from None
        records: list[dict] = []
        for line in lines:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                records.append(event)
        return records[-limit:]


def _sanitize_event(value: object) -> object:
    """Remove sensitive keys from nested event payloads as well as the top level."""
    if isinstance(value, dict):
        return {
            key: _sanitize_event(item)
            for key, item in value.items()
            if key not in _SENSITIVE_EVENT_KEYS
        }
    if isinstance(value, list):
        return [_sanitize_event(item) for item in value]
    return value


def _safe_ticket_id(ticket_id: str) -> str:
    if not isinstance(ticket_id, str):
        raise StorageError("Ticket id must be a string.", field="ticket_id")
    normalized = ticket_id.strip().upper()
    if not TICKET_ID_RE.fullmatch(normalized):
        raise StorageError(
            "Ticket id must be 2-64 characters using letters, digits, hyphens or underscores.",
            field="ticket_id",
        )
    return normalized


def validate_record(record: dict) -> None:
    if not isinstance(record, dict):
        raise StorageError("Ticket record must be an object.")
    for key in ("ticket", "classification", "route", "review", "follow_up_questions", "history"):
        if key not in record:
            raise StorageError(f"Ticket record is missing key: {key}", field=key)
    ticket = record["ticket"]
    if not isinstance(ticket, dict):
        raise StorageError("Ticket record ticket must be an object.", field="ticket")
    _safe_ticket_id(ticket.get("ticket_id"))
    if not isinstance(ticket.get("body"), str) or not ticket["body"].strip():
        raise StorageError("Ticket record body is missing.", field="ticket.body")
    if not isinstance(record["classification"], dict):
        raise StorageError("Ticket record classification must be an object.")
    if not isinstance(record["route"], dict) or not isinstance(
        record["route"].get("department"), str
    ):
        raise StorageError("Ticket record route is missing a department.")
    if not isinstance(record["review"], dict):
        raise StorageError("Ticket record review must be an object.")
    if not isinstance(record["follow_up_questions"], list):
        raise StorageError("Ticket record follow_up_questions must be a list.")
    if not isinstance(record["history"], list):
        raise StorageError("Ticket record history must be a list.")
    if not isinstance(record.get("processed_at"), str) or not record["processed_at"]:
        raise StorageError("Ticket record is missing processed_at.")

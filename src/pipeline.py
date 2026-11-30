"""End-to-end ticket parsing, classification, review, and override flow."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from pathlib import Path

from .categories import category_index
from .classifier import classify_ticket
from .config import load_config
from .errors import ReviewError, ValidationError
from .followups import build_follow_up_questions
from .routing import build_review_state, build_route
from .storage import TicketStore
from .time_utils import utc_timestamp
from .ticket_parser import load_ticket_file


def process_ticket(
    ticket: dict,
    *,
    config: dict | None = None,
    categories: dict | None = None,
    store: TicketStore | None = None,
    now: datetime | None = None,
    overwrite: bool = False,
) -> tuple[dict, Path]:
    cfg = config or load_config()
    from .categories import load_categories

    category_catalog = categories or load_categories()
    ticket_store = store or TicketStore.from_config(cfg)

    classification = classify_ticket(ticket, category_catalog, cfg)
    route = build_route(ticket, classification, category_catalog, cfg)
    questions = build_follow_up_questions(ticket, classification, category_catalog, cfg)
    review = build_review_state(route)
    processed_at = utc_timestamp(now)
    record = {
        "schema_version": "1.0",
        "ticket": ticket,
        "classification": classification,
        "route": route,
        "follow_up_questions": questions,
        "review": review,
        "override": None,
        "history": [
            {
                "timestamp_utc": processed_at,
                "action": "classified",
                "actor": "system",
                "decision": classification["decision"],
                "category_id": route["category_id"],
                "department": route["department"],
                "confidence": classification["confidence"],
            }
        ],
        "processed_at": processed_at,
    }
    path = ticket_store.save_ticket(record, overwrite=overwrite)
    ticket_store.append_event(
        {
            "timestamp_utc": processed_at,
            "event": "ticket_processed",
            "ticket_id": ticket["ticket_id"],
            "decision": classification["decision"],
            "category_id": route["category_id"],
            "department": route["department"],
            "confidence": classification["confidence"],
            "review_required": route["review_required"],
            "followup_count": len(questions),
            "priority": route["priority"],
        }
    )
    return record, path


def process_ticket_file(
    ticket_path: str | Path,
    *,
    config: dict | None = None,
    categories: dict | None = None,
    store: TicketStore | None = None,
    now: datetime | None = None,
    overwrite: bool = False,
) -> list[dict]:
    cfg = config or load_config()
    from .categories import load_categories

    category_catalog = categories or load_categories()
    ticket_store = store or TicketStore.from_config(cfg)
    tickets = load_ticket_file(ticket_path, cfg)

    if not overwrite:
        for ticket in tickets:
            if ticket_store.exists(ticket["ticket_id"]):
                raise ReviewError(
                    f"Ticket already exists: {ticket['ticket_id']}. "
                    "Use --replace to overwrite it.",
                    field="ticket_id",
                )

    records: list[dict] = []
    for ticket in tickets:
        record, _ = process_ticket(
            ticket,
            config=cfg,
            categories=category_catalog,
            store=ticket_store,
            now=now,
            overwrite=overwrite,
        )
        records.append(record)
    return records


def get_ticket(ticket_id: str, *, store: TicketStore) -> dict:
    return store.load_ticket(ticket_id)


def get_queue(*, store: TicketStore) -> list[dict]:
    records = [
        record
        for record in store.list_tickets()
        if record["review"]["status"] == "pending"
    ]
    priority_order = {"urgent": 0, "high": 1, "normal": 2}
    records.sort(
        key=lambda record: (
            priority_order.get(record["route"].get("priority"), 3),
            record["processed_at"],
            record["ticket"]["ticket_id"],
        )
    )
    return records


def review_ticket(
    ticket_id: str,
    *,
    category_id: str,
    reviewer: str,
    note: str = "",
    config: dict | None = None,
    categories: dict | None = None,
    store: TicketStore | None = None,
    now: datetime | None = None,
) -> tuple[dict, Path]:
    cfg = config or load_config()
    from .categories import load_categories

    category_catalog = categories or load_categories()
    ticket_store = store or TicketStore.from_config(cfg)
    _validate_actor(reviewer, "reviewer")
    _validate_note(note)
    category = _category_or_error(category_id, category_catalog)
    record = ticket_store.load_ticket(ticket_id)
    review = record["review"]
    if not review.get("required") or review.get("status") != "pending":
        raise ReviewError(
            "Ticket is not waiting for human review.",
            field="ticket_id",
        )

    previous = deepcopy(record["route"])
    resolved_at = utc_timestamp(now)
    record["route"] = {
        "category_id": category["id"],
        "category_name": category["name"],
        "department": category["department"],
        "status": "reviewed",
        "source": "human_review",
        "suggested_category_id": previous.get("suggested_category_id"),
        "suggested_department": previous.get("suggested_department"),
        "review_required": False,
        "priority": previous.get("priority", "normal"),
        "route_reason": (
            f"Human review by {reviewer.strip()} selected {category['name']}."
        ),
    }
    record["review"] = {
        "required": True,
        "status": "resolved",
        "reviewer": reviewer.strip(),
        "note": note.strip(),
        "resolved_at": resolved_at,
    }
    record["history"].append(
        {
            "timestamp_utc": resolved_at,
            "action": "reviewed",
            "actor": reviewer.strip(),
            "previous_department": previous.get("department"),
            "category_id": category["id"],
            "department": category["department"],
            "note": note.strip(),
        }
    )
    path = ticket_store.save_ticket(record, overwrite=True)
    ticket_store.append_event(
        {
            "timestamp_utc": resolved_at,
            "event": "ticket_reviewed",
            "ticket_id": record["ticket"]["ticket_id"],
            "category_id": category["id"],
            "department": category["department"],
            "reviewer": reviewer.strip(),
        }
    )
    return record, path


def override_ticket(
    ticket_id: str,
    *,
    category_id: str,
    reviewer: str,
    reason: str,
    config: dict | None = None,
    categories: dict | None = None,
    store: TicketStore | None = None,
    now: datetime | None = None,
) -> tuple[dict, Path]:
    cfg = config or load_config()
    from .categories import load_categories

    category_catalog = categories or load_categories()
    ticket_store = store or TicketStore.from_config(cfg)
    _validate_actor(reviewer, "reviewer")
    _validate_reason(reason)
    category = _category_or_error(category_id, category_catalog)
    record = ticket_store.load_ticket(ticket_id)
    previous = deepcopy(record["route"])
    overridden_at = utc_timestamp(now)
    override = {
        "previous_category_id": previous.get("category_id"),
        "previous_department": previous.get("department"),
        "previous_status": previous.get("status"),
        "new_category_id": category["id"],
        "new_department": category["department"],
        "reviewer": reviewer.strip(),
        "reason": reason.strip(),
        "overridden_at": overridden_at,
    }
    record["route"] = {
        "category_id": category["id"],
        "category_name": category["name"],
        "department": category["department"],
        "status": "overridden",
        "source": "manual_override",
        "suggested_category_id": category["id"],
        "suggested_department": category["department"],
        "review_required": False,
        "priority": previous.get("priority", "normal"),
        "route_reason": (
            f"Manual override by {reviewer.strip()} to {category['name']}."
        ),
    }
    record["override"] = override
    if record["review"].get("status") == "pending":
        record["review"] = {
            "required": True,
            "status": "resolved",
            "reviewer": reviewer.strip(),
            "note": "Resolved by manual override.",
            "resolved_at": overridden_at,
        }
    record["history"].append(
        {
            "timestamp_utc": overridden_at,
            "action": "overridden",
            "actor": reviewer.strip(),
            "previous_department": previous.get("department"),
            "category_id": category["id"],
            "department": category["department"],
            "reason": reason.strip(),
        }
    )
    path = ticket_store.save_ticket(record, overwrite=True)
    ticket_store.append_event(
        {
            "timestamp_utc": overridden_at,
            "event": "ticket_overridden",
            "ticket_id": record["ticket"]["ticket_id"],
            "previous_department": previous.get("department"),
            "new_department": category["department"],
            "category_id": category["id"],
            "reviewer": reviewer.strip(),
            "reason_provided": True,
        }
    )
    return record, path


def route_summary(records: list[dict]) -> dict:
    summary = {
        "total": len(records),
        "auto_route": 0,
        "needs_review": 0,
        "needs_followup": 0,
    }
    for record in records:
        decision = record["classification"]["decision"]
        summary[decision] = summary.get(decision, 0) + 1
    return summary


def _category_or_error(category_id: str, categories: dict) -> dict:
    if not isinstance(category_id, str) or not category_id.strip():
        raise ValidationError("Category id is required.", field="category")
    index = category_index(categories)
    category = index.get(category_id.strip().lower())
    if category is None:
        allowed = ", ".join(sorted(index))
        raise ValidationError(
            f"Unknown category: {category_id}. Choose one of: {allowed}.",
            field="category",
        )
    return category


def _validate_actor(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field.capitalize()} is required.", field=field)
    if len(value.strip()) > 120:
        raise ValidationError(
            f"{field.capitalize()} must be at most 120 characters.",
            field=field,
        )


def _validate_note(note: str) -> None:
    if not isinstance(note, str):
        raise ValidationError("Review note must be text.", field="note")
    if len(note.strip()) > 500:
        raise ValidationError("Review note must be at most 500 characters.", field="note")


def _validate_reason(reason: str) -> None:
    if not isinstance(reason, str) or len(reason.strip()) < 3:
        raise ValidationError(
            "A manual override requires a reason of at least 3 characters.",
            field="reason",
        )
    if len(reason.strip()) > 500:
        raise ValidationError("Override reason must be at most 500 characters.", field="reason")

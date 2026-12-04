"""Application service used by the browser API.

The deterministic parser, classifier, routing, review, override and storage
modules are reused unchanged. This layer only assembles a service instance and
turns saved records into the compact shapes the browser interface needs.
"""

from __future__ import annotations

from pathlib import Path

from . import __version__
from .categories import load_categories
from .config import DEFAULT_CATEGORIES_PATH, DEFAULT_CONFIG_PATH, PROJECT_ROOT, load_config
from .errors import ParseError, ReviewError, ValidationError
from .pipeline import (
    get_queue,
    override_ticket,
    process_ticket,
    review_ticket,
    route_summary,
)
from .storage import TicketStore
from .ticket_parser import (
    CHANNEL_ALIASES,
    ROLE_ALIASES,
    URGENCY_ALIASES,
    load_ticket_file,
    parse_ticket_payload,
)

SERVICE_NAME = "education-helpdesk-routing"
APP_NAME = "Triage Desk"
DEFAULT_SAMPLES_DIR = PROJECT_ROOT / "data" / "tickets"
MAX_BATCH_ITEMS = 25


class HelpdeskService:
    """Thin application boundary around the existing routing engine."""

    def __init__(
        self,
        *,
        config: dict,
        categories: dict,
        store: TicketStore,
        samples_dir: str | Path | None = None,
    ) -> None:
        self.config = config
        self.categories = categories
        self.store = store
        self.samples_dir = (
            Path(samples_dir) if samples_dir else DEFAULT_SAMPLES_DIR
        )

    def health(self) -> dict:
        return {
            "status": "ok",
            "service": SERVICE_NAME,
            "name": APP_NAME,
            "version": __version__,
            "counts": self.counts(),
        }

    def counts(self) -> dict:
        records = self.store.list_tickets()
        summary = route_summary(records)
        return {
            "tickets": summary["total"],
            "pending_review": sum(
                1
                for record in records
                if record["review"]["status"] == "pending"
            ),
            "auto_route": summary["auto_route"],
            "needs_review": summary["needs_review"],
            "needs_followup": summary["needs_followup"],
            "events": len(self.store.read_events(1_000_000)),
        }

    def meta(self) -> dict:
        classification = self.config["classification"]
        input_config = self.config["input"]
        return {
            "service": SERVICE_NAME,
            "name": APP_NAME,
            "version": __version__,
            "input": {
                "min_body_characters": input_config["min_body_characters"],
                "max_body_characters": input_config["max_body_characters"],
                "max_subject_characters": input_config["max_subject_characters"],
                "max_file_characters": input_config["max_file_characters"],
                "max_tickets_per_file": input_config["max_tickets_per_file"],
                "max_batch_items": min(
                    MAX_BATCH_ITEMS, input_config["max_tickets_per_file"]
                ),
                "max_requester_characters": input_config["max_requester_characters"],
                "max_school_characters": input_config["max_school_characters"],
                "allowed_extensions": input_config["allowed_extensions"],
                "requester_roles": sorted(set(ROLE_ALIASES.values())),
                "channels": sorted(set(CHANNEL_ALIASES.values())),
                "urgencies": sorted(set(URGENCY_ALIASES.values())),
            },
            "classification": {
                "phrase_weight": classification["phrase_weight"],
                "keyword_weight": classification["keyword_weight"],
                "negative_weight": classification["negative_weight"],
                "evidence_scale": classification["evidence_scale"],
                "separation_weight": classification["separation_weight"],
                "evidence_weight": classification["evidence_weight"],
                "auto_route_threshold": classification["auto_route_threshold"],
                "review_threshold": classification["review_threshold"],
                "minimum_margin": classification["minimum_margin"],
                "max_followups": classification["max_followups"],
                "formula": (
                    f"confidence = {classification['separation_weight']:g} * "
                    "category_separation + "
                    f"{classification['evidence_weight']:g} * "
                    f"min(1, top_score / {classification['evidence_scale']:g})"
                ),
            },
            "routing": {
                "review_department": self.config["routing"]["review_department"],
                "fallback_department": self.categories["fallback"]["department"],
            },
            "categories": {
                "count": len(self.categories["categories"]),
                "ids": [item["id"] for item in self.categories["categories"]],
            },
            "samples": self.samples(),
            "counts": self.counts(),
        }

    def category_catalog(self) -> dict:
        return self.categories

    def samples(self) -> list[dict]:
        samples: list[dict] = []
        for filename, group in (
            ("sample_tickets.json", "clear"),
            ("uncertain_tickets.json", "uncertain"),
        ):
            path = self.samples_dir / filename
            if not path.exists():
                continue
            try:
                tickets = load_ticket_file(path, self.config)
            except (OSError, ValidationError, ParseError):
                continue
            for ticket in tickets:
                samples.append(
                    {
                        "group": group,
                        "ticket_id": ticket["ticket_id"],
                        "subject": ticket["subject"],
                        "body": ticket["body"],
                        "requester_name": ticket["requester_name"],
                        "requester_role": ticket["requester_role"],
                        "school": ticket["school"],
                        "urgency": ticket["urgency"],
                        "channel": ticket["channel"],
                        "submitted_at": ticket["submitted_at"],
                    }
                )
        return samples

    def create_tickets(
        self,
        payload: object,
        *,
        now=None,
    ) -> list[dict]:
        raw_items = _extract_ticket_items(payload)
        limit = min(
            MAX_BATCH_ITEMS, self.config["input"]["max_tickets_per_file"]
        )
        if len(raw_items) > limit:
            raise ValidationError(
                f"A request may contain at most {limit} tickets.",
                field="tickets",
            )

        tickets = [
            parse_ticket_payload(item, self.config, "api.json")
            for item in raw_items
        ]
        seen: set[str] = set()
        for ticket in tickets:
            key = ticket["ticket_id"].casefold()
            if key in seen:
                raise ParseError(
                    f"Duplicate ticket id in request: {ticket['ticket_id']}",
                    field="ticket_id",
                )
            seen.add(key)
            if self.store.exists(ticket["ticket_id"]):
                raise ReviewError(
                    f"Ticket already exists: {ticket['ticket_id']}.",
                    field="ticket_id",
                )

        records: list[dict] = []
        for ticket in tickets:
            record, _ = process_ticket(
                ticket,
                config=self.config,
                categories=self.categories,
                store=self.store,
                now=now,
            )
            records.append(record)
        return records

    def list_tickets(self, limit: int) -> tuple[list[dict], int]:
        records = self.store.list_tickets()
        records.reverse()
        return records[:limit], len(records)

    def get_ticket(self, ticket_id: str) -> dict:
        return self.store.load_ticket(ticket_id)

    def queue(self) -> list[dict]:
        return get_queue(store=self.store)

    def review(
        self,
        ticket_id: str,
        *,
        category_id: str,
        reviewer: str,
        note: str = "",
    ) -> dict:
        record, _ = review_ticket(
            ticket_id,
            category_id=category_id,
            reviewer=reviewer,
            note=note,
            config=self.config,
            categories=self.categories,
            store=self.store,
        )
        return record

    def override(
        self,
        ticket_id: str,
        *,
        category_id: str,
        reviewer: str,
        reason: str,
    ) -> dict:
        record, _ = override_ticket(
            ticket_id,
            category_id=category_id,
            reviewer=reviewer,
            reason=reason,
            config=self.config,
            categories=self.categories,
            store=self.store,
        )
        return record

    def events(self, limit: int) -> list[dict]:
        return self.store.read_events(limit)


def build_service(
    *,
    store_root: str | Path | None = None,
    config_path: str | Path | None = None,
    categories_path: str | Path | None = None,
    samples_dir: str | Path | None = None,
) -> HelpdeskService:
    config = load_config(config_path or DEFAULT_CONFIG_PATH)
    categories = load_categories(categories_path or DEFAULT_CATEGORIES_PATH)
    store = TicketStore(store_root) if store_root else TicketStore.from_config(config)
    return HelpdeskService(
        config=config,
        categories=categories,
        store=store,
        samples_dir=samples_dir,
    )


def ticket_summary(record: dict) -> dict:
    """Return the list/queue projection of a saved ticket record."""
    ticket = record["ticket"]
    classification = record["classification"]
    route = record["route"]
    suggested = classification.get("suggested_category") or {}
    return {
        "ticket_id": ticket["ticket_id"],
        "subject": ticket["subject"],
        "body_preview": _short(ticket["body"], 180),
        "requester_name": ticket["requester_name"],
        "school": ticket["school"],
        "urgency": ticket["urgency"],
        "channel": ticket["channel"],
        "submitted_at": ticket["submitted_at"],
        "processed_at": record["processed_at"],
        "decision": classification["decision"],
        "confidence": classification["confidence"],
        "confidence_label": classification["confidence_label"],
        "margin": classification["margin"],
        "review_required": classification["review_required"],
        "category_id": route.get("category_id"),
        "category_name": route.get("category_name"),
        "department": route.get("department"),
        "route_status": route.get("status"),
        "route_source": route.get("source"),
        "suggested_category_id": route.get("suggested_category_id"),
        "suggested_category_name": suggested.get("category_name"),
        "suggested_department": route.get("suggested_department"),
        "priority": route.get("priority", "normal"),
        "review_status": record["review"]["status"],
        "followup_count": len(record["follow_up_questions"]),
        "overridden": bool(record.get("override")),
    }


def _extract_ticket_items(payload: object) -> list[dict]:
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        if "tickets" in payload:
            items = payload["tickets"]
            if not isinstance(items, list):
                raise ValidationError(
                    "The 'tickets' value must be a list.", field="tickets"
                )
        else:
            items = [payload]
    else:
        raise ValidationError(
            "Request body must be a ticket object or a list of tickets.",
            field="tickets",
        )
    if not items:
        raise ValidationError("At least one ticket is required.", field="tickets")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ParseError(
                f"Ticket at index {index} must be a JSON object.",
                field="tickets",
            )
    return items


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "..."


__all__ = [
    "HelpdeskService",
    "build_service",
    "ticket_summary",
    "SERVICE_NAME",
    "APP_NAME",
]

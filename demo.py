"""Run a deterministic end-to-end demonstration of the routing assistant."""

from __future__ import annotations

import tempfile
from datetime import datetime, timezone
from pathlib import Path

from src.categories import load_categories
from src.config import load_config
from src.pipeline import (
    get_queue,
    override_ticket,
    process_ticket_file,
    review_ticket,
    route_summary,
)
from src.storage import TicketStore
from src.ticket_parser import load_ticket_file

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs" / "demo_transcript.md"
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def build_transcript() -> list[str]:
    lines: list[str] = []

    def emit(text: str = "") -> None:
        lines.append(text)

    config = load_config()
    categories = load_categories()

    with tempfile.TemporaryDirectory(prefix="helpdesk-demo-") as temp:
        store = TicketStore(Path(temp) / "var")

        emit("Education Helpdesk Routing Assistant - Demo")
        emit("=" * 51)
        emit("Deterministic category prompts, confidence routing and human review.")
        emit()

        emit("1. Category prompts and departments")
        emit("-" * 51)
        for category in categories["categories"][:4]:
            emit(f"{category['name']} -> {category['department']}")
            emit(f"  Prompt: {category['prompt']}")
        emit(
            f"... plus {len(categories['categories']) - 4} more categories "
            f"and the {categories['fallback']['department']} fallback."
        )
        emit()

        text_ticket = load_ticket_file(
            ROOT / "data" / "tickets" / "sample_ticket.txt", config
        )[0]
        emit("2. Parse a text ticket")
        emit("-" * 51)
        emit(
            f"Parsed {text_ticket['ticket_id']}: {text_ticket['subject']} "
            f"({text_ticket['school']})"
        )
        emit()

        clear_records = process_ticket_file(
            ROOT / "data" / "tickets" / "sample_tickets.json",
            config=config,
            categories=categories,
            store=store,
            now=FIXED_NOW,
        )
        clear_summary = route_summary(clear_records)
        emit("3. Route clear tickets")
        emit("-" * 51)
        emit(
            "Processed {total} clear tickets: auto_route={auto_route}; "
            "needs_review={needs_review}; needs_followup={needs_followup}".format(
                **clear_summary
            )
        )
        for ticket_id in ("TKT-1001", "TKT-1004", "TKT-1005", "TKT-1014"):
            record = next(
                item for item in clear_records if item["ticket"]["ticket_id"] == ticket_id
            )
            classification = record["classification"]
            route = record["route"]
            emit(
                f"{ticket_id}: {route['category_name']} -> {route['department']} "
                f"(confidence {classification['confidence']:.3f})"
            )
        emit()

        uncertain_records = process_ticket_file(
            ROOT / "data" / "tickets" / "uncertain_tickets.json",
            config=config,
            categories=categories,
            store=store,
            now=FIXED_NOW,
        )
        uncertain_summary = route_summary(uncertain_records)
        emit("4. Safe fallback for uncertain tickets")
        emit("-" * 51)
        emit(
            "Processed {total} uncertain tickets: auto_route={auto_route}; "
            "needs_review={needs_review}; needs_followup={needs_followup}".format(
                **uncertain_summary
            )
        )
        for ticket_id in ("TKT-2001", "TKT-2002", "TKT-2003"):
            record = next(
                item for item in uncertain_records if item["ticket"]["ticket_id"] == ticket_id
            )
            classification = record["classification"]
            route = record["route"]
            emit(
                f"{ticket_id}: {classification['decision']} "
                f"(confidence {classification['confidence']:.3f}) -> {route['department']}"
            )
            emit(f"  {classification['explanation']}")
            for question in record["follow_up_questions"]:
                emit(f"  Follow-up: {question}")
        emit()

        queue = get_queue(store=store)
        emit("5. Human review queue")
        emit("-" * 51)
        emit(f"Queue before review: {len(queue)} pending")
        for record in queue:
            emit(
                f"  {record['ticket']['ticket_id']} "
                f"[{record['route']['priority']}] "
                f"suggested: {record['route'].get('suggested_department') or 'none'}"
            )
        reviewed, _ = review_ticket(
            "TKT-2003",
            category_id="attendance",
            reviewer="Helpdesk Lead",
            note="Confirmed the attendance letter is the primary request.",
            config=config,
            categories=categories,
            store=store,
            now=FIXED_NOW,
        )
        emit(
            f"Resolved TKT-2003 -> {reviewed['route']['department']} "
            f"({reviewed['route']['status']})"
        )
        emit(f"Queue after review: {len(get_queue(store=store))} pending")
        emit()

        overridden, _ = override_ticket(
            "TKT-1014",
            category_id="facilities",
            reviewer="Facilities Lead",
            reason="The projector installation is a room repair, not an account issue.",
            config=config,
            categories=categories,
            store=store,
            now=FIXED_NOW,
        )
        emit("6. Manual override")
        emit("-" * 51)
        emit(
            f"TKT-1014 previous route: "
            f"{overridden['override']['previous_department']}"
        )
        emit(
            f"TKT-1014 new route: {overridden['route']['department']} "
            f"({overridden['route']['status']})"
        )
        emit(f"Reason recorded: {overridden['override']['reason']}")
        emit()

        events = store.read_events(100)
        emit("7. Privacy-safe audit trail")
        emit("-" * 51)
        emit(f"Events recorded: {len(events)}")
        for event in events[-6:]:
            emit(
                f"  {event.get('event')} | "
                f"{event.get('ticket_id') or event.get('new_department', '')}"
            )
        log_text = store.event_log.read_text(encoding="utf-8")
        emit(
            "Raw ticket body present in event log: "
            f"{'yes' if 'Chromebook will not connect' in log_text else 'no'}"
        )
        emit()

        emit("Demo complete: clear routes, follow-up fallback, review and override.")
        emit("All runtime files were written to a temporary directory.")

    return lines


def main() -> int:
    lines = build_transcript()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Command line interface for the education helpdesk routing assistant."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .categories import load_categories
from .config import load_config
from .errors import AppError
from .pipeline import (
    get_queue,
    get_ticket,
    override_ticket,
    process_ticket_file,
    review_ticket,
    route_summary,
)
from .storage import TicketStore
from .ticket_parser import load_ticket_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="helpdesk",
        description="Route school support tickets with deterministic confidence scoring.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="Path to a JSON config file.")
    common.add_argument("--root", help="Override the runtime directory for tickets and logs.")
    common.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    subparsers.add_parser(
        "categories",
        parents=[common],
        help="Show category prompts, departments, and follow-up questions.",
    )

    parse = subparsers.add_parser(
        "parse",
        parents=[common],
        help="Parse a ticket file without classifying it.",
    )
    parse.add_argument("ticket_file", help="Path to a .json, .txt, or .md ticket file.")

    route = subparsers.add_parser(
        "route",
        parents=[common],
        help="Parse, classify, and save one or more tickets.",
    )
    route.add_argument("ticket_file", help="Path to a .json, .txt, or .md ticket file.")
    route.add_argument(
        "--replace",
        action="store_true",
        help="Replace existing saved tickets with the same IDs.",
    )

    show = subparsers.add_parser(
        "show",
        parents=[common],
        help="Show one saved ticket record.",
    )
    show.add_argument("ticket_id", help="Ticket id, for example TKT-1001.")

    subparsers.add_parser(
        "queue",
        parents=[common],
        help="List tickets waiting for human review.",
    )

    review = subparsers.add_parser(
        "review",
        parents=[common],
        help="Resolve an uncertain ticket through human review.",
    )
    review.add_argument("ticket_id", help="Ticket id.")
    review.add_argument("--category", required=True, help="Final category id.")
    review.add_argument("--reviewer", required=True, help="Reviewer name.")
    review.add_argument("--note", default="", help="Optional review note.")

    override = subparsers.add_parser(
        "override",
        parents=[common],
        help="Manually override the department route and record the reason.",
    )
    override.add_argument("ticket_id", help="Ticket id.")
    override.add_argument("--category", required=True, help="New category id.")
    override.add_argument("--reviewer", required=True, help="Reviewer name.")
    override.add_argument("--reason", required=True, help="Reason for the override.")

    events = subparsers.add_parser(
        "events",
        parents=[common],
        help="Show recent privacy-safe audit events.",
    )
    events.add_argument("--limit", type=int, default=20, help="Number of events to show.")

    serve_ui = subparsers.add_parser(
        "serve-ui",
        parents=[common],
        help="Serve the Triage Desk browser app and local JSON API.",
    )
    serve_ui.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface for the local server (default: 127.0.0.1).",
    )
    serve_ui.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for the local server (default: 8000).",
    )
    serve_ui.add_argument(
        "--static-dir",
        help="Directory containing the built frontend (default: frontend/dist).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except AppError as exc:
        if getattr(args, "json", False):
            print(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error [{exc.code}]: {exc.message}", file=sys.stderr)
            if exc.field:
                print(f"Field: {exc.field}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    categories = load_categories()

    if args.command == "categories":
        if args.json:
            _print_json(categories)
        else:
            _print_categories(categories)
        return 0

    if args.command == "parse":
        tickets = load_ticket_file(args.ticket_file, config)
        if args.json:
            _print_json({"count": len(tickets), "tickets": tickets})
        else:
            print(f"Parsed {len(tickets)} ticket(s).")
            for ticket in tickets:
                _print_parsed_ticket(ticket)
        return 0

    store = TicketStore(args.root) if args.root else TicketStore.from_config(config)

    if args.command == "serve-ui":
        if args.port < 1 or args.port > 65535:
            raise AppError("Port must be between 1 and 65535.", field="port")
        from .service import HelpdeskService
        from .web_server import run_web_server

        service = HelpdeskService(
            config=config,
            categories=categories,
            store=store,
        )
        return run_web_server(
            service,
            host=args.host,
            port=args.port,
            static_dir=args.static_dir,
        )

    if args.command == "route":
        records = process_ticket_file(
            args.ticket_file,
            config=config,
            categories=categories,
            store=store,
            overwrite=args.replace,
        )
        summary = route_summary(records)
        if args.json:
            _print_json(
                {
                    "summary": summary,
                    "tickets": [
                        {
                            "record": record,
                            "path": str(store.ticket_path(record["ticket"]["ticket_id"])),
                        }
                        for record in records
                    ],
                }
            )
        else:
            print(
                "Processed {total} ticket(s): auto_route={auto_route}; "
                "needs_review={needs_review}; needs_followup={needs_followup}".format(
                    **summary
                )
            )
            for record in records:
                _print_route_summary(
                    record,
                    store.ticket_path(record["ticket"]["ticket_id"]),
                )
        return 0

    if args.command == "show":
        record = get_ticket(args.ticket_id, store=store)
        if args.json:
            _print_json(record)
        else:
            _print_record(record, store.ticket_path(record["ticket"]["ticket_id"]))
        return 0

    if args.command == "queue":
        records = get_queue(store=store)
        if args.json:
            _print_json(
                {
                    "count": len(records),
                    "tickets": [
                        {
                            "record": record,
                            "path": str(store.ticket_path(record["ticket"]["ticket_id"])),
                        }
                        for record in records
                    ],
                }
            )
        else:
            print(f"Review queue: {len(records)} pending")
            for record in records:
                _print_queue_item(record)
        return 0

    if args.command == "review":
        record, path = review_ticket(
            args.ticket_id,
            category_id=args.category,
            reviewer=args.reviewer,
            note=args.note,
            config=config,
            categories=categories,
            store=store,
        )
        if args.json:
            _print_json(record)
        else:
            print(f"Reviewed ticket: {record['ticket']['ticket_id']}")
            print(f"Route: {record['route']['department']}")
            print(f"Reviewer: {record['review']['reviewer']}")
            print(f"Saved: {path}")
        return 0

    if args.command == "override":
        record, path = override_ticket(
            args.ticket_id,
            category_id=args.category,
            reviewer=args.reviewer,
            reason=args.reason,
            config=config,
            categories=categories,
            store=store,
        )
        if args.json:
            _print_json(record)
        else:
            override = record["override"]
            print(f"Overrode ticket: {record['ticket']['ticket_id']}")
            print(f"Previous route: {override['previous_department']}")
            print(f"New route: {record['route']['department']}")
            print(f"Reviewer: {override['reviewer']}")
            print(f"Saved: {path}")
        return 0

    if args.command == "events":
        records = store.read_events(args.limit)
        if args.json:
            _print_json(
                {
                    "event_log": str(store.event_log),
                    "count": len(records),
                    "events": records,
                }
            )
        else:
            print(f"Event log: {store.event_log}")
            if not records:
                print("No events.")
            for event in records:
                details = [
                    f"{key}={event[key]}"
                    for key in (
                        "ticket_id",
                        "decision",
                        "category_id",
                        "department",
                        "new_department",
                        "reviewer",
                    )
                    if event.get(key)
                ]
                print(
                    f"- {event.get('event')} [{event.get('timestamp_utc')}] "
                    f"{' '.join(details)}"
                )
        return 0

    raise AppError(f"Unknown command: {args.command}")


def _print_categories(categories: dict) -> None:
    print("School support categories")
    for category in categories["categories"]:
        print(
            f"- {category['id']}: {category['name']} -> {category['department']}"
        )
        print(f"  Prompt: {category['prompt']}")
        print(
            f"  Signals: {len(category['phrases'])} phrases, "
            f"{len(category['keywords'])} keywords, "
            f"{len(category['negative_phrases'])} negative phrases"
        )
    fallback = categories["fallback"]
    print(f"- fallback: {fallback['department']}")
    print(f"  Prompt: {fallback['prompt']}")


def _print_parsed_ticket(ticket: dict) -> None:
    print()
    print(f"Ticket: {ticket['ticket_id']}")
    print(f"Subject: {ticket['subject']}")
    print(
        f"Requester: {ticket['requester_name'] or '(not supplied)'} "
        f"({ticket['requester_role']})"
    )
    print(f"School: {ticket['school'] or '(not supplied)'}")
    print(f"Urgency: {ticket['urgency']} | Channel: {ticket['channel']}")
    print(f"Body: {_short(ticket['body'], 240)}")


def _print_route_summary(record: dict, path: Path) -> None:
    ticket = record["ticket"]
    classification = record["classification"]
    route = record["route"]
    print()
    print(f"Ticket: {ticket['ticket_id']} | priority={route['priority']}")
    print(f"Subject: {_short(ticket['subject'], 120)}")
    print(
        f"Decision: {classification['decision']} | "
        f"confidence={classification['confidence']:.3f} | "
        f"margin={classification['margin']:.3f}"
    )
    if route["category_name"]:
        print(f"Route: {route['category_name']} -> {route['department']}")
    else:
        suggestion = route.get("suggested_department") or "none"
        print(f"Route: {route['department']} (suggested: {suggestion})")
    print(f"Review: {record['review']['status']}")
    signals = classification["scores"][0]["matched_signals"]
    if signals:
        print(
            "Signals: "
            + "; ".join(
                f"{signal['kind']} '{signal['text']}' ({signal['weight']:+d})"
                for signal in signals
            )
        )
    if record["follow_up_questions"]:
        print("Follow-up questions:")
        for index, question in enumerate(record["follow_up_questions"], start=1):
            print(f"  {index}. {question}")
    print(f"Saved: {path}")


def _print_record(record: dict, path: Path) -> None:
    ticket = record["ticket"]
    classification = record["classification"]
    route = record["route"]
    print(f"Ticket: {ticket['ticket_id']}")
    print(f"Subject: {ticket['subject']}")
    print(f"Body: {ticket['body']}")
    print(
        f"Decision: {classification['decision']} | "
        f"confidence={classification['confidence']:.3f} | "
        f"margin={classification['margin']:.3f}"
    )
    print(f"Explanation: {classification['explanation']}")
    if route["category_name"]:
        print(f"Route: {route['category_name']} -> {route['department']}")
    else:
        print(f"Route: {route['department']}")
        if route.get("suggested_department"):
            print(f"Suggested route: {route['suggested_department']}")
    print(f"Review: {record['review']['status']}")
    if record["follow_up_questions"]:
        print("Follow-up questions:")
        for index, question in enumerate(record["follow_up_questions"], start=1):
            print(f"  {index}. {question}")
    print("Category scores:")
    for score in classification["scores"]:
        print(
            f"  {score['category_id']}: score={score['score']} "
            f"share={score['share']:.3f}"
        )
    if record.get("override"):
        override = record["override"]
        print(f"Override: {override['previous_department']} -> {override['new_department']}")
        print(f"Reason: {override['reason']}")
    print(f"Saved: {path}")


def _print_queue_item(record: dict) -> None:
    route = record["route"]
    print(
        f"- {record['ticket']['ticket_id']} [{route.get('priority', 'normal')}] "
        f"{record['ticket']['subject']}"
    )
    print(
        f"  Decision: {record['classification']['decision']} "
        f"(confidence {record['classification']['confidence']:.3f}); "
        f"suggested: {route.get('suggested_department') or 'none'}"
    )


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "..."


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


if __name__ == "__main__":
    raise SystemExit(main())

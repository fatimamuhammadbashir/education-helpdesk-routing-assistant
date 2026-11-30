"""Shared test fixtures for the helpdesk routing assistant."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.categories import load_categories
from src.config import load_config
from src.pipeline import process_ticket, process_ticket_file
from src.storage import TicketStore

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TICKETS = PROJECT_ROOT / "data" / "tickets"
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


class TempProjectCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.config = load_config()
        self.categories = load_categories()
        self.store = TicketStore(self.tmp / "var")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def write_json(self, name: str, payload: object) -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    def write_text(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def process(self, ticket: dict, *, overwrite: bool = False):
        return process_ticket(
            ticket,
            config=self.config,
            categories=self.categories,
            store=self.store,
            now=FIXED_NOW,
            overwrite=overwrite,
        )

    def process_file(self, path: Path, *, overwrite: bool = False) -> list[dict]:
        return process_ticket_file(
            path,
            config=self.config,
            categories=self.categories,
            store=self.store,
            now=FIXED_NOW,
            overwrite=overwrite,
        )

    def sample_ticket(self, ticket_id: str, file_name: str = "sample_tickets.json") -> dict:
        from src.ticket_parser import load_ticket_file

        tickets = load_ticket_file(TICKETS / file_name, self.config)
        for ticket in tickets:
            if ticket["ticket_id"] == ticket_id:
                return ticket
        raise AssertionError(f"Missing sample ticket: {ticket_id}")


def make_ticket(
    *,
    ticket_id: str = "TKT-TEST-001",
    subject: str = "School Chromebook will not connect to Wi-Fi",
    body: str = "The school Chromebook will not connect to the Wi-Fi network.",
    **overrides: object,
) -> dict:
    ticket = {
        "ticket_id": ticket_id,
        "subject": subject,
        "body": body,
        "requester_name": "Test Parent",
        "requester_role": "parent",
        "school": "Test School",
        "urgency": "normal",
        "channel": "portal",
        "submitted_at": None,
        "source_file": "test.json",
    }
    ticket.update(overrides)
    return ticket

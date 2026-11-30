from __future__ import annotations

import copy
import json
import unittest

from src.errors import StorageError

from tests.helpers import TempProjectCase, make_ticket


class StorageTests(TempProjectCase):
    def save_one(self, ticket_id: str = "TKT-1001") -> dict:
        record, _ = self.process(make_ticket(ticket_id=ticket_id))
        return record

    def test_save_and_load_record(self) -> None:
        record = self.save_one()
        loaded = self.store.load_ticket("TKT-1001")
        self.assertEqual(loaded["ticket"]["ticket_id"], "TKT-1001")
        self.assertEqual(loaded["route"]["department"], "IT Helpdesk")
        self.assertEqual(loaded["classification"]["decision"], "auto_route")
        self.assertTrue(self.store.exists("TKT-1001"))

    def test_ticket_path_normalizes_id(self) -> None:
        path = self.store.ticket_path("tkt-1001")
        self.assertEqual(path.name, "TKT-1001.json")

    def test_duplicate_save_requires_overwrite(self) -> None:
        record = self.save_one()
        with self.assertRaises(StorageError):
            self.store.save_ticket(record)
        self.store.save_ticket(record, overwrite=True)

    def test_load_missing_ticket(self) -> None:
        with self.assertRaises(StorageError):
            self.store.load_ticket("TKT-MISSING")

    def test_invalid_ticket_id_rejected(self) -> None:
        for value in ("../secret", "TKT 1001", "", "x"):
            with self.subTest(value=value):
                with self.assertRaises(StorageError):
                    self.store.ticket_path(value)

    def test_corrupted_ticket_file(self) -> None:
        target = self.store.ticket_path("TKT-BROKEN")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{broken", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load_ticket("TKT-BROKEN")

    def test_invalid_record_missing_key(self) -> None:
        record = self.save_one()
        broken = copy.deepcopy(record)
        del broken["classification"]
        with self.assertRaises(StorageError):
            self.store.save_ticket(broken, overwrite=True)

    def test_invalid_record_missing_body(self) -> None:
        record = self.save_one()
        broken = copy.deepcopy(record)
        broken["ticket"]["body"] = ""
        with self.assertRaises(StorageError):
            self.store.save_ticket(broken, overwrite=True)

    def test_list_tickets_empty(self) -> None:
        self.assertEqual(self.store.list_tickets(), [])

    def test_list_tickets_sorted(self) -> None:
        self.process(make_ticket(ticket_id="TKT-B"))
        self.process(make_ticket(ticket_id="TKT-A"))
        records = self.store.list_tickets()
        self.assertEqual(
            [record["ticket"]["ticket_id"] for record in records],
            ["TKT-A", "TKT-B"],
        )

    def test_event_log_strips_free_text(self) -> None:
        self.store.append_event(
            {
                "event": "test_event",
                "ticket_id": "TKT-1",
                "body": "secret body",
                "subject": "secret subject",
                "reason": "secret reason",
                "note": "secret note",
                "questions": ["secret question"],
                "safe": "visible",
            }
        )
        event = self.store.read_events(1)[0]
        self.assertEqual(event["event"], "test_event")
        self.assertEqual(event["safe"], "visible")
        self.assertNotIn("body", event)
        self.assertNotIn("subject", event)
        self.assertNotIn("reason", event)
        self.assertNotIn("note", event)
        self.assertNotIn("questions", event)

    def test_event_log_strips_nested_free_text(self) -> None:
        self.store.append_event(
            {
                "event": "nested_event",
                "metadata": {
                    "body": "secret body",
                    "safe": "visible",
                    "items": [{"note": "secret note", "keep": 1}],
                },
            }
        )
        event = self.store.read_events(1)[0]
        self.assertEqual(
            event["metadata"],
            {"safe": "visible", "items": [{"keep": 1}]},
        )

    def test_event_requires_name(self) -> None:
        with self.assertRaises(StorageError):
            self.store.append_event({"ticket_id": "TKT-1"})
        with self.assertRaises(StorageError):
            self.store.append_event({"event": "  "})

    def test_read_events_limit(self) -> None:
        for index in range(3):
            self.store.append_event({"event": f"event_{index}"})
        self.assertEqual(len(self.store.read_events(2)), 2)
        self.assertEqual(self.store.read_events(2)[-1]["event"], "event_2")
        with self.assertRaises(StorageError):
            self.store.read_events(0)

    def test_read_events_skips_malformed_lines(self) -> None:
        self.store.append_event({"event": "good"})
        with self.store.event_log.open("a", encoding="utf-8") as handle:
            handle.write("{broken\n")
        events = self.store.read_events(10)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "good")

    def test_event_log_created_on_demand(self) -> None:
        self.assertFalse(self.store.event_log.exists())
        self.store.append_event({"event": "created"})
        self.assertTrue(self.store.event_log.exists())
        self.assertEqual(len(self.store.read_events(10)), 1)

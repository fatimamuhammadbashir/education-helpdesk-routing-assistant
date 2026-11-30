from __future__ import annotations

import unittest
from pathlib import Path

from src.errors import ReviewError, ValidationError
from src.pipeline import (
    get_queue,
    get_ticket,
    override_ticket,
    process_ticket_file,
    review_ticket,
    route_summary,
)

from tests.helpers import TICKETS, TempProjectCase, make_ticket


class PipelineTests(TempProjectCase):
    def test_process_ticket_saves_record_and_event(self) -> None:
        record, path = self.process(make_ticket())
        self.assertTrue(path.exists())
        self.assertEqual(record["route"]["department"], "IT Helpdesk")
        self.assertEqual(record["review"]["status"], "not_required")
        events = self.store.read_events(10)
        self.assertEqual(events[-1]["event"], "ticket_processed")
        self.assertEqual(events[-1]["ticket_id"], "TKT-TEST-001")
        self.assertNotIn("body", events[-1])
        self.assertNotIn("subject", events[-1])

    def test_process_sample_file(self) -> None:
        records = self.process_file(TICKETS / "sample_tickets.json")
        self.assertEqual(len(records), 15)
        summary = route_summary(records)
        self.assertEqual(summary["total"], 15)
        self.assertEqual(summary["auto_route"], 15)
        self.assertEqual(summary["needs_review"], 0)
        self.assertEqual(summary["needs_followup"], 0)

    def test_process_uncertain_file(self) -> None:
        records = self.process_file(TICKETS / "uncertain_tickets.json")
        summary = route_summary(records)
        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["needs_followup"], 2)
        self.assertEqual(summary["needs_review"], 2)

    def test_process_text_ticket(self) -> None:
        records = self.process_file(TICKETS / "sample_ticket.txt")
        self.assertEqual(records[0]["ticket"]["ticket_id"], "TKT-3001")
        self.assertEqual(records[0]["route"]["department"], "Transportation Office")

    def test_duplicate_file_requires_replace(self) -> None:
        self.process_file(TICKETS / "sample_ticket.txt")
        with self.assertRaises(ReviewError):
            self.process_file(TICKETS / "sample_ticket.txt")
        records = self.process_file(TICKETS / "sample_ticket.txt", overwrite=True)
        self.assertEqual(len(records), 1)

    def test_review_uncertain_ticket(self) -> None:
        self.process_file(TICKETS / "uncertain_tickets.json")
        record, path = review_ticket(
            "TKT-2003",
            category_id="attendance",
            reviewer="Ms. Rivera",
            note="Confirmed attendance issue.",
            config=self.config,
            categories=self.categories,
            store=self.store,
        )
        self.assertTrue(path.exists())
        self.assertEqual(record["route"]["department"], "Attendance Office")
        self.assertEqual(record["route"]["status"], "reviewed")
        self.assertEqual(record["route"]["source"], "human_review")
        self.assertEqual(record["review"]["status"], "resolved")
        self.assertEqual(record["review"]["reviewer"], "Ms. Rivera")
        queue_ids = {
            item["ticket"]["ticket_id"] for item in get_queue(store=self.store)
        }
        self.assertNotIn("TKT-2003", queue_ids)
        events = self.store.read_events(20)
        self.assertEqual(events[-1]["event"], "ticket_reviewed")

    def test_review_requires_pending_ticket(self) -> None:
        self.process(make_ticket())
        with self.assertRaises(ReviewError):
            review_ticket(
                "TKT-TEST-001",
                category_id="technology",
                reviewer="Ms. Rivera",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_review_invalid_category(self) -> None:
        self.process_file(TICKETS / "uncertain_tickets.json")
        with self.assertRaises(ValidationError):
            review_ticket(
                "TKT-2003",
                category_id="not_a_category",
                reviewer="Ms. Rivera",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_review_requires_reviewer(self) -> None:
        self.process_file(TICKETS / "uncertain_tickets.json")
        with self.assertRaises(ValidationError):
            review_ticket(
                "TKT-2003",
                category_id="attendance",
                reviewer="",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_review_note_limit(self) -> None:
        self.process_file(TICKETS / "uncertain_tickets.json")
        with self.assertRaises(ValidationError):
            review_ticket(
                "TKT-2003",
                category_id="attendance",
                reviewer="Ms. Rivera",
                note="x" * 501,
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_override_auto_routed_ticket(self) -> None:
        self.process_file(TICKETS / "sample_tickets.json")
        record, path = override_ticket(
            "TKT-1014",
            category_id="facilities",
            reviewer="Facilities Lead",
            reason="Projector installation is a room repair, not a device account issue.",
            config=self.config,
            categories=self.categories,
            store=self.store,
        )
        self.assertTrue(path.exists())
        self.assertEqual(record["route"]["department"], "Facilities Department")
        self.assertEqual(record["route"]["status"], "overridden")
        self.assertEqual(record["route"]["source"], "manual_override")
        self.assertEqual(record["override"]["previous_department"], "IT Helpdesk")
        self.assertEqual(record["override"]["new_department"], "Facilities Department")
        self.assertEqual(record["override"]["reviewer"], "Facilities Lead")
        self.assertEqual(record["review"]["status"], "not_required")
        events = self.store.read_events(20)
        self.assertEqual(events[-1]["event"], "ticket_overridden")
        self.assertTrue(events[-1]["reason_provided"])

    def test_override_pending_ticket_resolves_review(self) -> None:
        self.process_file(TICKETS / "uncertain_tickets.json")
        record, _ = override_ticket(
            "TKT-2001",
            category_id="special_education",
            reviewer="Special Education Lead",
            reason="The student already has an IEP; this belongs with special education.",
            config=self.config,
            categories=self.categories,
            store=self.store,
        )
        self.assertEqual(record["route"]["department"], "Special Education Department")
        self.assertEqual(record["review"]["status"], "resolved")
        self.assertEqual(record["review"]["reviewer"], "Special Education Lead")
        queue_ids = {
            item["ticket"]["ticket_id"] for item in get_queue(store=self.store)
        }
        self.assertNotIn("TKT-2001", queue_ids)

    def test_override_requires_reason(self) -> None:
        self.process(make_ticket())
        with self.assertRaises(ValidationError):
            override_ticket(
                "TKT-TEST-001",
                category_id="facilities",
                reviewer="Facilities Lead",
                reason="",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_override_invalid_category(self) -> None:
        self.process(make_ticket())
        with self.assertRaises(ValidationError):
            override_ticket(
                "TKT-TEST-001",
                category_id="not_a_category",
                reviewer="Facilities Lead",
                reason="A valid reason.",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_override_requires_reviewer(self) -> None:
        self.process(make_ticket())
        with self.assertRaises(ValidationError):
            override_ticket(
                "TKT-TEST-001",
                category_id="facilities",
                reviewer="",
                reason="A valid reason.",
                config=self.config,
                categories=self.categories,
                store=self.store,
            )

    def test_queue_prioritizes_urgent(self) -> None:
        self.process(
            make_ticket(
                ticket_id="TKT-NORMAL",
                subject="General question",
                body="I have a general question about the school.",
                urgency="normal",
            )
        )
        self.process(
            make_ticket(
                ticket_id="TKT-URGENT",
                subject="General question",
                body="I have a general question about the school.",
                urgency="urgent",
            )
        )
        queue = get_queue(store=self.store)
        self.assertEqual(
            [record["ticket"]["ticket_id"] for record in queue],
            ["TKT-URGENT", "TKT-NORMAL"],
        )

    def test_get_ticket(self) -> None:
        self.process(make_ticket())
        record = get_ticket("TKT-TEST-001", store=self.store)
        self.assertEqual(record["ticket"]["ticket_id"], "TKT-TEST-001")

    def test_route_summary_empty(self) -> None:
        self.assertEqual(
            route_summary([]),
            {
                "total": 0,
                "auto_route": 0,
                "needs_review": 0,
                "needs_followup": 0,
            },
        )

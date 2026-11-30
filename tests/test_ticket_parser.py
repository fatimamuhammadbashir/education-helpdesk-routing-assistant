from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.errors import ParseError
from src.ticket_parser import load_ticket_file

from tests.helpers import TICKETS, TempProjectCase


class TicketParserTests(TempProjectCase):
    def test_sample_ticket_file(self) -> None:
        tickets = load_ticket_file(TICKETS / "sample_tickets.json", self.config)
        self.assertEqual(len(tickets), 15)
        first = tickets[0]
        self.assertEqual(first["ticket_id"], "TKT-1001")
        self.assertEqual(first["requester_role"], "parent")
        self.assertEqual(first["channel"], "email")
        self.assertEqual(first["source_file"], "sample_tickets.json")

    def test_uncertain_ticket_file(self) -> None:
        tickets = load_ticket_file(TICKETS / "uncertain_tickets.json", self.config)
        self.assertEqual(len(tickets), 4)
        self.assertEqual(tickets[0]["ticket_id"], "TKT-2001")

    def test_single_json_object(self) -> None:
        path = self.write_json(
            "one.json",
            {
                "ticket_id": "TKT-ONE",
                "subject": "Broken laptop",
                "body": "The laptop will not start.",
            },
        )
        tickets = load_ticket_file(path, self.config)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["ticket_id"], "TKT-ONE")

    def test_json_wrapper(self) -> None:
        path = self.write_json(
            "wrapped.json",
            {
                "tickets": [
                    {
                        "id": "TKT-WRAP",
                        "subject": "Bus route",
                        "message": "The school bus route changed.",
                    }
                ]
            },
        )
        tickets = load_ticket_file(path, self.config)
        self.assertEqual(tickets[0]["ticket_id"], "TKT-WRAP")

    def test_generated_ticket_id_is_stable(self) -> None:
        payload = {
            "subject": "A question about registration",
            "body": "I need help with registration for next year.",
        }
        first = load_ticket_file(self.write_json("a.json", payload), self.config)[0]
        second = load_ticket_file(self.write_json("b.json", payload), self.config)[0]
        self.assertEqual(first["ticket_id"], second["ticket_id"])
        self.assertTrue(first["ticket_id"].startswith("TKT-"))

    def test_text_ticket_with_headers_and_separator(self) -> None:
        path = self.write_text(
            "ticket.txt",
            "Ticket ID: TKT-TXT-001\n"
            "Subject: School bus route\n"
            "Requester: Amina Yusuf\n"
            "Role: parent\n"
            "School: Cedar Grove\n"
            "Urgency: high\n"
            "Channel: email\n"
            "---\n"
            "Our school bus route changed this week.\n",
        )
        ticket = load_ticket_file(path, self.config)[0]
        self.assertEqual(ticket["ticket_id"], "TKT-TXT-001")
        self.assertEqual(ticket["requester_name"], "Amina Yusuf")
        self.assertEqual(ticket["urgency"], "high")
        self.assertEqual(ticket["channel"], "email")
        self.assertIn("route changed", ticket["body"])

    def test_text_ticket_without_headers(self) -> None:
        path = self.write_text(
            "free.txt",
            "The school bus route changed and I need the new pickup time.\n",
        )
        ticket = load_ticket_file(path, self.config)[0]
        self.assertTrue(ticket["subject"].startswith("The school bus route"))
        self.assertIn("pickup time", ticket["body"])

    def test_text_ticket_with_body_header(self) -> None:
        path = self.write_text(
            "body.txt",
            "Subject: Cafeteria menu\nBody: I need a copy of the cafeteria menu.\n",
        )
        ticket = load_ticket_file(path, self.config)[0]
        self.assertEqual(ticket["subject"], "Cafeteria menu")
        self.assertIn("cafeteria menu", ticket["body"])

    def test_markdown_ticket(self) -> None:
        path = self.write_text(
            "ticket.md",
            "Subject: Laptop issue\n\nMy school laptop will not connect to Wi-Fi.\n",
        )
        ticket = load_ticket_file(path, self.config)[0]
        self.assertEqual(ticket["subject"], "Laptop issue")
        self.assertIn("Wi-Fi", ticket["body"])

    def test_role_channel_and_urgency_aliases(self) -> None:
        path = self.write_json(
            "aliases.json",
            {
                "ticket_id": "TKT-ALIAS",
                "subject": "General question",
                "body": "This is a general question about the school.",
                "role": "Staff Member",
                "channel": "Walk-in",
                "priority": "Critical",
            },
        )
        ticket = load_ticket_file(path, self.config)[0]
        self.assertEqual(ticket["requester_role"], "staff")
        self.assertEqual(ticket["channel"], "walk_in")
        self.assertEqual(ticket["urgency"], "urgent")

    def test_missing_file(self) -> None:
        with self.assertRaises(ParseError):
            load_ticket_file(self.tmp / "missing.json", self.config)

    def test_unsupported_extension(self) -> None:
        path = self.write_text("ticket.csv", "Subject,Body\n")
        with self.assertRaises(ParseError) as caught:
            load_ticket_file(path, self.config)
        self.assertEqual(caught.exception.field, "ticket_file")

    def test_empty_file(self) -> None:
        path = self.write_text("empty.txt", "   ")
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_invalid_json(self) -> None:
        path = self.write_text("bad.json", "{broken")
        with self.assertRaises(ParseError) as caught:
            load_ticket_file(path, self.config)
        self.assertEqual(caught.exception.code, "parse_error")

    def test_invalid_utf8(self) -> None:
        path = self.tmp / "invalid.txt"
        path.write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaises(ParseError) as caught:
            load_ticket_file(path, self.config)
        self.assertEqual(caught.exception.field, "ticket_file")

    def test_json_root_must_be_object_or_list(self) -> None:
        path = self.write_text("scalar.json", "42")
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_wrapped_tickets_must_be_list(self) -> None:
        path = self.write_json("wrapped.json", {"tickets": {}})
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_empty_ticket_list(self) -> None:
        path = self.write_json("empty.json", [])
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_ticket_item_must_be_object(self) -> None:
        path = self.write_json("items.json", ["not a ticket"])
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_duplicate_ticket_ids(self) -> None:
        path = self.write_json(
            "duplicate.json",
            [
                {"ticket_id": "TKT-SAME", "subject": "One", "body": "First body text."},
                {"ticket_id": "TKT-SAME", "subject": "Two", "body": "Second body text."},
            ],
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_ticket_body_is_required(self) -> None:
        path = self.write_json(
            "nobody.json", {"ticket_id": "TKT-NOBODY", "subject": "No body"}
        )
        with self.assertRaises(ParseError) as caught:
            load_ticket_file(path, self.config)
        self.assertEqual(caught.exception.field, "body")

    def test_ticket_body_minimum(self) -> None:
        path = self.write_json(
            "short.json", {"subject": "Short", "body": "too short"}
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_ticket_body_maximum(self) -> None:
        path = self.write_json(
            "long.json",
            {
                "subject": "Long body",
                "body": "x" * (self.config["input"]["max_body_characters"] + 1),
            },
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_ticket_subject_maximum(self) -> None:
        path = self.write_json(
            "long-subject.json",
            {
                "subject": "x" * (self.config["input"]["max_subject_characters"] + 1),
                "body": "A valid body for this ticket.",
            },
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_invalid_ticket_id(self) -> None:
        path = self.write_json(
            "bad-id.json",
            {"ticket_id": "bad id!", "subject": "Bad id", "body": "A valid body."},
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_non_string_field(self) -> None:
        path = self.write_json(
            "bad-field.json",
            {"subject": 12, "body": "A valid body for this ticket."},
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_invalid_role(self) -> None:
        path = self.write_json(
            "bad-role.json",
            {
                "subject": "Role",
                "body": "A valid body for this ticket.",
                "role": "wizard",
            },
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_invalid_channel(self) -> None:
        path = self.write_json(
            "bad-channel.json",
            {
                "subject": "Channel",
                "body": "A valid body for this ticket.",
                "channel": "fax",
            },
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_invalid_urgency(self) -> None:
        path = self.write_json(
            "bad-urgency.json",
            {
                "subject": "Urgency",
                "body": "A valid body for this ticket.",
                "urgency": "someday",
            },
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_unknown_text_header(self) -> None:
        path = self.write_text(
            "unknown.txt",
            "Subject: Test\nUnknown: value\n---\nA valid ticket body here.\n",
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_duplicate_text_header(self) -> None:
        path = self.write_text(
            "duplicate-header.txt",
            "Subject: One\nSubject: Two\n---\nA valid ticket body here.\n",
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_file_too_large(self) -> None:
        path = self.write_text(
            "huge.txt", "x" * (self.config["input"]["max_file_characters"] + 1)
        )
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

    def test_too_many_json_tickets(self) -> None:
        limit = self.config["input"]["max_tickets_per_file"]
        items = [
            {
                "ticket_id": f"TKT-{index:04d}",
                "subject": f"Ticket {index}",
                "body": "A valid ticket body for testing.",
            }
            for index in range(limit + 1)
        ]
        path = self.write_json("many.json", items)
        with self.assertRaises(ParseError):
            load_ticket_file(path, self.config)

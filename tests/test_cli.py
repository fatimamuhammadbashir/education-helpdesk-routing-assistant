from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src.cli import build_parser, main

from tests.helpers import TICKETS, TempProjectCase


class CliTests(TempProjectCase):
    def run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def root(self) -> str:
        return str(self.tmp / "runtime")

    def test_categories_text(self) -> None:
        code, stdout, stderr = self.run_cli("categories")
        self.assertEqual(code, 0, stderr)
        self.assertIn("technology: Technology and Devices -> IT Helpdesk", stdout)
        self.assertIn("Prompt:", stdout)
        self.assertIn("fallback: Helpdesk Triage", stdout)

    def test_categories_json(self) -> None:
        code, stdout, stderr = self.run_cli("categories", "--json")
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(len(payload["categories"]), 13)
        self.assertEqual(payload["fallback"]["department"], "Helpdesk Triage")

    def test_parse_json(self) -> None:
        code, stdout, stderr = self.run_cli(
            "parse", str(TICKETS / "sample_tickets.json"), "--json"
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["count"], 15)
        self.assertEqual(payload["tickets"][0]["ticket_id"], "TKT-1001")

    def test_parse_text(self) -> None:
        code, stdout, stderr = self.run_cli(
            "parse", str(TICKETS / "sample_ticket.txt")
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Ticket: TKT-3001", stdout)
        self.assertIn("School bus route question", stdout)

    def test_route_text_and_show(self) -> None:
        code, stdout, stderr = self.run_cli(
            "route", str(TICKETS / "sample_ticket.txt"), "--root", self.root()
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Processed 1 ticket(s): auto_route=1", stdout)
        self.assertIn("Transportation Office", stdout)
        self.assertIn("Saved:", stdout)

        code, stdout, stderr = self.run_cli(
            "show", "TKT-3001", "--root", self.root()
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Ticket: TKT-3001", stdout)
        self.assertIn("Route: Transportation and Buses -> Transportation Office", stdout)

    def test_route_json(self) -> None:
        code, stdout, stderr = self.run_cli(
            "route",
            str(TICKETS / "sample_ticket.txt"),
            "--root",
            self.root(),
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["summary"]["auto_route"], 1)
        self.assertEqual(
            payload["tickets"][0]["record"]["ticket"]["ticket_id"], "TKT-3001"
        )

    def test_route_uncertain_text(self) -> None:
        code, stdout, stderr = self.run_cli(
            "route",
            str(TICKETS / "uncertain_tickets.json"),
            "--root",
            self.root(),
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("needs_review=2", stdout)
        self.assertIn("needs_followup=2", stdout)
        self.assertIn("Follow-up questions:", stdout)
        self.assertIn("Helpdesk Triage", stdout)

    def test_queue(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "uncertain_tickets.json"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli("queue", "--root", self.root())
        self.assertEqual(code, 0, stderr)
        self.assertIn("Review queue: 4 pending", stdout)
        self.assertIn("TKT-2001", stdout)
        self.assertIn("suggested:", stdout)

    def test_review(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "uncertain_tickets.json"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli(
            "review",
            "TKT-2003",
            "--category",
            "attendance",
            "--reviewer",
            "Ms. Rivera",
            "--note",
            "Confirmed attendance issue.",
            "--root",
            self.root(),
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Reviewed ticket: TKT-2003", stdout)
        self.assertIn("Attendance Office", stdout)
        self.assertIn("Ms. Rivera", stdout)

    def test_override(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "sample_tickets.json"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli(
            "override",
            "TKT-1014",
            "--category",
            "facilities",
            "--reviewer",
            "Facilities Lead",
            "--reason",
            "The projector installation is a room repair.",
            "--root",
            self.root(),
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Overrode ticket: TKT-1014", stdout)
        self.assertIn("Previous route: IT Helpdesk", stdout)
        self.assertIn("New route: Facilities Department", stdout)

    def test_events(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "sample_ticket.txt"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli("events", "--root", self.root())
        self.assertEqual(code, 0, stderr)
        self.assertIn("ticket_processed", stdout)
        self.assertIn("TKT-3001", stdout)

    def test_duplicate_route_without_replace(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "sample_ticket.txt"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli(
            "route",
            str(TICKETS / "sample_ticket.txt"),
            "--root",
            self.root(),
        )
        self.assertEqual(code, 2)
        self.assertIn("already exists", stderr)

    def test_missing_file_json_error(self) -> None:
        code, stdout, stderr = self.run_cli(
            "route",
            str(self.tmp / "missing.json"),
            "--root",
            self.root(),
            "--json",
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        payload = json.loads(stderr)
        self.assertEqual(payload["error"]["type"], "parse_error")

    def test_invalid_review_category(self) -> None:
        self.run_cli(
            "route",
            str(TICKETS / "uncertain_tickets.json"),
            "--root",
            self.root(),
        )
        code, stdout, stderr = self.run_cli(
            "review",
            "TKT-2003",
            "--category",
            "wrong",
            "--reviewer",
            "Ms. Rivera",
            "--root",
            self.root(),
        )
        self.assertEqual(code, 2)
        self.assertIn("Unknown category", stderr)

    def test_show_missing_ticket(self) -> None:
        code, stdout, stderr = self.run_cli(
            "show", "TKT-MISSING", "--root", self.root()
        )
        self.assertEqual(code, 2)
        self.assertIn("Ticket not found", stderr)

    def test_serve_ui_defaults(self) -> None:
        args = build_parser().parse_args(["serve-ui"])
        self.assertEqual(args.command, "serve-ui")
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8000)
        self.assertIsNone(args.static_dir)

    def test_serve_ui_invokes_local_server(self) -> None:
        with patch("src.web_server.run_web_server", return_value=0) as run:
            code, stdout, stderr = self.run_cli(
                "serve-ui",
                "--root",
                self.root(),
                "--host",
                "127.0.0.1",
                "--port",
                "8123",
            )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stdout, "")
        self.assertEqual(run.call_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(run.call_args.kwargs["port"], 8123)

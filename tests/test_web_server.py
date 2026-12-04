"""Tests for the Triage Desk JSON API and static SPA hosting."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.service import build_service
from src.web_server import create_web_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_TICKETS = PROJECT_ROOT / "data" / "tickets"


def request(
    url: str,
    headers: dict | None = None,
    data: bytes | None = None,
    method: str | None = None,
):
    if method is None:
        method = "POST" if data is not None else "GET"
    try:
        with urlopen(
            Request(url, headers=headers or {}, data=data, method=method),
            timeout=10,
        ) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def request_json(url: str, headers: dict | None = None, data: bytes | None = None):
    status, response_headers, body = request(url, headers=headers, data=data)
    return status, response_headers, json.loads(body.decode("utf-8"))


def post_json(url: str, payload: object, headers: dict | None = None):
    body = (
        payload.encode("utf-8")
        if isinstance(payload, str)
        else json.dumps(payload).encode("utf-8")
    )
    merged = {"Content-Type": "application/json"}
    merged.update(headers or {})
    return request_json(url, headers=merged, data=body)


def sample_tickets(filename: str) -> list[dict]:
    return json.loads((DATA_TICKETS / filename).read_text(encoding="utf-8"))


def make_ticket(**overrides: object) -> dict:
    ticket = {
        "ticket_id": "TKT-API-1001",
        "subject": "School Chromebook will not connect to Wi-Fi",
        "body": (
            "My daughter's school Chromebook will not connect to the school "
            "Wi-Fi since this morning. She needs it for Google Classroom."
        ),
        "requester_name": "Amina Yusuf",
        "requester_role": "parent",
        "school": "Cedar Grove Elementary",
        "urgency": "high",
        "channel": "email",
        "submitted_at": "2026-11-20T08:15:00Z",
    }
    ticket.update(overrides)
    return ticket


class WebServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.store_root = root / "var"
        self.static_dir = root / "dist"
        self.static_dir.mkdir()
        (self.static_dir / "index.html").write_text(
            '<!doctype html><html><body><div id="root">Triage Desk</div></body></html>',
            encoding="utf-8",
        )
        assets = self.static_dir / "assets"
        assets.mkdir()
        (assets / "app.js").write_text(
            "console.log('triage desk')", encoding="utf-8"
        )
        self.service = build_service(store_root=self.store_root)
        self.server, self.thread = self.start_server(self.static_dir)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.stop_server(self.server, self.thread)

    def start_server(self, static_dir: Path):
        server = create_web_server(
            self.service,
            host="127.0.0.1",
            port=0,
            static_dir=static_dir,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, thread

    def stop_server(self, server, thread):
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    def get(self, path: str, params: dict | None = None, headers: dict | None = None):
        url = self.base_url + path
        if params:
            url += "?" + urlencode(params)
        return request_json(url, headers=headers)

    def post(self, path: str, payload: object):
        return post_json(self.base_url + path, payload)

    def create_uncertain(self):
        status, _, payload = self.post(
            "/api/tickets",
            {"tickets": sample_tickets("uncertain_tickets.json")},
        )
        self.assertEqual(status, 201, payload)
        return payload

    def test_health(self):
        status, headers, payload = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "education-helpdesk-routing")
        self.assertEqual(payload["name"], "Triage Desk")
        self.assertEqual(payload["version"], "1.0.0")
        self.assertEqual(payload["counts"]["tickets"], 0)
        self.assertEqual(payload["counts"]["pending_review"], 0)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")

    def test_meta_has_live_limits_thresholds_and_samples(self):
        status, _, payload = self.get("/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(payload["input"]["min_body_characters"], 10)
        self.assertEqual(payload["input"]["max_body_characters"], 5000)
        self.assertEqual(payload["input"]["max_batch_items"], 25)
        self.assertEqual(payload["classification"]["auto_route_threshold"], 0.82)
        self.assertEqual(payload["classification"]["review_threshold"], 0.6)
        self.assertIn("confidence =", payload["classification"]["formula"])
        self.assertEqual(
            payload["routing"]["fallback_department"], "Helpdesk Triage"
        )
        self.assertEqual(payload["categories"]["count"], 13)
        self.assertGreaterEqual(len(payload["samples"]), 18)
        sample = payload["samples"][0]
        self.assertIn("subject", sample)
        self.assertIn("body", sample)
        self.assertIn(sample["group"], {"clear", "uncertain"})

    def test_categories_catalog(self):
        status, _, payload = self.get("/api/categories")
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 13)
        technology = next(
            item for item in payload["categories"] if item["id"] == "technology"
        )
        self.assertEqual(technology["department"], "IT Helpdesk")
        self.assertIn("prompt", technology)
        self.assertIn("phrases", technology)
        self.assertEqual(payload["fallback"]["department"], "Helpdesk Triage")

    def test_tickets_empty_list_and_limit_validation(self):
        status, _, payload = self.get("/api/tickets")
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 0)
        self.assertEqual(payload["total"], 0)

        status, _, payload = self.get("/api/tickets", {"limit": "0"})
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "invalid_request")
        status, _, payload = self.get("/api/tickets", {"limit": "201"})
        self.assertEqual(status, 400)

    def test_create_ticket_list_detail_and_event_privacy(self):
        status, _, payload = self.post("/api/tickets", make_ticket())
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["summary"]["auto_route"], 1)
        record = payload["tickets"][0]
        self.assertEqual(record["route"]["department"], "IT Helpdesk")
        self.assertEqual(record["classification"]["decision"], "auto_route")

        status, _, listing = self.get("/api/tickets", {"limit": "10"})
        self.assertEqual(status, 200)
        self.assertEqual(listing["total"], 1)
        item = listing["tickets"][0]
        self.assertEqual(item["ticket_id"], "TKT-API-1001")
        self.assertEqual(item["department"], "IT Helpdesk")
        self.assertEqual(item["confidence_label"], "high")
        self.assertFalse(item["overridden"])

        status, _, detail = self.get("/api/tickets/TKT-API-1001")
        self.assertEqual(status, 200)
        self.assertIn("school Chromebook", detail["ticket"]["body"])
        self.assertTrue(detail["classification"]["scores"][0]["matched_signals"])

        status, _, events = self.get("/api/events", {"limit": "10"})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(events["count"], 1)
        self.assertEqual(events["events"][-1]["event"], "ticket_processed")
        event_text = json.dumps(events)
        self.assertNotIn("Chromebook", event_text)
        self.assertNotIn('"body"', event_text)
        self.assertNotIn('"subject"', event_text)

    def test_create_batch_and_ticket_limit(self):
        status, _, payload = self.post(
            "/api/tickets",
            {
                "tickets": [
                    make_ticket(ticket_id="TKT-BATCH-1"),
                    make_ticket(
                        ticket_id="TKT-BATCH-2",
                        subject="Bus route and stop changed",
                        body="Our school bus route changed this week and the bus stop moved.",
                    ),
                ]
            },
        )
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["count"], 2)
        self.assertEqual(payload["summary"]["total"], 2)
        self.assertEqual(payload["summary"]["auto_route"], 2)

        status, _, listing = self.get("/api/tickets", {"limit": "1"})
        self.assertEqual(status, 200)
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["total"], 2)

    def test_create_accepts_a_bare_list(self):
        status, _, payload = self.post(
            "/api/tickets",
            [make_ticket(ticket_id="TKT-LIST-1")],
        )
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["count"], 1)

    def test_create_rejects_duplicate_ticket_id(self):
        self.assertEqual(self.post("/api/tickets", make_ticket())[0], 201)
        status, _, payload = self.post("/api/tickets", make_ticket())
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"]["type"], "review_error")
        self.assertEqual(payload["error"]["field"], "ticket_id")

    def test_create_validation_errors(self):
        for invalid in (
            {"subject": "Missing body"},
            {"subject": "Short body", "body": "Short."},
            {
                "ticket_id": "not valid!",
                "subject": "Bad identifier",
                "body": "This body is long enough to reach validation.",
            },
        ):
            with self.subTest(invalid=invalid):
                status, _, payload = self.post("/api/tickets", invalid)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["type"], "parse_error")
                self.assertIn("field", payload["error"])

        status, _, payload = self.post("/api/tickets", {"tickets": []})
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "validation_error")
        self.assertEqual(payload["error"]["field"], "tickets")

    def test_create_rejects_bad_json_media_type_and_body_size(self):
        status, _, payload = self.post("/api/tickets", "{oops")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "invalid_request")

        status, _, _ = request_json(
            self.base_url + "/api/tickets",
            headers={"Content-Type": "text/plain"},
            data=b"hello",
        )
        self.assertEqual(status, 415)

        oversized = {"subject": "Large", "body": "x" * (257 * 1024)}
        status, _, payload = self.post("/api/tickets", oversized)
        self.assertEqual(status, 413)
        self.assertEqual(payload["error"]["type"], "payload_too_large")

    def test_queue_prioritises_urgent_pending_tickets(self):
        self.create_uncertain()
        status, _, _ = self.post(
            "/api/tickets",
            make_ticket(
                ticket_id="TKT-API-URGENT",
                subject="General question about school",
                body="I have a general question about the school and need help.",
                urgency="urgent",
            ),
        )
        self.assertEqual(status, 201)

        status, _, payload = self.get("/api/queue")
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 5)
        self.assertEqual(payload["tickets"][0]["ticket_id"], "TKT-API-URGENT")
        self.assertEqual(payload["tickets"][0]["priority"], "urgent")
        self.assertEqual(
            payload["tickets"][0]["decision"], "needs_followup"
        )

    def test_review_resolves_pending_ticket_and_updates_queue(self):
        self.create_uncertain()
        status, _, payload = self.post(
            "/api/tickets/TKT-2003/review",
            {
                "category_id": "attendance",
                "reviewer": "Ms. Rivera",
                "note": "Confirmed the attendance letter is the primary request.",
            },
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["route"]["department"], "Attendance Office")
        self.assertEqual(payload["route"]["status"], "reviewed")
        self.assertEqual(payload["review"]["status"], "resolved")
        self.assertEqual(payload["review"]["reviewer"], "Ms. Rivera")

        status, _, queue = self.get("/api/queue")
        self.assertEqual(status, 200)
        self.assertEqual(queue["count"], 3)
        self.assertNotIn(
            "TKT-2003", {item["ticket_id"] for item in queue["tickets"]}
        )

        status, _, events = self.get("/api/events", {"limit": "20"})
        self.assertEqual(status, 200)
        self.assertEqual(events["events"][-1]["event"], "ticket_reviewed")

    def test_review_rejects_auto_routed_ticket_and_bad_category(self):
        self.assertEqual(self.post("/api/tickets", make_ticket())[0], 201)
        status, _, payload = self.post(
            "/api/tickets/TKT-API-1001/review",
            {"category_id": "technology", "reviewer": "Reviewer"},
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"]["type"], "review_error")

        self.create_uncertain()
        status, _, payload = self.post(
            "/api/tickets/TKT-2001/review",
            {"category_id": "not_a_category", "reviewer": "Reviewer"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "validation_error")
        self.assertEqual(payload["error"]["field"], "category")

        status, _, payload = self.post(
            "/api/tickets/TKT-NOPE/review",
            {"category_id": "technology", "reviewer": "Reviewer"},
        )
        self.assertEqual(status, 404)

    def test_override_records_previous_and_new_route(self):
        self.assertEqual(self.post("/api/tickets", make_ticket())[0], 201)
        status, _, payload = self.post(
            "/api/tickets/TKT-API-1001/override",
            {
                "category_id": "facilities",
                "reviewer": "Facilities Lead",
                "reason": "The projector installation is a room repair.",
            },
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["route"]["department"], "Facilities Department")
        self.assertEqual(payload["route"]["status"], "overridden")
        self.assertEqual(payload["override"]["previous_department"], "IT Helpdesk")
        self.assertEqual(payload["override"]["new_department"], "Facilities Department")
        self.assertEqual(payload["override"]["reviewer"], "Facilities Lead")

        status, _, events = self.get("/api/events", {"limit": "20"})
        self.assertEqual(status, 200)
        self.assertEqual(events["events"][-1]["event"], "ticket_overridden")
        self.assertTrue(events["events"][-1]["reason_provided"])
        self.assertNotIn('"reason"', json.dumps(events))

    def test_override_validation_and_missing_ticket(self):
        self.assertEqual(self.post("/api/tickets", make_ticket())[0], 201)
        status, _, payload = self.post(
            "/api/tickets/TKT-API-1001/override",
            {
                "category_id": "facilities",
                "reviewer": "Facilities Lead",
                "reason": "",
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "validation_error")
        self.assertEqual(payload["error"]["field"], "reason")

        status, _, payload = self.post(
            "/api/tickets/TKT-MISSING/override",
            {
                "category_id": "facilities",
                "reviewer": "Facilities Lead",
                "reason": "A valid reason.",
            },
        )
        self.assertEqual(status, 404)

    def test_events_limit_validation(self):
        status, _, payload = self.get("/api/events", {"limit": "0"})
        self.assertEqual(status, 400)
        status, _, payload = self.get("/api/events", {"limit": "101"})
        self.assertEqual(status, 400)
        status, _, payload = self.get("/api/events", {"limit": "10"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 0)

    def test_unknown_api_and_missing_ticket(self):
        status, _, payload = self.get("/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

        status, _, payload = self.get("/api/tickets/TKT-NOPE")
        self.assertEqual(status, 404)
        status, _, payload = self.get("/api/tickets/BAD%20ID")
        self.assertEqual(status, 404)

    def test_static_hosting_and_spa_fallback(self):
        status, headers, body = request(self.base_url + "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Triage Desk", body)
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

        status, _, body = request(self.base_url + "/tickets/TKT-1001")
        self.assertEqual(status, 200)
        self.assertIn(b"Triage Desk", body)

        status, headers, body = request(self.base_url + "/assets/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers.get("Content-Type", ""))
        self.assertIn(b"triage desk", body)

        status, _, payload = self.get("/assets/missing.js")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

    def test_missing_frontend_build_is_reported_cleanly(self):
        server, thread = self.start_server(Path(self.temporary.name) / "missing")
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            status, _, payload = request_json(base + "/")
            self.assertEqual(status, 404)
            self.assertEqual(payload["error"]["type"], "frontend_not_built")
            self.assertIn("npm run build", payload["error"]["message"])
        finally:
            self.stop_server(server, thread)

    def test_cors_allows_only_local_dev_origins(self):
        status, headers, _ = self.get(
            "/api/health", headers={"Origin": "http://localhost:5176"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            headers.get("Access-Control-Allow-Origin"), "http://localhost:5176"
        )

        status, headers, _ = self.get(
            "/api/health", headers={"Origin": "https://example.com"}
        )
        self.assertEqual(status, 200)
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_options_preflight(self):
        status, headers, body = request(
            self.base_url + "/api/tickets",
            headers={
                "Origin": "http://127.0.0.1:5176",
                "Access-Control-Request-Method": "POST",
            },
            method="OPTIONS",
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")
        self.assertEqual(
            headers.get("Access-Control-Allow-Methods"), "GET, POST, OPTIONS"
        )
        self.assertEqual(
            headers.get("Access-Control-Allow-Origin"), "http://127.0.0.1:5176"
        )

    def test_unsupported_method_returns_json_envelope(self):
        status, headers, body = request(
            self.base_url + "/api/tickets", headers={}, data=None
        )
        self.assertEqual(status, 200)  # sanity check on the GET helper

        try:
            with urlopen(
                Request(self.base_url + "/api/tickets", method="DELETE"), timeout=10
            ) as response:
                status = response.status
                headers = dict(response.headers)
                body = response.read()
        except HTTPError as exc:
            status = exc.code
            headers = dict(exc.headers)
            body = exc.read()
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(status, 405)
        self.assertEqual(payload["error"]["type"], "method_not_allowed")
        self.assertEqual(headers.get("Allow"), "GET, POST, OPTIONS")


if __name__ == "__main__":
    unittest.main()

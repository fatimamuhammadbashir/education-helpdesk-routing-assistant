from __future__ import annotations

import unittest

from src.classifier import classify_ticket
from src.routing import build_review_state, build_route

from tests.helpers import TempProjectCase, make_ticket


class RoutingTests(TempProjectCase):
    def route(self, ticket: dict) -> tuple[dict, dict]:
        classification = classify_ticket(ticket, self.categories, self.config)
        route = build_route(ticket, classification, self.categories, self.config)
        return classification, route

    def test_auto_route_department(self) -> None:
        _, route = self.route(make_ticket())
        self.assertEqual(route["department"], "IT Helpdesk")
        self.assertEqual(route["status"], "routed")
        self.assertEqual(route["source"], "classifier")
        self.assertFalse(route["review_required"])
        self.assertEqual(route["category_id"], "technology")

    def test_needs_review_goes_to_queue(self) -> None:
        _, route = self.route(
            make_ticket(
                subject="Change of address and attendance letter",
                body=(
                    "I need to submit a change of address for my child and also "
                    "fix an attendance letter from last week."
                ),
            )
        )
        self.assertEqual(route["department"], "Helpdesk Review Queue")
        self.assertEqual(route["status"], "needs_review")
        self.assertTrue(route["review_required"])
        self.assertEqual(route["suggested_category_id"], "attendance")
        self.assertEqual(route["suggested_department"], "Attendance Office")

    def test_needs_followup_uses_fallback(self) -> None:
        _, route = self.route(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            )
        )
        self.assertEqual(route["department"], "Helpdesk Triage")
        self.assertEqual(route["status"], "needs_followup")
        self.assertTrue(route["review_required"])
        self.assertIsNone(route["suggested_category_id"])
        self.assertIsNone(route["suggested_department"])

    def test_urgency_sets_priority(self) -> None:
        _, route = self.route(make_ticket(urgency="urgent"))
        self.assertEqual(route["priority"], "urgent")
        _, route = self.route(make_ticket(urgency="high"))
        self.assertEqual(route["priority"], "high")

    def test_safety_is_high_priority(self) -> None:
        _, route = self.route(
            make_ticket(
                subject="Safety concern",
                body="I need to report unsafe behavior near the playground.",
                urgency="normal",
            )
        )
        self.assertEqual(route["category_id"], "safety")
        self.assertEqual(route["priority"], "high")

    def test_review_state_for_routed_ticket(self) -> None:
        _, route = self.route(make_ticket())
        review = build_review_state(route)
        self.assertFalse(review["required"])
        self.assertEqual(review["status"], "not_required")
        self.assertIsNone(review["reviewer"])

    def test_review_state_for_uncertain_ticket(self) -> None:
        _, route = self.route(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            )
        )
        review = build_review_state(route)
        self.assertTrue(review["required"])
        self.assertEqual(review["status"], "pending")
        self.assertIsNone(review["resolved_at"])

    def test_route_reason_is_present(self) -> None:
        _, route = self.route(make_ticket())
        self.assertTrue(route["route_reason"])

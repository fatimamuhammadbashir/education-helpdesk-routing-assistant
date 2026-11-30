from __future__ import annotations

import unittest

from src.classifier import classify_ticket
from src.ticket_parser import load_ticket_file

from tests.helpers import TICKETS, TempProjectCase, make_ticket


class ClassifierTests(TempProjectCase):
    def classify(self, ticket: dict) -> dict:
        return classify_ticket(ticket, self.categories, self.config)

    def test_each_sample_ticket_routes_to_expected_category(self) -> None:
        expected = {
            "TKT-1001": "technology",
            "TKT-1002": "enrollment",
            "TKT-1003": "attendance",
            "TKT-1004": "special_education",
            "TKT-1005": "transportation",
            "TKT-1006": "facilities",
            "TKT-1007": "counseling",
            "TKT-1008": "finance",
            "TKT-1009": "health",
            "TKT-1010": "safety",
            "TKT-1011": "food",
            "TKT-1012": "activities",
            "TKT-1013": "academic",
            "TKT-1014": "technology",
            "TKT-1015": "safety",
        }
        tickets = load_ticket_file(TICKETS / "sample_tickets.json", self.config)
        for ticket in tickets:
            with self.subTest(ticket=ticket["ticket_id"]):
                result = self.classify(ticket)
                self.assertEqual(result["decision"], "auto_route")
                self.assertEqual(
                    result["suggested_category"]["category_id"],
                    expected[ticket["ticket_id"]],
                )
                self.assertGreaterEqual(
                    result["confidence"],
                    self.config["classification"]["auto_route_threshold"],
                )

    def test_uncertain_ticket_decisions(self) -> None:
        expected = {
            "TKT-2001": "needs_followup",
            "TKT-2002": "needs_followup",
            "TKT-2003": "needs_review",
            "TKT-2004": "needs_review",
        }
        tickets = load_ticket_file(TICKETS / "uncertain_tickets.json", self.config)
        for ticket in tickets:
            with self.subTest(ticket=ticket["ticket_id"]):
                result = self.classify(ticket)
                self.assertEqual(result["decision"], expected[ticket["ticket_id"]])
                self.assertTrue(result["review_required"])

    def test_ambiguous_tie_has_no_clear_margin(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Reading and IEP question",
                body="My child needs help with reading and has an IEP.",
            )
        )
        self.assertEqual(result["decision"], "needs_followup")
        self.assertEqual(result["margin"], 0.0)
        self.assertEqual(result["suggested_category"]["category_id"], "academic")
        self.assertEqual(
            result["alternative_categories"][0]["category_id"], "special_education"
        )

    def test_no_signal_falls_back(self) -> None:
        result = self.classify(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            )
        )
        self.assertEqual(result["decision"], "needs_followup")
        self.assertEqual(result["confidence"], 0.0)
        self.assertIsNone(result["suggested_category"])
        self.assertEqual(result["scores"][0]["score"], 0)

    def test_single_keyword_is_review_not_auto_route(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Registration question",
                body="I have a question about registration.",
            )
        )
        self.assertEqual(result["suggested_category"]["category_id"], "enrollment")
        self.assertEqual(result["confidence"], 0.8)
        self.assertEqual(result["decision"], "needs_review")

    def test_single_strong_phrase_can_auto_route(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Address update",
                body="I need to submit a change of address for my child.",
            )
        )
        self.assertEqual(result["suggested_category"]["category_id"], "enrollment")
        self.assertEqual(result["confidence"], 0.9)
        self.assertEqual(result["decision"], "auto_route")

    def test_top_six_beats_two(self) -> None:
        result = self.classify(
            make_ticket(
                subject="School bus and attendance",
                body="The school bus is delayed and I have an attendance question.",
            )
        )
        self.assertEqual(result["suggested_category"]["category_id"], "transportation")
        self.assertEqual(result["confidence"], 0.825)
        self.assertEqual(result["decision"], "auto_route")

    def test_four_versus_two_needs_review(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Address and attendance",
                body="I need a change of address and have an attendance question.",
            )
        )
        self.assertEqual(result["suggested_category"]["category_id"], "enrollment")
        self.assertEqual(result["confidence"], 0.667)
        self.assertEqual(result["decision"], "needs_review")
        self.assertLess(
            result["confidence"],
            self.config["classification"]["auto_route_threshold"],
        )

    def test_negative_phrase_reduces_attendance_score(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Late bus",
                body="The bus is late and my child was absent.",
            )
        )
        attendance = next(
            item for item in result["scores"] if item["category_id"] == "attendance"
        )
        self.assertEqual(attendance["score"], 0)
        self.assertEqual(result["suggested_category"]["category_id"], "transportation")

    def test_matched_signals_are_explainable(self) -> None:
        result = self.classify(
            make_ticket(
                subject="School Chromebook issue",
                body="The school Chromebook will not connect to Wi-Fi.",
            )
        )
        technology = next(
            item for item in result["scores"] if item["category_id"] == "technology"
        )
        texts = {signal["text"] for signal in technology["matched_signals"]}
        self.assertIn("school chromebook", texts)
        self.assertIn("chromebook will not", texts)
        self.assertTrue(all(signal["weight"] > 0 for signal in technology["matched_signals"]))

    def test_category_prompt_is_returned(self) -> None:
        result = self.classify(make_ticket())
        self.assertIn("prompt", result["scores"][0])
        self.assertIn("laptops", result["scores"][0]["prompt"])

    def test_scores_are_sorted_and_shares_sum(self) -> None:
        result = self.classify(make_ticket())
        scores = [item["score"] for item in result["scores"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        total_share = sum(item["share"] for item in result["scores"])
        self.assertAlmostEqual(total_share, 1.0, places=3)

    def test_thresholds_and_formula_are_reported(self) -> None:
        result = self.classify(make_ticket())
        self.assertEqual(result["thresholds"]["auto_route"], 0.82)
        self.assertEqual(result["thresholds"]["review"], 0.6)
        self.assertIn("confidence =", result["formula"])

    def test_confidence_labels(self) -> None:
        auto = self.classify(make_ticket())
        self.assertEqual(auto["confidence_label"], "high")
        review = self.classify(
            make_ticket(
                subject="Registration question",
                body="I have a question about registration.",
            )
        )
        self.assertEqual(review["confidence_label"], "medium")
        fallback = self.classify(
            make_ticket(subject="General", body="I have a general question.")
        )
        self.assertEqual(fallback["confidence_label"], "low")

    def test_review_required_flag(self) -> None:
        auto = self.classify(make_ticket())
        self.assertFalse(auto["review_required"])
        fallback = self.classify(
            make_ticket(subject="General", body="I have a general question.")
        )
        self.assertTrue(fallback["review_required"])

    def test_explanation_mentions_top_category(self) -> None:
        result = self.classify(make_ticket())
        self.assertIn("Technology and Devices", result["explanation"])

    def test_urgent_safety_ticket(self) -> None:
        result = self.classify(
            make_ticket(
                subject="Fight in the cafeteria",
                body="There is a fight in the cafeteria right now.",
                urgency="urgent",
            )
        )
        self.assertEqual(result["suggested_category"]["category_id"], "safety")
        self.assertEqual(result["decision"], "auto_route")

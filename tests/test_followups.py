from __future__ import annotations

import copy
import unittest

from src.classifier import classify_ticket
from src.followups import build_follow_up_questions

from tests.helpers import TempProjectCase, make_ticket


class FollowUpTests(TempProjectCase):
    def questions(self, ticket: dict, config: dict | None = None) -> list[str]:
        cfg = config or self.config
        classification = classify_ticket(ticket, self.categories, cfg)
        return build_follow_up_questions(
            ticket, classification, self.categories, cfg
        )

    def test_auto_route_has_no_followups(self) -> None:
        questions = self.questions(make_ticket())
        self.assertEqual(questions, [])

    def test_no_match_uses_generic_fallback_questions(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            )
        )
        self.assertEqual(len(questions), 3)
        self.assertIn("What is the main issue or request?", questions)
        self.assertIn("Is this urgent or a safety concern?", questions)

    def test_ambiguous_ticket_gets_comparison_question(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="Reading and IEP question",
                body="My child needs help with reading and has an IEP.",
            )
        )
        self.assertTrue(
            any(
                "Academic Support and Tutoring" in question
                and "Special Education and Accessibility" in question
                for question in questions
            )
        )

    def test_review_ticket_gets_category_questions(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="Change of address and attendance letter",
                body=(
                    "I need to submit a change of address for my child and also "
                    "fix an attendance letter from last week."
                ),
            )
        )
        self.assertTrue(
            any("Attendance and Absences" in question for question in questions)
        )
        self.assertTrue(any("absence note" in question for question in questions))

    def test_followups_are_limited(self) -> None:
        config = copy.deepcopy(self.config)
        config["classification"]["max_followups"] = 1
        questions = self.questions(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            ),
            config,
        )
        self.assertEqual(len(questions), 1)

    def test_followups_are_unique(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="General question",
                body="I have a general question about the school.",
            )
        )
        self.assertEqual(len(questions), len({question.casefold() for question in questions}))

    def test_followups_are_nonempty_strings(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="Registration question",
                body="I have a question about registration.",
            )
        )
        self.assertTrue(questions)
        self.assertTrue(all(isinstance(question, str) and question.strip() for question in questions))

    def test_questions_use_category_prompt_data(self) -> None:
        questions = self.questions(
            make_ticket(
                subject="IEP question",
                body="I have a question about an IEP.",
            )
        )
        self.assertTrue(any("IEP" in question or "504" in question for question in questions))

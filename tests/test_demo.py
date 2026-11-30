from __future__ import annotations

import unittest

from demo import build_transcript


class DemoTests(unittest.TestCase):
    def test_transcript_is_deterministic(self) -> None:
        first = build_transcript()
        second = build_transcript()
        self.assertEqual(first, second)

    def test_transcript_covers_core_flow(self) -> None:
        text = "\n".join(build_transcript())
        self.assertIn("Education Helpdesk Routing Assistant - Demo", text)
        self.assertIn("Category prompts and departments", text)
        self.assertIn("auto_route=15", text)
        self.assertIn("needs_followup=2", text)
        self.assertIn("needs_review=2", text)
        self.assertIn("Follow-up:", text)
        self.assertIn("Queue before review:", text)
        self.assertIn("Resolved TKT-2003 -> Attendance Office", text)
        self.assertIn("TKT-1014 new route: Facilities Department", text)
        self.assertIn("Raw ticket body present in event log: no", text)
        self.assertIn("Events recorded: 21", text)

    def test_transcript_is_reasonably_short(self) -> None:
        lines = build_transcript()
        self.assertGreater(len(lines), 30)
        self.assertLess(len(lines), 120)

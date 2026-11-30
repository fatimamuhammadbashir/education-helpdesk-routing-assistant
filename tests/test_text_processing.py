from __future__ import annotations

import unittest

from src.text_processing import (
    compact_whitespace,
    contains_phrase,
    first_sentence,
    make_ticket_id,
    normalize_text,
)


class TextProcessingTests(unittest.TestCase):
    def test_compact_whitespace(self) -> None:
        self.assertEqual(compact_whitespace("  a\n\tb   c "), "a b c")

    def test_normalize_text_removes_punctuation(self) -> None:
        self.assertEqual(normalize_text("Wi-Fi: can't log in!"), "wi fi can t log in")

    def test_contains_phrase_matches_whole_phrase(self) -> None:
        text = normalize_text("The school bus route changed.")
        self.assertTrue(contains_phrase(text, "school bus"))
        self.assertTrue(contains_phrase(text, "bus route"))
        self.assertFalse(contains_phrase(text, "bu"))

    def test_contains_phrase_handles_hyphen_variants(self) -> None:
        text = normalize_text("The Wi-Fi is down.")
        self.assertTrue(contains_phrase(text, "wi-fi"))

    def test_make_ticket_id_is_stable(self) -> None:
        first = make_ticket_id("Subject", "Body")
        second = make_ticket_id("Subject", "Body")
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("TKT-"))
        self.assertEqual(len(first), 14)

    def test_first_sentence_uses_first_line(self) -> None:
        self.assertEqual(
            first_sentence("First line.\nSecond line.", 50),
            "First line.",
        )

    def test_first_sentence_truncates(self) -> None:
        value = first_sentence("A" * 100, 20)
        self.assertLessEqual(len(value), 20)
        self.assertTrue(value.endswith("..."))

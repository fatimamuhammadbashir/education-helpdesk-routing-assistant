from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from src.categories import category_index, load_categories


class CategoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.valid = load_categories()
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def load_raw(self, raw: object):
        path = self.tmp / "categories.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        return load_categories(path)

    def test_default_catalog(self) -> None:
        self.assertEqual(self.valid["version"], "1.0")
        self.assertEqual(len(self.valid["categories"]), 13)
        self.assertEqual(self.valid["fallback"]["department"], "Helpdesk Triage")

    def test_all_category_fields(self) -> None:
        for category in self.valid["categories"]:
            with self.subTest(category=category["id"]):
                self.assertTrue(category["prompt"])
                self.assertTrue(category["department"])
                self.assertTrue(category["phrases"])
                self.assertTrue(category["keywords"])
                self.assertTrue(category["follow_up_questions"])
                self.assertIsInstance(category["negative_phrases"], list)

    def test_category_ids_are_unique_and_indexable(self) -> None:
        index = category_index(self.valid)
        self.assertEqual(len(index), len(self.valid["categories"]))
        self.assertEqual(index["technology"]["department"], "IT Helpdesk")

    def test_missing_category_file(self) -> None:
        with self.assertRaises(Exception) as caught:
            load_categories(self.tmp / "missing.json")
        self.assertEqual(caught.exception.code, "validation_error")

    def test_invalid_json(self) -> None:
        path = self.tmp / "categories.json"
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(Exception):
            load_categories(path)

    def test_invalid_utf8(self) -> None:
        path = self.tmp / "categories.json"
        path.write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaises(Exception) as caught:
            load_categories(path)
        self.assertEqual(caught.exception.code, "validation_error")

    def test_catalog_must_be_object(self) -> None:
        with self.assertRaises(Exception):
            self.load_raw([])

    def test_missing_required_keys(self) -> None:
        for key in ("version", "fallback", "categories"):
            with self.subTest(key=key):
                raw = copy.deepcopy(self.valid)
                del raw[key]
                with self.assertRaises(Exception):
                    self.load_raw(raw)

    def test_duplicate_category_id(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["categories"][1]["id"] = raw["categories"][0]["id"]
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_invalid_category_id(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["categories"][0]["id"] = "Not Valid"
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_category_requires_prompt(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["categories"][0]["prompt"] = ""
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_category_requires_phrases(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["categories"][0]["phrases"] = []
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_category_requires_followups(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["categories"][0]["follow_up_questions"] = []
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_fallback_requires_questions(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["fallback"]["questions"] = []
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_fallback_requires_department(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["fallback"]["department"] = ""
        with self.assertRaises(Exception):
            self.load_raw(raw)

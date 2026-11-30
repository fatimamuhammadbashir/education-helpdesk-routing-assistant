from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from src.config import load_config, resolve_project_path, validate_config


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.valid = load_config()
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def load_raw(self, raw: object):
        path = self.tmp / "config.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        return load_config(path)

    def test_default_config_values(self) -> None:
        self.assertEqual(self.valid["version"], "1.0")
        self.assertEqual(
            self.valid["classification"]["auto_route_threshold"], 0.82
        )
        self.assertEqual(self.valid["classification"]["review_threshold"], 0.6)
        self.assertEqual(self.valid["classification"]["minimum_margin"], 0.25)
        self.assertEqual(self.valid["storage"]["tickets_dir"], "var/tickets")

    def test_validate_config_returns_object(self) -> None:
        self.assertIs(validate_config(self.valid), self.valid)

    def test_missing_config_file(self) -> None:
        with self.assertRaises(Exception) as caught:
            load_config(self.tmp / "missing.json")
        self.assertEqual(caught.exception.code, "validation_error")

    def test_invalid_json(self) -> None:
        path = self.tmp / "config.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(Exception) as caught:
            load_config(path)
        self.assertEqual(caught.exception.code, "validation_error")

    def test_invalid_utf8(self) -> None:
        path = self.tmp / "config.json"
        path.write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaises(Exception) as caught:
            load_config(path)
        self.assertEqual(caught.exception.code, "validation_error")

    def test_config_must_be_object(self) -> None:
        with self.assertRaises(Exception) as caught:
            self.load_raw([])
        self.assertEqual(caught.exception.code, "validation_error")

    def test_missing_required_sections(self) -> None:
        for key in ("version", "input", "classification", "routing", "storage"):
            with self.subTest(key=key):
                raw = copy.deepcopy(self.valid)
                del raw[key]
                with self.assertRaises(Exception) as caught:
                    self.load_raw(raw)
                self.assertIn(key, caught.exception.message)

    def test_invalid_input_counts(self) -> None:
        for key in (
            "min_body_characters",
            "max_body_characters",
            "max_subject_characters",
            "max_file_characters",
            "max_tickets_per_file",
            "max_requester_characters",
            "max_school_characters",
        ):
            with self.subTest(key=key):
                raw = copy.deepcopy(self.valid)
                raw["input"][key] = 0
                with self.assertRaises(Exception):
                    self.load_raw(raw)

    def test_body_minimum_must_be_less_than_maximum(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["input"]["min_body_characters"] = raw["input"]["max_body_characters"]
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_allowed_extensions_validation(self) -> None:
        for value in ([], ["json"], [".json", ".json"]):
            with self.subTest(value=value):
                raw = copy.deepcopy(self.valid)
                raw["input"]["allowed_extensions"] = value
                with self.assertRaises(Exception):
                    self.load_raw(raw)

    def test_classification_weights_must_be_positive(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["classification"]["phrase_weight"] = 0
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_negative_weight_must_not_be_positive(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["classification"]["negative_weight"] = 1
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_separation_and_evidence_must_sum_to_one(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["classification"]["separation_weight"] = 0.5
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_review_threshold_must_be_below_auto_threshold(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["classification"]["review_threshold"] = 0.9
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_followup_limit_is_bounded(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["classification"]["max_followups"] = 11
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_review_department_required(self) -> None:
        raw = copy.deepcopy(self.valid)
        raw["routing"]["review_department"] = ""
        with self.assertRaises(Exception):
            self.load_raw(raw)

    def test_storage_paths_required(self) -> None:
        for key in ("tickets_dir", "event_log"):
            with self.subTest(key=key):
                raw = copy.deepcopy(self.valid)
                raw["storage"][key] = ""
                with self.assertRaises(Exception):
                    self.load_raw(raw)

    def test_resolve_project_path(self) -> None:
        relative = resolve_project_path("var/tickets")
        self.assertTrue(relative.is_absolute())
        absolute = self.tmp / "tickets"
        self.assertEqual(resolve_project_path(absolute), absolute)

"""Run: python -m unittest discover -s fine-tuned -p "test_*.py" """

import json
from pathlib import Path
import tempfile
import unittest

import finetune as ft


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.summary = ft.build(cls.out)
        cls.train = ft.read_jsonl(cls.out / "train.jsonl")
        cls.holdout = set(json.loads((ft.HERE / "holdout.json").read_text(encoding="utf-8"))["flags"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_prompt_matches_production(self):
        self.assertEqual(ft.prompt(ft.FLAG_DEFINITIONS), ft.system_prompt())

    def test_holdout_flags_never_reach_training(self):
        self.assertTrue(self.train)
        for row in self.train + ft.read_jsonl(self.out / "validation.jsonl"):
            listed = row["messages"][0]["content"].split("\n\nFlags\n")[1]
            for flag in self.holdout:
                self.assertNotIn(f"- {flag}:", listed, row["id"])

    def test_every_training_quote_is_exact_and_flag_is_listed(self):
        for row in self.train:
            system, user, assistant = (m["content"] for m in row["messages"])
            for fact in json.loads(assistant):
                self.assertIn(fact["evidence"], user, row["id"])
                self.assertIn(f"- {fact['flag']}:", system, row["id"])
                self.assertEqual(fact["said_by_caller"], fact["value"] != "unknown")

    def test_splits_do_not_share_templates_or_records(self):
        train_templates = {r["template"] for r in self.train}
        self.assertFalse(train_templates & set(self.summary["validation_templates"]))
        held = {c["id"].rsplit(":", 1)[0] for c in ft.read_jsonl(self.out / "eval_heldout_flags.jsonl")}
        self.assertTrue(held)
        self.assertFalse(held & {r["id"].split(":")[0] for r in self.train})

    def test_heldout_cases_target_holdout_flags(self):
        for case in ft.read_jsonl(self.out / "eval_heldout_flags.jsonl"):
            self.assertTrue(case["targets"])
            self.assertTrue(set(case["targets"]) <= self.holdout)


class ScoreTests(unittest.TestCase):
    case = {"report": "He fell and is not breathing.", "targets": ["fall"],
            "expected": {"fall": "yes", "breathing_absent": "yes", "chest_pain": "unknown"}}

    def test_counts_hits_misses_false_positives_and_bad_quotes(self):
        reply = json.dumps([
            {"evidence": "He fell", "flag": "fall", "value": "yes", "said_by_caller": True},
            {"evidence": "chest hurts", "flag": "chest_pain", "value": "yes", "said_by_caller": True},
        ])
        result = ft.score(self.case, reply)
        self.assertEqual((result["correct"], result["targets_correct"]), (1, 1))
        self.assertEqual((result["misses"], result["false_positives"], result["nonverbatim_quotes"]), (1, 1, 1))

    def test_unknown_values_and_invalid_json(self):
        reply = json.dumps([{"evidence": "fell", "flag": "fall", "value": "unknown", "said_by_caller": False}])
        self.assertEqual(ft.score(self.case, reply)["targets_correct"], 0)
        self.assertIsNotNone(ft.score(self.case, "not json")["error"])


if __name__ == "__main__":
    unittest.main()

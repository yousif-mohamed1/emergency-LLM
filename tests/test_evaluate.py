import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from najda.evaluate import audit_novelty, compare, load_cases, normalized, read_saved_text, summarize
from najda.rules import RuleConfig, load_config, score_flags
from najda.schema import Flags


ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def test_frozen_batch_has_100_distinct_bilingual_scenarios_and_grouped_split(self):
        cases = load_cases(ROOT / "eval/datasets/fresh-2026-11-18.json")
        self.assertEqual(len(cases), 100)
        self.assertEqual(sum(c["split"] == "holdout" for c in cases), 30)
        self.assertEqual(len({normalized(t) for c in cases for t in c["reports"].values()}), 200)
        self.assertEqual(len({c["category"] for c in cases}), 12)

    def test_unknown_and_extraction_failure_cannot_score_as_a_correct_denial(self):
        case = {"expected": {"animal_bite": "no", "gunshot_or_stab": "unknown"}}
        self.assertEqual(len(compare(case, {})), 1)
        self.assertEqual(len(compare(case, {}, "server down")), 2)
        self.assertEqual(compare(case, {"animal_bite": {"value": "no"}}), [])

    def test_registry_rejects_case_and_punctuation_variants_and_detects_near_copies(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            registry = root / "seen.jsonl"
            registry.write_text(json.dumps({"id": "old", "text": "A visitor is locked in the elevator near reception."}), encoding="utf-8")
            case = {"id": "new", "reports": {"en": "A VISITOR is locked in the elevator near reception!"}}
            empty = SimpleNamespace(proposals=(), invented=())
            with patch("najda.evaluate.load_workbook_reports", return_value=empty):
                with self.assertRaisesRegex(ValueError, "Repeated report"):
                    audit_novelty([case], root, registry)
                case["reports"]["en"] = "A visitor is locked in the elevator near the reception desk."
                self.assertTrue(audit_novelty([case], root, registry)["near_matches_for_review"])

    def test_reads_windows_utf16_logs(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "old.txt"
            path.write_text("دخان", encoding="utf-16")
            self.assertEqual(read_saved_text(path), "دخان")

    def test_summary_counts_errors_and_all_attempt_quotes(self):
        case = {"expected": {"animal_bite": "yes", "gunshot_or_stab": "unknown"}}
        record = {"id": "one", "category": "animal_bite", "language": "en", "report": "A dog bit him.",
                  "expected": case["expected"], "error": "invalid JSON", "flags": {}, "levels": {},
                  "mismatches": compare(case, {}, "invalid JSON"), "cleared_flags": [], "latency_ms": 150,
                  "raw_replies": [{"message": {"content": json.dumps([
                      {"value": "yes", "evidence": "a dog bit him"}, {"value": "yes", "evidence": "A dog bit him."}])}}]}
        summary = summarize([record])
        self.assertEqual(summary["extraction_failures"], 1)
        self.assertEqual(summary["checks_correct"], 0)
        self.assertEqual(summary["raw_nonverbatim_quotes_all_attempts"], 1)
        self.assertEqual(summary["raw_known_observations_all_attempts"], 2)
        self.assertEqual(summary["false_assertions_on_expected_unknown"], 0)


class ReviewAlertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config, cls.recommendations = load_config(ROOT / "config")
        cls.config = cls.config.model_copy(update={"status": "approved"})

    def score(self, **values):
        observations = {flag: {"value": value, "evidence": flag, "said_by_caller": True} for flag, value in values.items()}
        observations.update({flag: {"value": "yes", "evidence": flag, "said_by_caller": True}
                             for flag in ("location_given", "has_usable_detail")})
        return score_flags(" ".join(observations), Flags.model_validate(observations), self.config, self.recommendations, language="ar-EG")

    def test_review_flags_follow_owner_approved_policy_extensions(self):
        self.assertEqual(len(self.config.review_alerts), 17)
        for alert in self.config.review_alerts:
            with self.subTest(flag=alert.flag):
                result = self.score(**{alert.flag: "yes"})
                self.assertTrue(result.needs_human_review)
                expected = ("CRITICAL" if alert.flag in ("arson_attempt", "weapon_assault")
                            else "HIGH" if alert.flag in ("digit_amputation", "machinery_entrapment", "chemical_spill", "confined_space_incident", "electrical_hazard", "pregnancy_bleeding", "suspicious_package")
                            else "MEDIUM" if alert.flag in ("animal_bite", "heat_exposure", "diabetes_related_problem", "water_flooding", "lift_entrapment", "stalking_or_harassment")
                            else "NONE")
                self.assertEqual(result.overall_level, expected)
                self.assertIn(alert.question["ar-EG"], result.questions_to_ask)
                self.assertTrue(any(r.startswith(alert.flag + ":") for r in result.review_reasons))
                denied = self.score(**{alert.flag: "no"})
                self.assertFalse(any(r.startswith(alert.flag + ":") for r in denied.review_reasons))

    def test_alerts_preserve_existing_danger_rules_and_send_threshold(self):
        result = self.score(weapon_assault="yes", weapon_present="yes", responds_to_voice="no")
        self.assertEqual(result.services["police"].level, "CRITICAL")
        self.assertEqual(result.services["ambulance"].level, "CRITICAL")
        self.assertTrue(result.ambulance_send_recommended)
        result = self.score(allergy_reported="yes", breathing_difficulty="yes")
        self.assertEqual(result.services["ambulance"].level, "HIGH")
        self.assertTrue(result.ambulance_send_recommended)

    def test_review_config_rejects_unknown_flags_missing_languages_and_duplicates(self):
        data = self.config.model_dump()
        alert = data["review_alerts"][0]
        for alerts in ([{**alert, "flag": "not_a_flag"}], [{**alert, "question": {"en": "Question?"}}], [alert, alert]):
            with self.assertRaises(ValueError):
                RuleConfig.model_validate({**data, "review_alerts": alerts})


if __name__ == "__main__":
    unittest.main()

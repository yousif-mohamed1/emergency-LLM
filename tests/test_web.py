from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from najda.schema import Flags
from najda.extract import CONTEXT_TOKENS, PROMPT_VERSION, ExtractionError
from najda.web import LocalServer, analyze_report, ollama_status


CONFIG = Path(__file__).resolve().parents[1] / "config"


class WebTests(unittest.TestCase):
    def setUp(self):
        self.analyzer = Mock(return_value={"advisory_only": True, "overall_level": "HIGH"})
        self.server = LocalServer(0, CONFIG, analyzer=self.analyzer,
                                  health=lambda: {"ready": True, "message": "Local model ready"})
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, path, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        request_headers = {"Content-Type": "application/json", "X-Najda-Token": self.server.token}
        request_headers.update(headers or {})
        try:
            connection.request("POST" if body is not None else "GET", path,
                               json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None,
                               request_headers)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def test_serves_only_ui_assets_not_workbook_or_config(self):
        for path in ("/", "/app.js", "/app.css"):
            status, headers, body = self.request(path)
            self.assertEqual(status, 200)
            self.assertTrue(body)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/Final%20V_1.xlsx", "/config/rules.yaml", "/../rules.py"):
            self.assertEqual(self.request(path)[0], 404)

    def test_status_exposes_model_readiness_and_threshold(self):
        status, _, body = self.request("/api/status")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(data["ready"])
        self.assertEqual(data["ambulance_threshold"], "HIGH")
        self.assertEqual(data["token"], self.server.token)
        self.assertEqual(data["context"], CONTEXT_TOKENS)
        self.assertEqual(data["prompt_version"], PROMPT_VERSION)

    def test_connection_label_does_not_claim_inference_succeeded(self):
        with patch("najda.web.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"models":[{"name":"qwen3.5:4b"}]}'
            self.assertEqual(ollama_status(), {"ready": True, "message": "Ollama connected · Qwen installed"})
            connection.return_value.close.assert_called_once()

    def test_original_arabic_text_reaches_pipeline_without_normalization(self):
        report = "  في نار\nفي البيت.  "
        self.assertEqual(self.request("/api/analyze", {"report": report, "language": "ar-EG"})[0], 200)
        self.analyzer.assert_called_once_with(report, "ar-EG", CONFIG.resolve())

    def test_invalid_reports_never_reach_model(self):
        for body in ({"report": "  ", "language": "en"}, {"report": "x" * 4001, "language": "en"},
                     {"report": "help", "language": "fr"}, {"report": 123, "language": "en"},
                     {"report": "help", "language": "en", "model": "remote"}, []):
            self.assertEqual(self.request("/api/analyze", body)[0], 400)
        self.analyzer.assert_not_called()

    def test_foreign_origin_host_and_missing_token_are_rejected(self):
        body = {"report": "help", "language": "en"}
        for headers in ({"Origin": "https://foreign.example"}, {"Host": "foreign.example"}, {"X-Najda-Token": ""}):
            self.assertEqual(self.request("/api/analyze", body, headers)[0], 403)
        self.analyzer.assert_not_called()

    def test_requires_json_and_limits_body_size(self):
        self.assertEqual(self.request("/api/analyze", {}, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("/api/analyze", {"report": "x" * 40000, "language": "en"})[0], 413)
        self.analyzer.assert_not_called()

    def test_concurrent_inference_is_rejected_without_queuing(self):
        with self.server.inference_lock:
            self.assertEqual(self.request("/api/analyze", {"report": "help", "language": "en"})[0], 409)
        self.analyzer.assert_not_called()

    def test_failure_is_not_a_successful_none_assessment_and_lock_releases(self):
        self.analyzer.side_effect = OSError("Ollama unavailable")
        status, _, body = self.request("/api/analyze", {"report": "help", "language": "en"})
        self.assertEqual(status, 503)
        self.assertNotIn("overall_level", json.loads(body))
        self.assertFalse(self.server.inference_lock.locked())

    def test_model_and_validation_failures_have_distinct_actionable_errors(self):
        for error, expected_status, code in (
            (ExtractionError("private raw reply"), 503, "extraction_failed"),
            (TimeoutError("private raw reply"), 504, "model_timeout"),
            (OSError("private raw reply"), 503, "model_unavailable"),
            (RuntimeError("private raw reply"), 503, "model_unavailable"),
            (ValueError("private raw reply"), 503, "validation_failed"),
        ):
            with self.subTest(code=code):
                self.analyzer.side_effect = error
                status, _, body = self.request("/api/analyze", {"report": "help", "language": "en"})
                data = json.loads(body)
                self.assertEqual(status, expected_status)
                self.assertEqual(data["error_code"], code)
                self.assertNotIn("private raw reply", data["error"])
                self.assertNotIn("overall_level", data)
                self.assertFalse(self.server.inference_lock.locked())
                if code == "extraction_failed":
                    self.assertIn("Qwen replied", data["error"])

    def test_analysis_preserves_cleanup_and_exact_evidence_in_export(self):
        report = "He is not responding."
        flags = Flags.model_validate({"responds_to_voice": {
            "value": "no", "evidence": report, "said_by_caller": True,
        }})
        note = [{"quote": report, "meaning": "Unsure how much bleeding.", "about": "patient", "status": "uncertain"}]
        def extract(text, on_cleanup, on_reply, notes):
            on_reply({"message": {"content": json.dumps([{"flag": "breathing_absent", "value": "unknown"}])}})
            self.assertEqual(notes, note)
            on_cleanup(("smoke_visible",))
            return flags
        with patch("najda.web.extract_flags", side_effect=extract), patch("najda.web.understand", return_value=note):
            result = analyze_report(report, "en", CONFIG)
        self.assertEqual(result["understanding"], note)
        self.assertEqual(result["questions_to_ask"], ["Where exactly is the incident?", "Is the person breathing?"])
        self.assertEqual(result["services"]["ambulance"]["level"], "CRITICAL")
        self.assertEqual(result["report"], report)
        self.assertEqual(result["cleared_flags"], ["smoke_visible"])
        self.assertTrue(result["needs_human_review"])
        self.assertFalse(result["model"]["fallback_used"])
        self.assertEqual(result["source"], "text")
        self.assertGreaterEqual(result["latency_ms"], 0)

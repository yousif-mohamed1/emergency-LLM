import unittest
from unittest.mock import patch

from najda.smoke import DEFAULT_MODEL, check_model


class SmokeTests(unittest.TestCase):
    def test_accepts_arabic_reply_with_full_gpu_loading(self):
        reply = {"message": {"content": "أهلاً وسهلاً"}, "done": True}
        running = {"models": [{"name": DEFAULT_MODEL, "size": 3000, "size_vram": 3000}]}

        with patch("najda.smoke.request", side_effect=[reply, running]):
            self.assertEqual(check_model(DEFAULT_MODEL), "أهلاً وسهلاً")

    def test_rejects_partial_gpu_loading(self):
        reply = {"message": {"content": "أهلاً"}, "done": True}
        running = {"models": [{"name": DEFAULT_MODEL, "size": 3000, "size_vram": 2000}]}

        with patch("najda.smoke.request", side_effect=[reply, running]):
            with self.assertRaisesRegex(RuntimeError, "GPU"):
                check_model(DEFAULT_MODEL)

    def test_rejects_non_arabic_reply(self):
        reply = {"message": {"content": "Hello"}, "done": True}

        with patch("najda.smoke.request", return_value=reply):
            with self.assertRaisesRegex(RuntimeError, "Arabic"):
                check_model(DEFAULT_MODEL)

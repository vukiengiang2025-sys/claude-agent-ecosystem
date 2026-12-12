from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from telegram_digest import build_digest, send_message


class TelegramDigestTests(unittest.TestCase):
    def test_digest_summarizes_snapshot_and_escapes_untrusted_fields(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            (data / "resources.json").write_text(json.dumps([{
                "name": "<b>Unsafe</b>",
                "url": "javascript:alert(1)",
                "evaluation": {"score": 82},
                "security": {"status": "review_required", "findings": ["Review <script>"]},
            }]), encoding="utf-8")
            (data / "discoveries.json").write_text(
                json.dumps({"changes": [{"type": "new", "name": "new project"}]}),
                encoding="utf-8",
            )
            (data / "state.json").write_text(
                json.dumps({"last_successful_run_at": "2026-12-12T00:00:00+00:00"}),
                encoding="utf-8",
            )
            message = build_digest(data)
        self.assertIn("Tài nguyên: <b>1</b>", message)
        self.assertIn("Phát hiện mới ở lần quét gần nhất: <b>1</b>", message)
        self.assertIn("&lt;b&gt;Unsafe&lt;/b&gt;", message)
        self.assertNotIn('href="javascript:', message)
        self.assertIn("&lt;script&gt;", message)

    def test_sends_html_payload_to_telegram(self):
        response = io.BytesIO(json.dumps({"ok": True, "result": {"message_id": 1}}).encode())
        with patch("telegram_digest.urllib.request.urlopen", return_value=response) as urlopen:
            send_message("bot-token", "chat-1", "<b>Hello</b>")
        request = urlopen.call_args.args[0]
        self.assertIn("/botbot-token/sendMessage", request.full_url)
        payload = json.loads(request.data)
        self.assertEqual(payload["chat_id"], "chat-1")
        self.assertEqual(payload["parse_mode"], "HTML")

    def test_telegram_failure_does_not_leak_bot_token(self):
        response = io.BytesIO(json.dumps({"ok": False, "error_code": 400}).encode())
        with patch("telegram_digest.urllib.request.urlopen", return_value=response):
            with self.assertRaises(RuntimeError) as error:
                send_message("private-token", "chat-1", "test")
        self.assertNotIn("private-token", str(error.exception))

    def test_requires_credentials(self):
        with self.assertRaises(ValueError):
            send_message("", "chat-1", "test")


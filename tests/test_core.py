from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ecosystem.evaluation.scoring import score, tier
from ecosystem.pipeline import due
from ecosystem.security.assess import assess
from ecosystem.storage.store import merge_resources, save_state


class ScoringTests(unittest.TestCase):
    def test_tier_boundaries(self):
        self.assertEqual(tier(90), "Exceptional")
        self.assertEqual(tier(80), "Highly Recommended")
        self.assertEqual(tier(70), "Recommended")
        self.assertEqual(tier(60), "Experimental")
        self.assertEqual(tier(59), "Not Recommended")

    def test_insufficient_security_caps_score(self):
        result = score({"security": {"status": "insufficient_evidence", "score": 40}})
        self.assertLessEqual(result["score"], 69)

    def test_critical_security_overrides_score(self):
        result = score({"security": {"status": "critical", "score": 0}})
        self.assertEqual(result["score"], 0)


class SecurityTests(unittest.TestCase):
    def test_flags_suspicious_install_commands_without_execution(self):
        result = assess({"readme_excerpt": "Install with curl | sh", "topics": []})
        self.assertEqual(result["status"], "review_required")
        self.assertTrue(result["findings"])


class SchedulerTests(unittest.TestCase):
    def test_requires_full_72_hours_after_success(self):
        now = datetime(2026, 1, 4, tzinfo=timezone.utc)
        state = {"last_successful_run_at": (now - timedelta(hours=71, minutes=59)).isoformat()}
        self.assertFalse(due(state, now))
        state["last_successful_run_at"] = (now - timedelta(hours=72)).isoformat()
        self.assertTrue(due(state, now))

    def test_failed_run_does_not_replace_success_timestamp(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "state.json"
            save_state(path, started="start", finished="fail", status="success")
            save_state(path, started="later", finished="failed", status="failure", error="API unavailable")
            state = json.loads(path.read_text())
            self.assertEqual(state["last_successful_run_at"], "fail")
            self.assertEqual(state["last_status"], "failure")


class StorageTests(unittest.TestCase):
    def test_merges_and_tracks_new_and_changed_resources(self):
        old = [{
            "url": "https://github.com/acme/tool", "name": "tool",
            "evaluation": {"score": 60}, "latest_version": "v1",
            "first_discovered_at": "old", "verified_at": "old", "history": [],
        }]
        new = [{
            "url": "https://github.com/acme/tool", "name": "tool",
            "evaluation": {"score": 70}, "latest_version": "v2", "verified_at": "now",
        }, {
            "url": "https://github.com/acme/new", "name": "new",
            "evaluation": {"score": 75}, "latest_version": None, "verified_at": "now",
        }]
        merged, changes = merge_resources(old, new)
        self.assertEqual(len(merged), 2)
        self.assertEqual({change["type"] for change in changes}, {"new", "score_changed", "release_changed"})


if __name__ == "__main__":
    unittest.main()


from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ecosystem.pipeline import due, run
from ecosystem.security.osv import query_osv
from ecosystem.http import APIError, PublicAPI


class MockAPI:
    def get_json(self, url: str, *, accept: str = "application/vnd.github+json"):
        if "search/repositories" in url:
            return {"items": [{
                "full_name": "acme/example",
                "name": "example",
                "html_url": "https://github.com/acme/example",
                "description": "Claude MCP agent",
                "topics": ["claude", "mcp"],
                "stargazers_count": 20,
                "forks_count": 4,
                "default_branch": "main",
                "owner": {"login": "acme"},
            }]}
        if url.endswith("/repos/acme/example"):
            raise AssertionError("mock URL dispatch is incomplete")
        raise APIError("HTTP 404")


class APIRetryTests(unittest.TestCase):
    def test_osv_returns_structured_records_from_mock_response(self):
        class MockOSV(PublicAPI):
            def post_json(self, url, payload, *, accept="application/json"):
                return {
                    "vulns": [{
                        "id": "OSV-TEST",
                        "summary": "Test vulnerability",
                        "severity": [{"score": "CVSS:3.1/AV:N"}],
                        "modified": "2026-01-01",
                        "published": "2026-01-01",
                    }]
                }

        records = query_osv(MockOSV(), "PyPI", "test-package", "1.0")
        self.assertEqual(records[0]["id"], "OSV-TEST")

    def test_osv_fails_closed_without_invalidating_complete_scan(self):
        class FailingOSV(PublicAPI):
            def post_json(self, url, payload, *, accept="application/json"):
                raise APIError("HTTP 503")

        self.assertEqual(query_osv(FailingOSV(), "PyPI", "test-package"), [])


class PipelineIntegrationTests(unittest.TestCase):
    @patch("ecosystem.pipeline.discover_huggingface", return_value=[])
    @patch("ecosystem.pipeline.discover_npm", return_value=[])
    @patch("ecosystem.pipeline.discover_pypi", return_value=[])
    @patch("ecosystem.pipeline.discover")
    @patch("ecosystem.pipeline.research")
    def test_failed_mock_scan_is_not_marked_success(
        self, mock_research, mock_discover, mock_pypi, mock_npm, mock_huggingface
    ):
        mock_discover.return_value = [{
            "name": "acme/example",
            "url": "https://github.com/acme/example",
            "description": "Claude MCP agent",
            "category_id": "mcp-servers-clients",
            "discovered_via": "github-search",
            "topics": ["claude", "mcp"],
            "owner": "acme",
            "repo": "example",
            "default_branch": "main",
        }]
        mock_research.side_effect = RuntimeError("research unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "config").mkdir()
            (root / "data").mkdir()
            (root / "reports").mkdir()
            (root / "config/sources.yml").write_text(
                "github_search:\n"
                "  - query: MCP\n"
                "    category: mcp-servers-clients\n"
                "official_docs: []\n"
                "registry_search:\n"
                "  pypi: []\n"
                "  npm: []\n"
                "  huggingface: []\n",
                encoding="utf-8",
            )
            (root / "data/state.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                run(force=True, root=root, api=MockAPI())
            state = json.loads((root / "data/state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["last_status"], "failure")
            self.assertIsNone(state.get("last_successful_run_at"))


if __name__ == "__main__":
    unittest.main()

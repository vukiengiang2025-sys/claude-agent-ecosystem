"""Gather public GitHub metadata without cloning or executing repository code."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Any

from ecosystem.http import APIError, PublicAPI, api_url


def research(api: PublicAPI, candidate: dict[str, Any]) -> dict[str, Any]:
    owner, repo = candidate["owner"], candidate["repo"]
    base = f"repos/{owner}/{repo}"
    metadata = api.get_json(api_url(base))
    readme = _optional(api, f"{base}/readme")
    release = _optional(api, f"{base}/releases/latest")
    commits = _optional(api, f"{base}/commits", {"per_page": "5"})
    issues = _optional(api, f"{base}/issues", {"state": "open", "per_page": "5"})
    closed_issues = _optional(api, f"{base}/issues", {"state": "closed", "per_page": "5"})
    pulls = _optional(api, f"{base}/pulls", {"state": "all", "per_page": "5"})
    advisories = _optional(api, f"{base}/dependabot/alerts", {"per_page": "5"})
    secret_alerts = _optional(api, f"{base}/secret-scanning/alerts", {"per_page": "5"})
    manifests = _github_manifest_metadata(api, base)
    readme_text = ""
    if isinstance(readme, dict) and readme.get("content"):
        try:
            readme_text = base64.b64decode(readme["content"]).decode("utf-8", "replace")[:12000]
        except (ValueError, KeyError):
            readme_text = ""
    now = datetime.now(timezone.utc).isoformat()
    return {
        **candidate,
        "description": metadata.get("description") or candidate["description"],
        "url": metadata.get("html_url", candidate["url"]),
        "license": (metadata.get("license") or {}).get("spdx_id"),
        "stars": metadata.get("stargazers_count", 0),
        "forks": metadata.get("forks_count", 0),
        "open_issues": metadata.get("open_issues_count", 0),
        "archived": metadata.get("archived", False),
        "pushed_at": metadata.get("pushed_at"),
        "created_at": metadata.get("created_at"),
        "default_branch": metadata.get("default_branch", candidate["default_branch"]),
        "topics": metadata.get("topics") or candidate["topics"],
        "readme_excerpt": readme_text[:4000],
        "readme_url": f'{candidate["url"]}/blob/{metadata.get("default_branch", "main")}/README.md',
        "latest_version": (release or {}).get("tag_name"),
        "release_url": (release or {}).get("html_url"),
        "release_published_at": (release or {}).get("published_at"),
        "recent_commit_dates": [
            item.get("commit", {}).get("committer", {}).get("date")
            for item in (commits if isinstance(commits, list) else [])
        ],
        "open_issue_sample": [
            item.get("title", "") for item in (issues if isinstance(issues, list) else [])
            if "pull_request" not in item
        ],
        "closed_issue_sample": [
            item.get("title", "") for item in (closed_issues if isinstance(closed_issues, list) else [])
            if "pull_request" not in item
        ],
        "recent_pull_requests": [
            {
                "title": item.get("title"),
                "state": item.get("state"),
                "merged": bool(item.get("merged_at")),
                "updated_at": item.get("updated_at"),
            }
            for item in (pulls if isinstance(pulls, list) else [])
        ],
        "dependabot_alerts": [
            {"number": item.get("number"), "state": item.get("state")}
            for item in (advisories if isinstance(advisories, list) else [])
        ],
        "secret_scanning_alerts": [
            {"number": item.get("number"), "state": item.get("state"), "secret_type": item.get("secret_type")}
            for item in (secret_alerts if isinstance(secret_alerts, list) else [])
        ],
        "dependency_manifests": manifests,
        "osv_vulnerabilities": [],
        "verified_at": now,
        "evidence": [
            {"kind": "github-repository-metadata", "url": candidate["url"], "observed_at": now},
            {"kind": "readme-excerpt", "url": f'{candidate["url"]}/blob/{metadata.get("default_branch", "main")}/README.md', "observed_at": now},
        ],
    }


def _optional(api: PublicAPI, path: str, params: dict[str, str] | None = None) -> Any:
    try:
        return api.get_json(api_url(path, params))
    except APIError as error:
        return None


def _github_manifest_metadata(api: PublicAPI, base: str) -> list[dict[str, str]]:
    names = (
        "package.json", "package-lock.json", "requirements.txt",
        "pyproject.toml", "Pipfile", "Cargo.toml", "go.mod",
    )
    found: list[dict[str, str]] = []
    try:
        root = api.get_json(api_url(f"{base}/contents"))
        if isinstance(root, list):
            for item in root[:100]:
                if isinstance(item, dict) and item.get("name"):
                    found.append({
                        "path": item["name"],
                        "download_url": item.get("download_url") or f'{item.get("html_url", "")}',
                    })
    except APIError:
        pass
    for name in names:
        try:
            item = api.get_json(api_url(f"{base}/contents/{name}"))
        except APIError:
            continue
        if isinstance(item, dict) and item.get("download_url"):
            found.append({"path": name, "download_url": item["download_url"]})
    return found


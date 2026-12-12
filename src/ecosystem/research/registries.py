"""Public metadata adapters for package/model registries."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any


def research(candidate: dict[str, Any]) -> dict[str, Any]:
    package_type = candidate["package_type"]
    result = dict(candidate)
    now = datetime.now(timezone.utc).isoformat()
    try:
        if package_type == "pypi":
            name = candidate["name"]
            url = f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json"
            payload = _get_json(url)
            info = payload.get("info", {})
            result.update({
                "description": info.get("summary") or candidate["description"],
                "latest_version": info.get("version"),
                "license": info.get("license"),
                "release_url": info.get("project_url") or candidate["url"],
                "readme_excerpt": (info.get("description") or "")[:4000],
                "readme_url": candidate["url"],
            })
        elif package_type == "npm":
            name = candidate["name"]
            url = f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@/')}"
            payload = _get_json(url)
            dist_tags = payload.get("dist-tags", {})
            latest = dist_tags.get("latest")
            current = (payload.get("versions", {}).get(latest, {}) if latest else {})
            result.update({
                "description": payload.get("description") or candidate["description"],
                "latest_version": latest,
                "license": current.get("license") or payload.get("license"),
                "release_url": candidate["url"],
                "readme_excerpt": (payload.get("readme") or "")[:4000],
                "readme_url": candidate["url"],
            })
        else:
            name = candidate["name"]
            url = f"https://huggingface.co/api/models/{urllib.parse.quote(name, safe='/')}"
            payload = _get_json(url)
            siblings = payload.get("siblings", [])
            result.update({
                "latest_version": payload.get("sha"),
                "release_url": candidate["url"],
                "readme_excerpt": "",
                "readme_url": candidate["url"],
                "downloads": payload.get("downloads", 0),
                "source_files": [item.get("rfilename") for item in siblings[:20] if item.get("rfilename")],
            })
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        result.setdefault("latest_version", None)
    result.update({
        "archived": False,
        "pushed_at": None,
        "open_issues": 0,
        "forks": 0,
        "stars": result.get("stars", 0),
        "dependabot_alerts": [],
        "verified_at": now,
        "evidence": [{
            "kind": f"{package_type}-registry-metadata",
            "url": candidate["url"],
            "observed_at": now,
        }],
    })
    return result


def _get_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "claude-agent-ecosystem/0.1"})
    with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
        return json.loads(response.read().decode("utf-8"))

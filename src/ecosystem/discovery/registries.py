"""Discovery adapters for public package and model registries."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from ecosystem.http import APIError


def discover_pypi(queries: list[str], per_query: int = 10) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for query in queries:
        url = f"https://pypi.org/search/?q={urllib.parse.quote(query)}"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "claude-agent-ecosystem/0.1"})
            with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
                html = response.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError):
            continue
        seen = set()
        marker = 'href="/project/'
        for segment in html.split(marker)[1:]:
            name = segment.split("/", 1)[0].split('"', 1)[0].strip()
            key = name.lower()
            if not name or key in seen:
                continue
            seen.add(key)
            candidates.append({
                "name": name,
                "url": f"https://pypi.org/project/{urllib.parse.quote(name)}/",
                "description": f"PyPI package discovered for query: {query}",
                "category_id": "model-integration",
                "discovered_via": "pypi",
                "package_id": f"pypi:{key}",
                "package_type": "pypi",
                "stars": 0,
                "topics": [],
            })
            if len(seen) >= per_query:
                break
    return _deduplicate(candidates)


def discover_npm(queries: list[str], per_query: int = 10) -> list[dict[str, Any]]:
    import urllib.error

    candidates: list[dict[str, Any]] = []
    for query in queries:
        url = f"https://registry.npmjs.org/-/v1/search?{urllib.parse.urlencode({'text': query, 'size': per_query})}"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "claude-agent-ecosystem/0.1"})
            with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            continue
        for result in payload.get("objects", []):
            package = result.get("package", {})
            name = package.get("name", "")
            if not name:
                continue
            candidates.append({
                "name": name,
                "url": f"https://www.npmjs.com/package/{urllib.parse.quote(name, safe='@/')}",
                "description": package.get("description") or f"npm package discovered for query: {query}",
                "category_id": "cli-tools",
                "discovered_via": "npm",
                "package_id": f"npm:{name.lower()}",
                "package_type": "npm",
                "stars": 0,
                "topics": [],
            })
    return _deduplicate(candidates)


def discover_huggingface(queries: list[str], per_query: int = 10) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for query in queries:
        url = f"https://huggingface.co/api/models?{urllib.parse.urlencode({'search': query, 'sort': 'downloads', 'limit': per_query})}"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "claude-agent-ecosystem/0.1"})
            with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            continue
        for model in payload:
            name = model.get("id", "")
            if not name:
                continue
            candidates.append({
                "name": name,
                "url": f"https://huggingface.co/{urllib.parse.quote(name, safe='/')}",
                "description": f"Hugging Face model discovered for query: {query}",
                "category_id": "local-ai",
                "discovered_via": "huggingface",
                "package_id": f"huggingface:{name.lower()}",
                "package_type": "huggingface",
                "stars": model.get("downloads", 0),
                "topics": model.get("tags", [])[:30],
            })
    return _deduplicate(candidates)


def _deduplicate(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        identity = candidate.get("package_id") or candidate["url"].lower()
        result.setdefault(identity, candidate)
    return list(result.values())

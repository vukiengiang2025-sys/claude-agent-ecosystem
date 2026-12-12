"""GitHub search-based discovery; repository content is treated as untrusted data."""
from __future__ import annotations

from typing import Any

from ecosystem.http import PublicAPI, api_url


def discover(api: PublicAPI, searches: list[dict[str, str]], per_query: int = 15) -> list[dict[str, Any]]:
    discovered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in searches:
        response = api.get_json(
            api_url("search/repositories", {
                "q": f'{source["query"]} fork:false archived:false',
                "sort": "updated",
                "order": "desc",
                "per_page": str(min(per_query, 30)),
            })
        )
        for item in response.get("items", []):
            url = (item.get("html_url") or "").rstrip("/").lower()
            if not url or url in seen:
                continue
            seen.add(url)
            discovered.append({
                "name": item.get("full_name") or item.get("name", ""),
                "url": item.get("html_url", ""),
                "description": item.get("description") or "",
                "category_id": source["category"],
                "discovered_via": "github-search",
                "topics": item.get("topics") or [],
                "stars": item.get("stargazers_count", 0),
                "forks": item.get("forks_count", 0),
                "default_branch": item.get("default_branch") or "main",
                "owner": (item.get("owner") or {}).get("login", ""),
                "repo": item.get("name", ""),
            })
    return discovered


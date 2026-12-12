from __future__ import annotations

from typing import Any

from ecosystem.http import APIError, PublicAPI


def query_osv(api: PublicAPI, ecosystem: str, package: str, version: str | None = None) -> list[dict[str, Any]]:
    payload: dict[str, Any] = {
        "package": {"ecosystem": ecosystem, "name": package},
    }
    if version:
        payload["version"] = version
    try:
        response = api.post_json("https://api.osv.dev/v1/query", payload)
    except APIError:
        return []
    vulns = response.get("vulns", [])
    return [
        {
            "id": vuln.get("id"),
            "summary": vuln.get("summary"),
            "severity": [
                rating.get("score")
                for rating in vuln.get("severity", [])
                if rating.get("score")
            ],
            "modified": vuln.get("modified"),
            "published": vuln.get("published"),
        }
        for vuln in vulns
    ]

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def merge_resources(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    indexed = {_identity(item): item for item in old}
    changes: list[dict[str, Any]] = []
    for resource in new:
        key = _identity(resource)
        previous = indexed.get(key)
        if previous is None:
            resource["first_discovered_at"] = resource["verified_at"]
            resource["history"] = [{"at": resource["verified_at"], "event": "discovered", "score": resource["evaluation"]["score"]}]
            changes.append({"type": "new", "name": resource["name"], "url": resource["url"]})
        else:
            resource["first_discovered_at"] = previous.get("first_discovered_at", resource["verified_at"])
            history = previous.get("history", [])
            old_score = previous.get("evaluation", {}).get("score")
            current_score = resource["evaluation"]["score"]
            if old_score != current_score:
                history.append({"at": resource["verified_at"], "event": "score_changed", "previous": old_score, "score": current_score})
                changes.append({"type": "score_changed", "name": resource["name"], "from": old_score, "to": current_score})
            old_status = previous.get("security", {}).get("status")
            current_status = resource.get("security", {}).get("status")
            if old_status and old_status != current_status:
                history.append({
                    "at": resource["verified_at"],
                    "event": "security_status_changed",
                    "previous": old_status,
                    "status": current_status,
                })
                changes.append({
                    "type": "security_status_changed",
                    "name": resource["name"],
                    "url": resource["url"],
                    "from": old_status,
                    "to": current_status,
                })
            if previous.get("latest_version") != resource.get("latest_version"):
                history.append({"at": resource["verified_at"], "event": "release_changed", "previous": previous.get("latest_version"), "version": resource.get("latest_version")})
                changes.append({"type": "release_changed", "name": resource["name"], "version": resource.get("latest_version")})
            resource["history"] = history[-50:]
        indexed[key] = resource
    return sorted(indexed.values(), key=lambda item: item.get("evaluation", {}).get("score", 0), reverse=True), changes


def _identity(resource: dict[str, Any]) -> str:
    url = resource.get("url", "").rstrip("/").lower()
    if url:
        return url
    return f'{resource.get("package_id", "")}:{resource.get("name", "").strip().lower()}'


def find_duplicate_resources(resources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for resource in resources:
        identity = resource.get("package_id")
        if not identity:
            identity = "url:" + resource.get("url", "").rstrip("/").lower()
        groups.setdefault(identity, []).append(resource)
    return [
        {"identity": identity, "resources": [item["url"] for item in items]}
        for identity, items in groups.items()
        if len(items) > 1
    ]


def save_state(path: Path, *, started: str, finished: str, status: str, error: str | None = None) -> None:
    previous = load_json(path, {})
    state = {
        **previous,
        "last_started_at": started,
        "last_finished_at": finished,
        "last_status": status,
        "last_error": error,
    }
    if status == "success":
        state["last_successful_run_at"] = finished
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(path, state)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


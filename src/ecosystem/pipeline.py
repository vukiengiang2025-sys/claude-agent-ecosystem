from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

from ecosystem.discovery.github import discover
from ecosystem.evaluation.scoring import score
from ecosystem.http import PublicAPI
from ecosystem.reporting.report import render
from ecosystem.research.github import research
from ecosystem.security.assess import assess
from ecosystem.storage.store import load_json, merge_resources, save_json, save_state, utc_now

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def due(state: dict[str, Any], now: datetime | None = None, interval_hours: int = 72) -> bool:
    last = state.get("last_successful_run_at")
    if not last:
        return True
    previous = datetime.fromisoformat(last.replace("Z", "+00:00"))
    current = now or datetime.now(timezone.utc)
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=timezone.utc)
    return current - previous >= timedelta(hours=interval_hours)


def run(force: bool = False, root: Path = ROOT, api: PublicAPI | None = None) -> bool:
    data = root / "data"
    state_path = data / "state.json"
    state = load_json(state_path, {})
    if not force and not due(state):
        print("Update skipped: successful run was less than 72 hours ago.")
        return False
    started = utc_now()
    try:
        with (root / "config/sources.yml").open(encoding="utf-8") as handle:
            sources = yaml.safe_load(handle)
        client = api or PublicAPI()
        candidates = discover(client, sources["github_search"])
        if not candidates:
            raise RuntimeError("Discovery returned no resources; scan is incomplete.")
        researched = [research(client, candidate) for candidate in candidates]
        for item in researched:
            item["security"] = assess(item)
            item["evaluation"] = score(item)
        old = load_json(data / "resources.json", [])
        resources, changes = merge_resources(old, researched)
        ranked: dict[str, list[dict[str, Any]]] = {}
        for item in resources:
            ranked.setdefault(item.get("category_id", "uncategorized"), []).append(item)
        save_json(data / "resources.json", resources)
        save_json(data / "rankings.json", {
            category: [{"name": item["name"], "url": item["url"], "score": item["evaluation"]["score"]}
                       for item in sorted(items, key=lambda r: r["evaluation"]["score"], reverse=True)]
            for category, items in ranked.items()
        })
        save_json(data / "discoveries.json", {"generated_at": utc_now(), "changes": changes})
        save_json(data / "security.json", {item["url"]: item["security"] for item in resources})
        scan_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        report = render(resources, changes, scan_date)
        (root / "reports/latest-report.md").write_text(report, encoding="utf-8")
        history = root / "reports/history"
        history.mkdir(parents=True, exist_ok=True)
        (history / f'{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}.md').write_text(report, encoding="utf-8")
        save_state(state_path, started=started, finished=utc_now(), status="success")
        return True
    except Exception as error:
        save_state(state_path, started=started, finished=utc_now(), status="failure", error=str(error))
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Research and curate Claude agent ecosystem resources.")
    parser.add_argument("--force", action="store_true", help="Run even if the last successful scan was less than 72 hours ago.")
    args = parser.parse_args()
    try:
        run(force=args.force)
    except Exception as error:
        print(f"Update failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


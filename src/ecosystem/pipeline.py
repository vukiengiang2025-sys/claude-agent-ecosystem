from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

from ecosystem.discovery.github import discover
from ecosystem.evaluation.scoring import score
from ecosystem.http import APIError, PublicAPI
from ecosystem.ranking.ranking import build_rankings
from ecosystem.research.registries import research as research_registry
from ecosystem.security.osv import query_osv
from ecosystem.discovery.registries import discover_huggingface, discover_npm, discover_pypi
from ecosystem.reporting.report import render
from ecosystem.research.github import research
from ecosystem.security.assess import assess
from ecosystem.storage.store import load_json, merge_resources, save_json, save_state, utc_now

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
MIN_UPDATE_INTERVAL_HOURS = 24
MAX_SKIPPED_RATIO = 0.5


def due(
    state: dict[str, Any],
    now: datetime | None = None,
    interval_hours: int = MIN_UPDATE_INTERVAL_HOURS,
) -> bool:
    last = state.get("last_successful_run_at")
    if not last:
        return True
    try:
        previous = datetime.fromisoformat(last.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return True
    current = now or datetime.now(timezone.utc)
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=timezone.utc)
    return current - previous >= timedelta(hours=interval_hours)


def _research_one(client: PublicAPI, candidate: dict[str, Any]) -> dict[str, Any]:
    return (
        research(client, candidate)
        if candidate.get("discovered_via") == "github-search"
        else (
            research_registry(candidate)
            if candidate.get("discovered_via") in {"pypi", "npm", "huggingface"}
            else {
                **candidate,
                "package_type": "documentation",
                "latest_version": None,
                "readme_excerpt": "",
                "readme_url": candidate["url"],
                "archived": False,
                "pushed_at": None,
                "open_issues": 0,
                "forks": 0,
                "stars": 0,
                "dependabot_alerts": [],
                "secret_scanning_alerts": [],
                "osv_vulnerabilities": [],
                "verified_at": utc_now(),
                "evidence": [{"kind": "official-documentation", "url": candidate["url"], "observed_at": utc_now()}],
            }
        )
    )


def run(force: bool = False, root: Path = ROOT, api: PublicAPI | None = None) -> bool:
    data = root / "data"
    state_path = data / "state.json"
    state = load_json(state_path, {})
    if not force and not due(state):
        print(f"Update skipped: successful run was less than {MIN_UPDATE_INTERVAL_HOURS} hours ago.")
        return False
    started = utc_now()
    try:
        with (root / "config/sources.yml").open(encoding="utf-8") as handle:
            sources = yaml.safe_load(handle)
        client = api or PublicAPI()
        candidates = discover(client, sources["github_search"])
        registry_sources = sources.get("registry_search", {})
        candidates.extend(discover_pypi(registry_sources.get("pypi", [])))
        candidates.extend(discover_npm(registry_sources.get("npm", [])))
        candidates.extend(discover_huggingface(registry_sources.get("huggingface", [])))
        for index, url in enumerate(sources.get("official_docs", [])):
            candidates.append({
                "name": url.split("//", 1)[-1].split("/", 1)[0],
                "url": url,
                "description": "Official documentation source",
                "category_id": "model-integration",
                "discovered_via": "official-documentation",
                "package_id": f"official-doc:{url.lower()}",
                "stars": 0,
                "topics": ["official", "documentation"],
            })
        if not candidates:
            raise RuntimeError("Discovery returned no resources; scan is incomplete.")
        researched = []
        skipped = []
        for candidate in candidates:
            try:
                researched.append(_research_one(client, candidate))
            except APIError as error:
                skipped.append(candidate.get("url", candidate.get("name")))
                print(f"Skipped {candidate.get('url', candidate.get('name'))}: {error}", file=sys.stderr)
        if not researched or len(skipped) > len(candidates) * MAX_SKIPPED_RATIO:
            raise RuntimeError(
                f"Research failed for {len(skipped)} of {len(candidates)} resources; scan is incomplete."
            )
        for item in researched:
            if item.get("package_type") == "pypi":
                item["osv_vulnerabilities"] = query_osv(
                    client, "PyPI", item["name"], item.get("latest_version")
                )
            elif item.get("package_type") == "npm":
                item["osv_vulnerabilities"] = query_osv(
                    client, "npm", item["name"], item.get("latest_version")
                )
            else:
                item["osv_vulnerabilities"] = []
            item["security"] = assess(item)
            item["evaluation"] = score(item)
        old = load_json(data / "resources.json", [])
        resources, changes = merge_resources(old, researched)
        ranked = build_rankings(resources)
        save_json(data / "resources.json", resources)
        save_json(data / "rankings.json", ranked)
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
    parser.add_argument(
        "--force",
        action="store_true",
        help=f"Run even if the last successful scan was less than {MIN_UPDATE_INTERVAL_HOURS} hours ago.",
    )
    args = parser.parse_args()
    try:
        run(force=args.force)
    except Exception as error:
        print(f"Update failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


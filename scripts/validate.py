#!/usr/bin/env python3
"""Validate configuration and persisted data before any update PR is opened."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        configs = {}
        for path in (ROOT / "config").glob("*.yml"):
            with path.open(encoding="utf-8") as handle:
                configs[path.stem] = yaml.safe_load(handle)
        if not configs["categories"].get("categories") or not configs["sources"].get("github_search"):
            raise ValueError("categories and GitHub discovery sources must not be empty")
        json_files = list((ROOT / "data").glob("*.json")) + list((ROOT / "schemas").glob("*.json"))
        parsed = {path: json.loads(path.read_text(encoding="utf-8")) for path in json_files}
        resources = parsed[ROOT / "data/resources.json"]
        if not isinstance(resources, list):
            raise ValueError("data/resources.json must be an array")
        schema = parsed[ROOT / "schemas/resource.schema.json"]
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for resource in resources:
            errors = list(validator.iter_errors(resource))
            if errors:
                raise ValueError(f"invalid resource {resource.get('name', '<unnamed>')}: {errors[0].message}")
            score = resource["evaluation"].get("score")
            if not isinstance(score, int) or not 0 <= score <= 100:
                raise ValueError(f"invalid score for {resource['name']}")
        urls = [resource["url"].rstrip("/").lower() for resource in resources]
        if len(urls) != len(set(urls)):
            raise ValueError("duplicate resource URLs detected")
        identities: dict[str, list[str]] = {}
        for resource in resources:
            identity = resource.get("package_id") or "url:" + resource["url"].rstrip("/").lower()
            identities.setdefault(identity, []).append(resource["url"])
        duplicates = [
            {"identity": identity, "resources": urls}
            for identity, urls in identities.items()
            if len(urls) > 1
        ]
        if duplicates:
            raise ValueError(f"duplicate package/resource identities detected: {duplicates}")
    except Exception as error:
        print(f"Validation failed: {error}", file=sys.stderr)
        return 1
    print("JSON, YAML, resource shape, scores, and duplicate checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


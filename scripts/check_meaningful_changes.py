#!/usr/bin/env python3
"""Exit 0 only when a scan changed curated resources or reports worth a review PR."""
from __future__ import annotations

import subprocess  # nosec B404
import sys
import os


MEANINGFUL_PATHS = (
    "data/resources.json",
    "data/rankings.json",
    "data/discoveries.json",
    "data/security.json",
    "reports/latest-report.md",
)


def changed_paths() -> set[str]:
    output = subprocess.run(  # nosec B603 B607
        ["git", "diff", "--name-only", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return {line.strip() for line in output.splitlines() if line.strip()}


def main() -> int:
    changed = changed_paths()
    meaningful = sorted(changed.intersection(MEANINGFUL_PATHS))
    output = os.getenv("GITHUB_OUTPUT")
    result = "true" if meaningful else "false"
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"meaningful={result}\n")
    if meaningful:
        print("Meaningful generated changes:")
        for path in meaningful:
            print(f"- {path}")
    else:
        print("No meaningful research changes; skipping review PR.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

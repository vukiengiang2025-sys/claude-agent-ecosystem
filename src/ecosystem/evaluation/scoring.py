from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

WEIGHTS = {
    "usefulness": 20, "technical_quality": 15, "maintenance": 15,
    "documentation": 10, "compatibility": 15, "security": 15, "adoption": 10,
}


def score(resource: dict[str, Any]) -> dict[str, Any]:
    topics = " ".join(resource.get("topics", [])).lower()
    readme = resource.get("readme_excerpt", "")
    description = resource.get("description", "")
    age_days = _days_since(resource.get("pushed_at"))
    evidence: dict[str, int] = {
        "usefulness": 55 + (20 if any(k in (topics + description.lower()) for k in ("agent", "mcp", "claude", "llm")) else 0),
        "technical_quality": 55 + (10 if resource.get("license") not in (None, "NOASSERTION") else 0),
        "maintenance": 85 if age_days is not None and age_days < 90 else (65 if age_days is not None and age_days < 365 else 30),
        "documentation": 75 if len(readme) > 500 else (50 if readme else 20),
        "compatibility": 75 if any(k in (topics + description.lower() + readme.lower()) for k in ("claude", "mcp", "model context protocol", "skill.md")) else 50,
        "security": resource.get("security", {}).get("score", 40),
        "adoption": min(90, 35 + min(55, int(resource.get("stars", 0) ** 0.5) * 2)),
    }
    weighted = round(sum(evidence[key] * WEIGHTS[key] for key in WEIGHTS) / 100)
    if resource.get("security", {}).get("status") == "critical":
        weighted = min(weighted, 0)
    elif resource.get("security", {}).get("status") == "insufficient_evidence":
        weighted = min(weighted, 69)
    if resource.get("archived"):
        weighted = min(weighted, 59)
    return {
        "score": weighted,
        "criteria": evidence,
        "weights": WEIGHTS,
        "criterion_evidence": {
            "usefulness": {
                "signals": ["agent/mcp/claude/llm keyword match" if any(k in (topics + description.lower()) for k in ("agent", "mcp", "claude", "llm")) else "limited ecosystem keyword match"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "maintenance": {
                "signals": [f"pushed_at={resource.get('pushed_at') or 'unknown'}", f"archived={resource.get('archived', False)}"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "documentation": {
                "signals": [f"readme_excerpt_chars={len(readme)}"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "compatibility": {
                "signals": ["claude/mcp/agent-skill keyword evidence" if any(k in (topics + description.lower() + readme.lower()) for k in ("claude", "mcp", "model context protocol", "skill.md")) else "no explicit compatibility evidence"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "security": {
                "signals": [resource.get("security", {}).get("status", "unknown")],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "adoption": {
                "signals": [f"stars={resource.get('stars', 0)}", f"forks={resource.get('forks', 0)}"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            "technical_quality": {
                "signals": [f"license={resource.get('license') or 'unknown'}"],
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
        },
        "tier": tier(weighted),
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "method": "heuristic-v1; scores are evidence-based triage, not a substitute for expert review",
    }


def tier(value: int) -> str:
    if value >= 90:
        return "Exceptional"
    if value >= 80:
        return "Highly Recommended"
    if value >= 70:
        return "Recommended"
    if value >= 60:
        return "Experimental"
    return "Not Recommended"


def _days_since(value: str | None) -> int | None:
    if not value:
        return None
    try:
        then = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return max(0, (datetime.now(timezone.utc) - then).days)
    except ValueError:
        return None


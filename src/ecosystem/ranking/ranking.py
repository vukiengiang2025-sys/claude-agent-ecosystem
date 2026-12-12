from __future__ import annotations

from typing import Any


CATEGORY_ALIASES = {
    "best_claude_code_skills": ("claude-code-skills", "agent-skills"),
    "best_mcp_servers": ("mcp-servers-clients",),
    "best_claude_code_plugins": ("claude-code-plugins",),
    "best_agent_frameworks": ("agent-frameworks",),
    "best_coding_tools": ("coding-agents", "cli-tools"),
    "best_automation_tools": ("browser-automation", "workflow-automation", "computer-use"),
    "best_memory_systems": ("memory-systems", "rag-knowledge"),
    "best_local_ai_tools": ("local-ai",),
    "best_developer_productivity_tools": ("developer-productivity",),
    "best_security_tools": ("security-sandboxing",),
}


def build_rankings(resources: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    rankings: dict[str, list[dict[str, Any]]] = {}
    for category, category_ids in CATEGORY_ALIASES.items():
        matched = [
            item for item in resources
            if item.get("category_id") in category_ids
        ]
        rankings[category] = _top(matched)
    rankings["best_new_discoveries"] = _top([
        item for item in resources
        if item.get("first_discovered_at") == item.get("verified_at")
    ])
    rankings["all_categories"] = {
        category: _top([
            item for item in resources
            if item.get("category_id") == category
        ])
        for category in sorted({item.get("category_id", "") for item in resources})
    }
    return rankings


def _top(resources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_score = sorted(resources, key=lambda item: item["evaluation"]["score"], reverse=True)
    return [
        {
            "name": item["name"],
            "url": item["url"],
            "category_id": item.get("category_id"),
            "score": item["evaluation"]["score"],
            "tier": item["evaluation"]["tier"],
        }
        for item in by_score[:10]
    ]

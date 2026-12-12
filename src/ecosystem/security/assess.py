"""Heuristic triage only; this module never runs or installs discovered code."""
from __future__ import annotations

from typing import Any


CRITICAL_PATTERNS = ("steal credentials", "exfiltrate secrets", "disable antivirus")
RISK_PATTERNS = (
    "curl | sh", "curl|bash", "wget | sh", "chmod 777", "sudo ",
    "eval(", "base64 -d", "powershell -enc", "rm -rf /",
)


def assess(resource: dict[str, Any]) -> dict[str, Any]:
    text = " ".join([
        resource.get("readme_excerpt", ""),
        resource.get("description", ""),
        " ".join(resource.get("topics", [])),
    ]).lower()
    critical = [pattern for pattern in CRITICAL_PATTERNS if pattern in text]
    risks = [pattern for pattern in RISK_PATTERNS if pattern in text]
    alerts = resource.get("dependabot_alerts", [])
    findings: list[str] = []
    if critical:
        findings.append("Potential critical behavior phrase in public metadata; manual review required.")
    if risks:
        findings.append("Risky command indicators found in documentation; never execute install steps automatically.")
    if alerts:
        findings.append(f"{len(alerts)} Dependabot alert(s) are visible to the API token.")
    if resource.get("archived"):
        findings.append("Repository is archived.")
    return {
        "status": "critical" if critical else ("review_required" if risks or alerts else "insufficient_evidence"),
        "score": 0 if critical else (45 if risks or alerts else 40),
        "confidence": "low",
        "findings": findings or ["Static metadata review only; source code and dependency tree were not audited."],
        "checks": ["readme-command-patterns", "repository-archival", "visible-dependabot-alerts"],
        "limitations": [
            "No clone, install, or execution was performed.",
            "Public API visibility does not guarantee complete security-advisory coverage.",
            "Prompt injection and malicious behavior require human review of source and tool outputs.",
        ],
    }


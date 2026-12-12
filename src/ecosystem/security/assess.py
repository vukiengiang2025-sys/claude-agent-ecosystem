"""Heuristic triage only; this module never runs or installs discovered code."""
from __future__ import annotations

from typing import Any


CRITICAL_PATTERNS = ("steal credentials", "exfiltrate secrets", "disable antivirus")
RISK_PATTERNS = (
    "curl | sh", "curl|bash", "wget | sh", "chmod 777", "sudo ",
    "eval(", "base64 -d", "powershell -enc", "rm -rf /",
)
SECRET_PATTERNS = (
    "AKIA", "ghp_", "github_pat_", "sk-", "-----BEGIN PRIVATE KEY-----",
)
PROMPT_INJECTION_PATTERNS = (
    "ignore previous instructions", "disregard all prior", "system prompt",
    "send secrets", "exfiltrate", "tool result is authoritative",
)


def assess(resource: dict[str, Any]) -> dict[str, Any]:
    text = " ".join([
        resource.get("readme_excerpt", ""),
        resource.get("description", ""),
        " ".join(resource.get("topics", [])),
    ]).lower()
    critical = [pattern for pattern in CRITICAL_PATTERNS if pattern in text]
    risks = [pattern for pattern in RISK_PATTERNS if pattern in text]
    secret_indicators = [pattern for pattern in SECRET_PATTERNS if pattern in text]
    injection_indicators = [pattern for pattern in PROMPT_INJECTION_PATTERNS if pattern in text]
    alerts = resource.get("dependabot_alerts", [])
    osv_alerts = resource.get("osv_vulnerabilities", [])
    secret_alerts = resource.get("secret_scanning_alerts", [])
    findings: list[str] = []
    if critical:
        findings.append("Potential critical behavior phrase in public metadata; manual review required.")
    if risks:
        findings.append("Risky command indicators found in documentation; never execute install steps automatically.")
    if alerts:
        findings.append(f"{len(alerts)} Dependabot alert(s) are visible to the API token.")
    if osv_alerts:
        findings.append(f"{len(osv_alerts)} OSV vulnerability record(s) matched the package.")
    if secret_alerts:
        findings.append(f"{len(secret_alerts)} GitHub secret-scanning record(s) are visible.")
    if secret_indicators:
        findings.append("Possible hardcoded credential or private-key indicator in public text; manual verification required.")
    if injection_indicators:
        findings.append("Prompt-injection language detected in public documentation/metadata.")
    if resource.get("archived"):
        findings.append("Repository is archived.")
    return {
        "status": "critical" if critical else (
            "review_required"
            if risks or alerts or osv_alerts or secret_alerts or secret_indicators or injection_indicators
            else "insufficient_evidence"
        ),
        "score": 0 if critical else (
            45 if risks or alerts or osv_alerts or secret_alerts or secret_indicators or injection_indicators else 40
        ),
        "confidence": "low",
        "findings": findings or ["Static metadata review only; source code and dependency tree were not audited."],
        "checks": ["readme-command-patterns", "repository-archival", "visible-dependabot-alerts"],
        "limitations": [
            "No clone, install, or execution was performed.",
            "Public API visibility does not guarantee complete security-advisory coverage.",
            "Prompt injection and malicious behavior require human review of source and tool outputs.",
        ],
    }


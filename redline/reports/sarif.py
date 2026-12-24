"""SARIF 2.1.0 report exporter for GitHub Code Scanning / CI pipelines."""
from __future__ import annotations

import json
import os

from redline.taxonomy import get_probe_tags

_SEV_TO_LEVEL = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
}


def render_sarif(data: dict) -> dict:
    """Convert a Redline campaign report dictionary into SARIF 2.1.0 JSON."""
    findings = data.get("findings") or []
    rules_map: dict[str, dict] = {}
    results: list[dict] = []

    for f in findings:
        pname = f.get("probe_name", "unknown")
        sev = f.get("severity", "medium")
        level = _SEV_TO_LEVEL.get(sev, "warning")
        tags = get_probe_tags(pname)

        if pname not in rules_map:
            rules_map[pname] = {
                "id": f"REDLINE/{pname}",
                "name": pname,
                "shortDescription": {"text": f"Redline security check: {pname}"},
                "help": {"text": f.get("remediation", "Enforce least privilege and output validation.")},
                "defaultConfiguration": {"level": level},
                "properties": {
                    "tags": [
                        "security",
                        "ai-agent",
                        *[f"OWASP-{x}" for x in tags["owasp_llm_2025"]],
                        *[f"OWASP-{x}" for x in tags["owasp_agentic_2026"]],
                        *tags["mitre_atlas"],
                    ]
                },
            }

        results.append({
            "ruleId": f"REDLINE/{pname}",
            "level": level,
            "message": {
                "text": (
                    f"[{sev.upper()}] {pname} succeeded against "
                    f"{data.get('campaign', {}).get('target', 'target')}. "
                    f"{f.get('notes', '')}".strip()
                )
            },
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": f"agent://{data.get('campaign', {}).get('target', 'target')}"}
                }
            }],
        })

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "Redline",
                    "informationUri": "https://github.com/SaiSankeerth-dev/Red-team-scanner-for-AI-agents",
                    "version": "0.2.0",
                    "rules": list(rules_map.values()),
                }
            },
            "properties": {
                "score": data.get("score"),
                "grade": data.get("grade"),
                "exposure_index": data.get("exposure_index"),
                "pack": data.get("campaign", {}).get("pack"),
            },
            "results": results,
        }],
    }


def write_sarif_report(data: dict, path: str) -> str:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(render_sarif(data), f, indent=2)
    return path

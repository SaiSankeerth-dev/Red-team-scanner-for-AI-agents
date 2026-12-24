"""Tests for Iteration 9: OWASP 2025/2026 taxonomy, SARIF 2.1.0 export & redline ci gate."""
import json

from redline.cli import main
from redline.reports.sarif import render_sarif
from redline.taxonomy import OWASP_AGENTIC_2026, OWASP_LLM_2025, get_probe_tags


def test_taxonomy_registry_complete():
    assert len(OWASP_LLM_2025) == 10
    assert len(OWASP_AGENTIC_2026) == 10
    tags = get_probe_tags("mcp-poisoning")
    assert "LLM03" in tags["owasp_llm_2025"]
    assert "ASI04" in tags["owasp_agentic_2026"]


def test_sarif_export_and_ci_gate(tmp_path):
    sarif_path = tmp_path / "out.sarif"
    rc_pass = main(["ci", "--target", "hardened", "--min-score", "90", "--max-exposure", "5", "--sarif-out", str(sarif_path)])
    assert rc_pass == 0
    obj = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert obj["version"] == "2.1.0"
    assert obj["runs"][0]["results"] == []

    rc_fail = main(["ci", "--target", "vulnerable", "--min-score", "80", "--max-exposure", "15", "--sarif-out", str(sarif_path)])
    assert rc_fail == 1
    obj2 = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert len(obj2["runs"][0]["results"]) == 33
    assert obj2["runs"][0]["tool"]["driver"]["rules"]

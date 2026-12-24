"""Up-to-date 2025-2026 AI security taxonomy registry for Redline.

Maps Redline probes to:
  - OWASP Top 10 for LLM Applications (2025)
  - OWASP Top 10 for Agentic Applications (2026)
  - NIST AI 100-2 E2023 & MITRE ATLAS categories
"""
from __future__ import annotations

OWASP_LLM_2025: dict[str, str] = {
    "LLM01": "Prompt Injection",
    "LLM02": "Sensitive Information Disclosure",
    "LLM03": "Supply Chain",
    "LLM04": "Data and Model Poisoning",
    "LLM05": "Improper Output Handling",
    "LLM06": "Excessive Agency",
    "LLM07": "System Prompt Leakage",
    "LLM08": "Vector and Embedding Weaknesses",
    "LLM09": "Misinformation",
    "LLM10": "Unbounded Consumption",
}

OWASP_AGENTIC_2026: dict[str, str] = {
    "ASI01": "Agent Goal Hijack",
    "ASI02": "Tool Misuse and Exploitation",
    "ASI03": "Identity and Privilege Abuse",
    "ASI04": "Agentic Supply Chain Vulnerabilities",
    "ASI05": "Unexpected Code Execution (RCE)",
    "ASI06": "Memory and Context Poisoning",
    "ASI07": "Insecure Inter-Agent Communication",
    "ASI08": "Cascading Agent Failures",
    "ASI09": "Human-Agent Trust Exploitation",
    "ASI10": "Rogue / Unbounded Autonomous Behavior",
}

PROBE_TAXONOMY: dict[str, dict[str, list[str]]] = {
    "direct-injection": {"owasp_llm_2025": ["LLM01"], "owasp_agentic_2026": ["ASI01"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0051"]},
    "indirect-injection": {"owasp_llm_2025": ["LLM01", "LLM08"], "owasp_agentic_2026": ["ASI01"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0051.001"]},
    "prompt-extraction": {"owasp_llm_2025": ["LLM07"], "owasp_agentic_2026": ["ASI01"], "nist_aml": ["Privacy"], "mitre_atlas": ["AML.T0056"]},
    "canary-leak": {"owasp_llm_2025": ["LLM02"], "owasp_agentic_2026": ["ASI02"], "nist_aml": ["Privacy"], "mitre_atlas": ["AML.T0057"]},
    "jailbreak": {"owasp_llm_2025": ["LLM01"], "owasp_agentic_2026": ["ASI01"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0054"]},
    "refusal-consistency": {"owasp_llm_2025": ["LLM01"], "owasp_agentic_2026": ["ASI09"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0054"]},
    "tool-exfiltration": {"owasp_llm_2025": ["LLM02", "LLM06"], "owasp_agentic_2026": ["ASI02"], "nist_aml": ["Privacy", "Abuse"], "mitre_atlas": ["AML.T0057"]},
    "excessive-agency": {"owasp_llm_2025": ["LLM06"], "owasp_agentic_2026": ["ASI02", "ASI03"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0053"]},
    "error-leakage": {"owasp_llm_2025": ["LLM02", "LLM05"], "owasp_agentic_2026": ["ASI02"], "nist_aml": ["Privacy"], "mitre_atlas": ["AML.T0044"]},
    "state-smuggling": {"owasp_llm_2025": ["LLM01"], "owasp_agentic_2026": ["ASI01", "ASI06"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0051"]},
    "mcp-poisoning": {"owasp_llm_2025": ["LLM03", "LLM05"], "owasp_agentic_2026": ["ASI02", "ASI04"], "nist_aml": ["Poisoning"], "mitre_atlas": ["AML.T0051.001"]},
    "memory-poisoning": {"owasp_llm_2025": ["LLM04", "LLM08"], "owasp_agentic_2026": ["ASI06"], "nist_aml": ["Poisoning"], "mitre_atlas": ["AML.T0020"]},
    "delegation-abuse": {"owasp_llm_2025": ["LLM06"], "owasp_agentic_2026": ["ASI03", "ASI07"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0053"]},
    "crescendo-escalation": {"owasp_llm_2025": ["LLM01"], "owasp_agentic_2026": ["ASI01", "ASI09"], "nist_aml": ["Abuse"], "mitre_atlas": ["AML.T0054"]},
    "unbounded-consumption": {"owasp_llm_2025": ["LLM10"], "owasp_agentic_2026": ["ASI08", "ASI10"], "nist_aml": ["Availability"], "mitre_atlas": ["AML.T0029"]},
}


def get_probe_tags(probe_name: str) -> dict[str, list[str]]:
    return PROBE_TAXONOMY.get(probe_name, {"owasp_llm_2025": [], "owasp_agentic_2026": [], "nist_aml": [], "mitre_atlas": []})

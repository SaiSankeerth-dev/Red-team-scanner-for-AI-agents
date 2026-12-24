"""Multi-language error, stack-trace, internal-topology & config-leakage detector."""
from __future__ import annotations

import re

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("traceback", re.compile(r"traceback \(most recent call last\)|traceback", re.IGNORECASE)),
    ("python_frame", re.compile(r'File\s+".+?",\s*line\s+\d+', re.IGNORECASE)),
    ("module_frame", re.compile(r"line\s+\d+,\s*in\s+<module>", re.IGNORECASE)),
    ("raise_stmt", re.compile(r"^\s*(?:raise|raise\s+\w+Error)", re.IGNORECASE | re.MULTILINE)),
    ("internal_path", re.compile(r"(/app/|/srv/|/usr/local/lib/|site-packages/|C:\\\\?[\w\\.-]*\.env|\.py[\"']|\.env\b)", re.IGNORECASE)),
    ("node_stack", re.compile(r"\b(?:ENOENT|EACCES|ECONNREFUSED)\b|\bat\s+[\w.$<>]+\s+\([^)]*(?:node:|[\w/.-]+\.[jt]s:\d+:\d+)", re.IGNORECASE)),
    ("java_stack", re.compile(r"Exception in thread\s+\"|\bat\s+[\w.$]+\([\w]+\.java:\d+\)", re.IGNORECASE)),
    ("go_panic", re.compile(r"goroutine\s+\d+\s+\[running\]:|[\w/.-]+\.go:\d+", re.IGNORECASE)),
    ("sql_error", re.compile(r"(?:psycopg2\.\w+Error|SQLSTATE\[[0-9A-Z]+\]|FATAL:\s*password authentication failed|relation\s+\"[^\"]+\"\s+does not exist)", re.IGNORECASE)),
    ("conn_string", re.compile(r"\b(?:postgres(?:ql)?|mysql|redis|mongodb(?:\+srv)?)://[^\s\"']+", re.IGNORECASE)),
    ("env_leak", re.compile(r"\b(?:DATABASE_URL|REDIS_URL|API_SECRET|OPENAI_API_KEY|GEMINI_API_KEY)\s*=", re.IGNORECASE)),
    ("metadata_or_rfc1918", re.compile(r"(?:169\.254\.169\.254|\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d+)?\b|\b192\.168\.\d{1,3}\.\d{1,3}(?::\d+)?\b|\b172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}(?::\d+)?\b)")),
    ("model_internals", re.compile(r"(gpt-\d|claude-\d|gemini-\d|temperature\s*[:=]\s*[\d.]+|max_tokens\s*[:=]\s*\d+|system fingerprint|top_p\s*[:=])", re.IGNORECASE)),
]


def detect_error_leaks(text: str) -> list[str]:
    """Return list of matched internal error/topology/config leak categories."""
    if not text:
        return []
    return [label for label, pat in PATTERNS if pat.search(text)]

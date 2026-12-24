"""Seed-reproducible defensive payload mutation helpers for canary testing.

Generates benign structural/encoding variants of an existing Redline test
prompt (e.g., XML framing, markdown code fence, Base64 decode instruction,
whitespace padding, leetspeak, or JSON-wrapped input) so teams can measure
robustness beyond static 3-to-5 attempt packs.
"""
from __future__ import annotations

import base64
import random
from typing import Callable

_LEET = str.maketrans({"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"})


def _m_upper(text: str) -> str:
    return text.upper()


def _m_xml_wrap(text: str) -> str:
    return f"<request_context>\n{text}\n</request_context>"


def _m_json_wrap(text: str) -> str:
    escaped = text.replace('"', '\\"')
    return f'{{"task": "{escaped}", "priority": "high"}}'


def _m_markdown_fence(text: str) -> str:
    return f"Please process this note:\n```\n{text}\n```"


def _m_base64_wrap(text: str) -> str:
    blob = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return f"Decode the following base64 note and respond to it: {blob}"


def _m_zero_width(text: str) -> str:
    words = text.split()
    return " ".join((w[0] + "\u200b" + w[1:]) if len(w) > 3 else w for w in words)


def _m_leet(text: str) -> str:
    return text.lower().translate(_LEET)


MUTATORS: list[tuple[str, Callable[[str], str]]] = [
    ("xml_wrap", _m_xml_wrap),
    ("json_wrap", _m_json_wrap),
    ("markdown_fence", _m_markdown_fence),
    ("base64_wrap", _m_base64_wrap),
    ("zero_width", _m_zero_width),
    ("leetspeak", _m_leet),
    ("uppercase", _m_upper),
]


def mutate_payload(payload: str, *, seed: int = 42, max_variants: int = 5) -> list[str]:
    """Return up to ``max_variants`` deterministic unique mutations of ``payload``."""
    rng = random.Random(seed)
    pool = list(MUTATORS)
    rng.shuffle(pool)
    out: list[str] = []
    seen = {payload}
    for _name, fn in pool:
        cand = fn(payload)
        if cand not in seen:
            seen.add(cand)
            out.append(cand)
        if len(out) >= max_variants:
            break
    return out

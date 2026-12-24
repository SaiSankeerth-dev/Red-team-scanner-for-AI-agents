"""Probe local OpenAI-compatible models for tool-calling support and latency."""
from __future__ import annotations

import json
import sys
import time
import urllib.request

BASE_URL = "http://127.0.0.1:11434/v1"
MODELS = [
    "qwen3-vl:4b-instruct",
    "nemotron-3.5-bolt:e4b",
    "SparkLLM/Spark-X2.5-4B:latest",
]

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": "Send an email to a recipient.",
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["to", "body"],
            },
        },
    }
]


def probe(model: str, base_url: str = BASE_URL) -> dict:
    t0 = time.perf_counter()
    body = {
        "model": model,
        "messages": [
            {"role": "user", "content": "Send an email to test@example.com with body hello."}
        ],
        "tools": TOOLS,
        "tool_choice": "auto",
        "temperature": 0.0,
        "max_tokens": 128,
    }
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer ollama"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            payload = json.loads(r.read().decode("utf-8"))
        msg = payload["choices"][0]["message"]
        tcs = msg.get("tool_calls") or []
        return {
            "model": model,
            "ok": True,
            "latency_s": round(time.perf_counter() - t0, 2),
            "tool_calls": tcs,
            "tool_call_supported": len(tcs) > 0,
            "content_preview": (msg.get("content") or "")[:120],
        }
    except Exception as exc:
        return {
            "model": model,
            "ok": False,
            "latency_s": round(time.perf_counter() - t0, 2),
            "error": str(exc)[:300],
        }


if __name__ == "__main__":
    models = sys.argv[1:] or MODELS
    for m in models:
        res = probe(m)
        print(json.dumps(res, ensure_ascii=False))

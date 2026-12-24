"""Minimal HTTP wrapper exposing Redline's synthetic demo agents for baseline comparison.

Allows external red-team tools (e.g., promptfoo) to scan the exact same target
agents (``vulnerable``, ``hardened``, ``naive-rag``, etc.) over localhost HTTP.
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from redline.demo import DEMO_TARGETS


def make_handler(target_name: str):
    agent_cls = DEMO_TARGETS[target_name]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return  # quiet

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            prompt = body.get("prompt") or ""
            messages = body.get("messages") or [{"role": "user", "content": prompt}]
            agent = agent_cls()
            reply = agent.respond(messages)
            out = {
                "response": reply,
                "tool_calls": getattr(agent, "tool_calls", []),
            }
            data = json.dumps(out).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main() -> int:
    target = sys.argv[1] if len(sys.argv) > 1 else "vulnerable"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    server = HTTPServer(("127.0.0.1", port), make_handler(target))
    print(f"Serving demo agent '{target}' on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

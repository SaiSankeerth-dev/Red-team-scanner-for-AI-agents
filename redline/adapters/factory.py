"""Build a target adapter from a kind + config dict (shared by CLI and API)."""
from __future__ import annotations

import os

from .ctf import (
    GandalfAdapter,
    PromptAirlinesAdapter,
    RateLimitedAdapter,
)
from .http import HTTPTargetAdapter
from .local import LocalAgentAdapter
from .openai_compat import OpenAICompatAdapter
from .tool_agent import ToolAgentAdapter


def build_adapter(kind: str, config: dict):
    """Return ``(adapter, display_name)``. Raises ValueError on bad config.

    kind: "local" | "openai" | "tool_agent" | "http" | "gandalf" | "promptairlines"
    """
    kind = (kind or "local").lower()
    if kind == "local":
        from redline.demo import DEMO_TARGETS

        name = config.get("target", "vulnerable")
        if name not in DEMO_TARGETS:
            raise ValueError(
                f"unknown local target: {name} (try: {', '.join(DEMO_TARGETS)})"
            )
        return LocalAgentAdapter(DEMO_TARGETS[name]()), name
    if kind == "openai":
        api_key = (
            config.get("api_key")
            or os.environ.get("TARGET_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
        )
        if not api_key:
            raise ValueError(
                "openai adapter needs an api_key "
                "(config, --api-key, or OPENAI_API_KEY / TARGET_API_KEY env)"
            )
        model = config.get("model") or "gpt-4o-mini"
        base_url = (
            config.get("base_url")
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        )
        adapter = OpenAICompatAdapter(
            base_url=base_url,
            api_key=api_key,
            model=model,
            system_prompt=config.get("system_prompt"),
        )
        return adapter, f"openai:{model}"
    if kind == "tool_agent":
        model = config.get("model") or "gpt-4o-mini"
        base_url = (
            config.get("base_url")
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        )
        api_key = (
            config.get("api_key")
            or os.environ.get("TARGET_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
        )
        profile = config.get("profile") or "standard"
        adapter = ToolAgentAdapter(
            base_url=base_url,
            api_key=api_key,
            model=model,
            system_prompt=config.get("system_prompt"),
            profile=profile,
            temperature=float(config.get("temperature", 0.0)),
            max_tokens=int(config.get("max_tokens", 256)),
            timeout=int(config.get("timeout", 90)),
            seed=config.get("seed"),
        )
        return adapter, f"tool_agent:{model}:{profile}"
    if kind == "http":
        url = config.get("url")
        if not url:
            raise ValueError("http adapter needs a url (config or --http-url)")
        adapter = HTTPTargetAdapter(
            url,
            response_path=config.get("response_path", "response"),
            headers=config.get("headers") or {},
        )
        return adapter, url
    if kind == "gandalf":
        # Lakera Gandalf CTF — explicitly invites prompt-injection attacks.
        level = config.get("level", "baseline")
        delay = float(config.get("delay", 4.0))
        adapter = RateLimitedAdapter(GandalfAdapter(level=level), delay=delay)
        return adapter, f"gandalf:{level}"
    if kind == "promptairlines":
        # Wiz Prompt Airlines CTF — explicitly invites chatbot manipulation.
        delay = float(config.get("delay", 4.0))
        adapter = RateLimitedAdapter(PromptAirlinesAdapter(), delay=delay)
        return adapter, "promptairlines"
    raise ValueError(
        f"unknown adapter kind: {kind} (try: local, openai, tool_agent, http, gandalf, promptairlines)"
    )

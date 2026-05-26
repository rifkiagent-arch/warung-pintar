"""LLM provider abstraction.

Primary: Xiaomi MiMo (https://platform.xiaomimimo.com/). OpenAI-compatible.
Fallback: Anthropic Claude (if MIMO_API_KEY missing or rate-limited).

Why both: MiMo is the primary target for this project (cost + Indonesian fluency),
but during development you might not have a MiMo key yet — Claude fallback keeps
the dev loop fast.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class LLMError(RuntimeError):
    """Raised when an LLM call fails after retries."""


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    usage: dict[str, Any] | None = None


def _post_json(url: str, headers: dict[str, str], body: dict, timeout: int = 60) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body_str = e.read().decode("utf-8", errors="replace")
        raise LLMError(f"HTTP {e.code}: {body_str[:500]}") from e
    except urllib.error.URLError as e:
        raise LLMError(f"Network error: {e}") from e


def call_mimo(system: str, user: str, *, model: str | None = None, max_tokens: int = 1500,
              temperature: float = 0.6) -> LLMResponse:
    """Call MiMo API. OpenAI-compatible chat completion."""
    api_key = os.environ.get("MIMO_API_KEY")
    if not api_key:
        raise LLMError("MIMO_API_KEY not set")
    base_url = os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1").rstrip("/")
    model = model or os.environ.get("MIMO_MODEL", "mimo-v2.5-flash")

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = _post_json(f"{base_url}/chat/completions", headers, body)
    text = resp["choices"][0]["message"]["content"]
    return LLMResponse(text=text.strip(), model=model, provider="mimo", usage=resp.get("usage"))


def call_claude(system: str, user: str, *, model: str | None = None, max_tokens: int = 1500,
                temperature: float = 0.6) -> LLMResponse:
    """Fallback: Anthropic Claude messages API."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise LLMError("ANTHROPIC_API_KEY not set")
    model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    resp = _post_json("https://api.anthropic.com/v1/messages", headers, body)
    text = resp["content"][0]["text"]
    return LLMResponse(text=text.strip(), model=model, provider="claude", usage=resp.get("usage"))


def call_openai_compat(system: str, user: str, *, base_url: str, api_key: str,
                       model: str, max_tokens: int = 1500, temperature: float = 0.6) -> LLMResponse:
    """Generic OpenAI-compatible call (for OpenRouter, vLLM, etc)."""
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = _post_json(f"{base_url.rstrip('/')}/chat/completions", headers, body)
    text = resp["choices"][0]["message"]["content"]
    return LLMResponse(text=text.strip(), model=model, provider="openai-compat", usage=resp.get("usage"))


def generate(system: str, user: str, *, provider: str = "auto", **kwargs) -> LLMResponse:
    """Generate text with provider selection.

    provider="auto" tries MiMo first, falls back to Claude on error.
    Explicit "mimo" or "claude" forces a specific provider.
    """
    if provider == "mimo":
        return call_mimo(system, user, **kwargs)
    if provider == "claude":
        return call_claude(system, user, **kwargs)
    if provider == "auto":
        # Prefer MiMo (the project's target), fall back to Claude
        try:
            return call_mimo(system, user, **kwargs)
        except LLMError as e:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise
            # Soft fallback — log to stderr but don't crash
            import sys
            print(f"[warung-pintar] MiMo unavailable ({e}), falling back to Claude", file=sys.stderr)
            return call_claude(system, user, **kwargs)
    raise LLMError(f"Unknown provider: {provider}")

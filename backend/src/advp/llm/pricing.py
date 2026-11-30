"""Editable model price presets used by the provider UI and cost panel.

Prices are per million tokens and are estimates for convenience only. Users can
override every value in the provider form; the cost panel never treats a preset
as a provider invoice.
"""

from __future__ import annotations

from typing import Any

PRICE_PRESETS: list[dict[str, Any]] = [
    {
        "id": "gpt-4o-mini",
        "provider": "OpenAI",
        "model": "gpt-4o-mini",
        "match": ["gpt-4o-mini"],
        "input": 0.15,
        "output": 0.60,
        "currency": "USD",
    },
    {
        "id": "gpt-4o",
        "provider": "OpenAI",
        "model": "gpt-4o",
        "match": ["gpt-4o"],
        "input": 2.5,
        "output": 10.0,
        "currency": "USD",
    },
    {
        "id": "gpt-4.1-mini",
        "provider": "OpenAI",
        "model": "gpt-4.1-mini",
        "match": ["gpt-4.1-mini"],
        "input": 0.40,
        "output": 1.60,
        "currency": "USD",
    },
    {
        "id": "gpt-4.1",
        "provider": "OpenAI",
        "model": "gpt-4.1",
        "match": ["gpt-4.1"],
        "input": 2.0,
        "output": 8.0,
        "currency": "USD",
    },
    {
        "id": "deepseek-chat",
        "provider": "DeepSeek",
        "model": "deepseek-chat",
        "match": ["deepseek-chat", "deepseek-v3"],
        "input": 0.27,
        "output": 1.10,
        "currency": "USD",
    },
    {
        "id": "deepseek-reasoner",
        "provider": "DeepSeek",
        "model": "deepseek-reasoner",
        "match": ["deepseek-reasoner", "deepseek-r1"],
        "input": 0.55,
        "output": 2.19,
        "currency": "USD",
    },
    {
        "id": "claude-3-5-haiku",
        "provider": "Anthropic",
        "model": "claude-3-5-haiku",
        "match": ["claude-3-5-haiku", "claude-3.5-haiku"],
        "input": 0.80,
        "output": 4.0,
        "currency": "USD",
    },
    {
        "id": "claude-sonnet-4",
        "provider": "Anthropic",
        "model": "claude-sonnet-4",
        "match": ["claude-sonnet-4", "claude-4-sonnet"],
        "input": 3.0,
        "output": 15.0,
        "currency": "USD",
    },
    {
        "id": "claude-3-5-sonnet",
        "provider": "Anthropic",
        "model": "claude-3-5-sonnet",
        "match": ["claude-3-5-sonnet", "claude-3.5-sonnet"],
        "input": 3.0,
        "output": 15.0,
        "currency": "USD",
    },
    {
        "id": "claude-opus-4",
        "provider": "Anthropic",
        "model": "claude-opus-4",
        "match": ["claude-opus-4", "claude-4-opus"],
        "input": 15.0,
        "output": 75.0,
        "currency": "USD",
    },
    {
        "id": "gemini-1.5-flash",
        "provider": "Google",
        "model": "gemini-1.5-flash",
        "match": ["gemini-1.5-flash"],
        "input": 0.075,
        "output": 0.30,
        "currency": "USD",
    },
    {
        "id": "gemini-1.5-pro",
        "provider": "Google",
        "model": "gemini-1.5-pro",
        "match": ["gemini-1.5-pro"],
        "input": 1.25,
        "output": 5.0,
        "currency": "USD",
    },
    {
        "id": "gemini-2.0-flash",
        "provider": "Google",
        "model": "gemini-2.0-flash",
        "match": ["gemini-2.0-flash"],
        "input": 0.10,
        "output": 0.40,
        "currency": "USD",
    },
]


def find_preset(model: str | None) -> dict[str, Any] | None:
    """Return the most specific preset matching a model name."""
    if not model:
        return None
    normalized = model.strip().lower()
    best: dict[str, Any] | None = None
    best_length = 0
    for preset in PRICE_PRESETS:
        for pattern in preset["match"]:
            if pattern and pattern in normalized and len(pattern) > best_length:
                best = preset
                best_length = len(pattern)
    return best

"""Shared task protocol: kinds, resource limits, and JSON line events."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

TASK_KINDS: tuple[str, ...] = ("import", "pipeline", "export", "render", "live", "selftest")


@dataclass(frozen=True, slots=True)
class ResourceLimits:
    """Memory and wall-clock limits for one isolated task."""

    memory_mb: int
    timeout_seconds: int

    def as_dict(self) -> dict[str, int]:
        return {"memory_mb": self.memory_mb, "timeout_seconds": self.timeout_seconds}


DEFAULT_LIMITS = {
    "import": ResourceLimits(memory_mb=2048, timeout_seconds=30 * 60),
    "pipeline": ResourceLimits(memory_mb=4096, timeout_seconds=30 * 60),
    "export": ResourceLimits(memory_mb=2048, timeout_seconds=15 * 60),
    "render": ResourceLimits(memory_mb=8192, timeout_seconds=60 * 60),
    "sandbox": ResourceLimits(memory_mb=8192, timeout_seconds=300),
    "live": ResourceLimits(memory_mb=1024, timeout_seconds=5 * 60),
    "selftest": ResourceLimits(memory_mb=1024, timeout_seconds=60),
}


def _env_int(name: str) -> int | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return None
    try:
        value = int(float(raw.strip()))
    except ValueError:
        return None
    return value if value > 0 else None


def limits_for(kind: str) -> ResourceLimits:
    """Resolve limits for a task kind with optional environment overrides."""
    try:
        base = DEFAULT_LIMITS[kind]
    except KeyError as exc:
        raise ValueError(f"unsupported task kind: {kind}") from exc
    prefix = f"ADVP_TASK_{kind.upper()}"
    memory = _env_int(f"{prefix}_MEMORY_MB") or _env_int("ADVP_TASK_MEMORY_MB") or base.memory_mb
    timeout = (
        _env_int(f"{prefix}_TIMEOUT_SECONDS")
        or _env_int("ADVP_TASK_TIMEOUT_SECONDS")
        or base.timeout_seconds
    )
    return ResourceLimits(memory_mb=memory, timeout_seconds=timeout)


EVENT_STARTED = "started"
EVENT_PROGRESS = "progress"
EVENT_RESULT = "result"
EVENT_FINISHED = "finished"
EVENT_FAILED = "failed"


def encode_event(event: dict[str, Any]) -> str:
    """Serialize one worker event as a single JSON line."""
    return json.dumps(event, ensure_ascii=False, default=str) + "\n"


def decode_event(line: str) -> dict[str, Any] | None:
    """Parse one worker event line; return None for non-protocol output."""
    text = line.strip()
    if not text.startswith("{"):
        return None
    try:
        event = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict) or "event" not in event:
        return None
    return event


__all__ = [
    "DEFAULT_LIMITS",
    "EVENT_FAILED",
    "EVENT_FINISHED",
    "EVENT_PROGRESS",
    "EVENT_RESULT",
    "EVENT_STARTED",
    "TASK_KINDS",
    "ResourceLimits",
    "decode_event",
    "encode_event",
    "limits_for",
]

"""Independent monitor surface: process metrics, queues, and session logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from advp import lifecycle
from advp.api.deps import DbSession
from advp.api.raw_logs import SESSION_STARTED_AT, _parse_time
from advp.api.tasks import task_state
from advp.config import get_settings
from advp.logging_config import redact
from advp.tasks import TASK_COORDINATOR

router = APIRouter(prefix="/system/monitor", tags=["monitor"])

_ALLOWED_FIELDS = ("ts", "level", "logger", "message")


def _log_file() -> Path:
    settings = get_settings()
    log_dir = settings.log_dir or (settings.workspace_dir / "logs")
    return log_dir / "advp.jsonl"


def _redacted_entries(limit: int) -> list[dict[str, Any]]:
    path = _log_file()
    if not path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-limit * 4 :]
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict):
            continue
        created = _parse_time(record.get("ts"))
        if created is None or created < SESSION_STARTED_AT:
            continue
        core = {key: record.get(key) for key in _ALLOWED_FIELDS}
        extras = {
            key: value
            for key, value in record.items()
            if key not in _ALLOWED_FIELDS and key not in {"exception"}
        }
        entries.append(redact({**core, **extras}))
    return entries[-limit:]


@router.get("")
def monitor_snapshot(session: DbSession) -> dict[str, Any]:
    """Return worker, queue, task, and log availability metrics."""
    enabled = get_settings().monitor_enabled
    return {
        "enabled": enabled,
        "coordinator": TASK_COORDINATOR.snapshot(),
        "tasks": task_state(session),
        "lifecycle": lifecycle.shutdown_state(),
        "log": {
            "available": enabled and _log_file().is_file(),
            "session_started_at": SESSION_STARTED_AT.isoformat(),
        },
    }


@router.get("/logs")
def monitor_logs(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return current-session redacted log entries for the monitor console."""
    if not get_settings().monitor_enabled:
        raise HTTPException(
            status_code=403,
            detail={"code": "monitor_disabled", "message": "the monitor is disabled"},
        )
    entries = _redacted_entries(limit)
    return {
        "entries": entries,
        "count": len(entries),
        "session_started_at": SESSION_STARTED_AT.isoformat(),
    }


@router.get("/logs/export")
def monitor_logs_export(limit: int = Query(default=2000, ge=1, le=5000)) -> Response:
    """Download the current-session redacted log as JSON Lines."""
    if not get_settings().monitor_enabled:
        raise HTTPException(
            status_code=403,
            detail={"code": "monitor_disabled", "message": "the monitor is disabled"},
        )
    body = "".join(
        json.dumps(entry, ensure_ascii=False, default=str) + "\n"
        for entry in _redacted_entries(limit)
    )
    return Response(
        content=body,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": 'attachment; filename="advp-monitor.jsonl"'},
    )

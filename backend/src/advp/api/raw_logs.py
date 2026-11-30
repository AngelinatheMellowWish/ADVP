"""Controlled access to the current session's redacted application log."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from advp.config import get_settings
from advp.logging_config import redact

router = APIRouter(tags=["logs"])

SESSION_STARTED_AT = datetime.now(UTC)
_ALLOWED_FIELDS = ("ts", "level", "logger", "message")


def _enabled() -> bool:
    return os.getenv("ADVP_RAW_LOGS", "0").strip().lower() in {"1", "true", "yes"}


def _log_file() -> Path:
    settings = get_settings()
    log_dir = settings.log_dir or (settings.workspace_dir / "logs")
    return log_dir / "advp.jsonl"


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


@router.get("/logs/raw")
def raw_logs(
    confirm: bool = Query(False),
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    """Return current-session redacted JSONL lines; opt-in and confirmation required."""
    if not _enabled():
        raise HTTPException(
            status_code=403,
            detail={
                "code": "raw_logs_disabled",
                "message": "raw application logs are disabled",
                "hint": "Set ADVP_RAW_LOGS=1 and restart the service to enable them.",
            },
        )
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "raw_logs_confirmation_required",
                "message": "raw logs require explicit confirmation",
                "hint": "Retry with confirm=true after reviewing the redaction policy.",
            },
        )

    path = _log_file()
    entries: list[dict[str, Any]] = []
    if path.is_file():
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
            sanitized = redact({key: record.get(key) for key in _ALLOWED_FIELDS})
            entries.append(sanitized)
        entries = entries[-limit:]

    return {
        "entries": entries,
        "count": len(entries),
        "limit": limit,
        "session_started_at": SESSION_STARTED_AT.isoformat(),
    }

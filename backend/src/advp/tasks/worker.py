"""Subprocess entry point for isolated ADVP tasks.

Workers receive a task kind and id, perform the long-running work, and emit
JSON line events on stdout. The coordinator owns scheduling state; workers own
only their task's domain rows through the shared WAL database.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

from advp.config import get_settings
from advp.db import configure_database, get_session
from advp.logging_config import redact_text
from advp.tasks.protocol import TASK_KINDS, encode_event


def _emit(event: dict[str, Any]) -> None:
    try:
        sys.stdout.write(encode_event(event))
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def _read_payload() -> dict[str, Any]:
    try:
        line = sys.stdin.readline()
    except (OSError, ValueError):
        return {}
    if not line:
        return {}
    try:
        message = json.loads(line)
    except json.JSONDecodeError:
        return {}
    if not isinstance(message, dict):
        return {}
    payload = message.get("payload")
    return payload if isinstance(payload, dict) else {}


def _run(kind: str, task_id: str, payload: dict[str, Any]) -> None:
    if kind == "import":
        from advp import import_jobs

        session = get_session()
        try:
            import_jobs.execute_import_job(session, task_id, claimed=True)
        finally:
            session.close()
        return
    if kind == "pipeline":
        from advp import pipelines

        session = get_session()
        try:
            pipelines.execute_run(session, task_id)
        finally:
            session.close()
        return
    if kind == "export":
        from advp import export_jobs

        export_jobs.run_job(task_id)
        return
    if kind == "render":
        from advp import render3d

        render3d.execute_render_job(task_id)
        return
    if kind == "selftest":
        _selftest(payload)
        return
    raise ValueError(f"unsupported task kind: {kind}")


def _selftest(payload: dict[str, Any]) -> None:
    """Deterministic probe used by isolation acceptance tests."""
    duration_ms = max(0, int(payload.get("sleep_ms") or 0))
    deadline = time.monotonic() + duration_ms / 1000
    _emit({"event": "progress", "progress": 5})
    while time.monotonic() < deadline:
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
    if payload.get("fail"):
        raise RuntimeError("selftest failure requested")
    _emit({"event": "progress", "progress": 100})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="advp-task-worker")
    parser.add_argument("--kind", required=True, choices=TASK_KINDS)
    parser.add_argument("--id", required=True)
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_database(settings.database_path, create_parent=False)
    payload = _read_payload()
    _emit(
        {
            "event": "started",
            "kind": args.kind,
            "id": args.id,
            "pid": os.getpid(),
        }
    )
    try:
        _run(args.kind, args.id, payload)
    except SystemExit:
        raise
    except BaseException as exc:
        _emit(
            {
                "event": "failed",
                "kind": args.kind,
                "id": args.id,
                "error": redact_text(str(exc))[:2000] or exc.__class__.__name__,
            }
        )
        return 1
    _emit({"event": "finished", "kind": args.kind, "id": args.id})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Independent console monitor for the local ADVP service.

The launcher opens this module in a new console window. It only reads loopback
metrics and redacted logs, never stops the backend, and can export the current
session log as JSON Lines.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx


def _base_url() -> str:
    explicit = os.getenv("ADVP_MONITOR_URL")
    if explicit:
        return explicit.rstrip("/")
    port = os.getenv("ADVP_PORT", "8765")
    return f"http://127.0.0.1:{port}"


def _token() -> str | None:
    return os.getenv("ADVP_MONITOR_TOKEN") or os.getenv("ADVP_AUTH_TOKEN") or None


def _client() -> httpx.Client:
    token = _token()
    headers: dict[str, str] = {"x-advp-token": token} if token else {}
    return httpx.Client(base_url=_base_url(), headers=headers, timeout=5.0)


def _percent(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if 0.0 <= number <= 1.0:
        number *= 100.0
    return round(number, 1)


def _task_percent(task: dict[str, Any]) -> float:
    """Prefer the canonical 0-100 field and fall back to legacy units."""
    if "progress_percent" in task:
        try:
            return round(float(task["progress_percent"]), 1)
        except (TypeError, ValueError):
            return 0.0
    return _percent(task.get("progress", 0))


def _attach_console() -> None:
    """Bind standard streams to this process's own console window."""
    if os.name != "nt" or not os.getenv("ADVP_MONITOR_CONSOLE"):
        return
    try:
        sys.stdout = open(  # noqa: SIM115 - console handle lives for the process
            "CONOUT$", "w", encoding="utf-8", buffering=1
        )
        sys.stderr = open(  # noqa: SIM115 - console handle lives for the process
            "CONOUT$", "w", encoding="utf-8", buffering=1
        )
    except OSError:
        return
    with contextlib.suppress(OSError):
        sys.stdin = open("CONIN$", encoding="utf-8")  # noqa: SIM115


def render_snapshot(snapshot: dict[str, Any], logs: dict[str, Any] | None = None) -> str:
    """Render one monitor frame as plain text."""
    lines: list[str] = []
    lines.append("ADVP monitor  (q quit, e export redacted JSONL, Ctrl+C quit)")
    lines.append("=" * 78)
    coordinator = snapshot.get("coordinator") or {}
    backend = coordinator.get("backend") or snapshot.get("backend") or {}
    lines.append(
        "Backend PID {pid}  CPU {cpu}%  MEM {mem} MiB  threads {threads}  mode {mode}".format(
            pid=coordinator.get("backend_pid", "?"),
            cpu=backend.get("cpu_percent", "?"),
            mem=backend.get("memory_mb", "?"),
            threads=backend.get("threads", "?"),
            mode=coordinator.get("mode", "?"),
        )
    )
    tasks = snapshot.get("tasks") or {}
    counts = tasks.get("counts") or {}
    lines.append(
        "Tasks  pipeline {pipelines}  import {imports}  export {exports}  "
        "render {render_jobs}  live {live_streams}".format(
            pipelines=counts.get("pipelines", 0),
            imports=counts.get("imports", 0),
            exports=counts.get("exports", 0),
            render_jobs=counts.get("render_jobs", 0),
            live_streams=counts.get("live_streams", 0),
        )
    )
    queues = coordinator.get("queues") or {}
    if queues:
        lines.append(
            "Queues  " + "  ".join(f"{kind}={len(ids)}" for kind, ids in sorted(queues.items()))
        )
    else:
        lines.append("Queues  empty")
    workers = coordinator.get("workers") or []
    lines.append("")
    lines.append("Workers")
    if workers:
        for worker in workers:
            lines.append(
                "  {kind:<9} {task:<20} pid {pid:<7} cpu {cpu}%  mem {mem} MiB  "
                "{progress}%  {elapsed}ms".format(
                    kind=str(worker.get("kind", "?")),
                    task=str(worker.get("task_id", "?"))[:20],
                    pid=worker.get("pid", "?"),
                    cpu=worker.get("cpu_percent"),
                    mem=worker.get("memory_mb"),
                    progress=_task_percent(worker),
                    elapsed=worker.get("elapsed_ms", 0),
                )
            )
    else:
        lines.append("  (no isolated workers running)")
    recent = coordinator.get("recent") or []
    if recent:
        lines.append("")
        lines.append("Recent task outcomes")
        for entry in recent[-5:]:
            lines.append(
                "  {kind:<9} {task:<20} {outcome:<9} {reason}".format(
                    kind=str(entry.get("kind", "?")),
                    task=str(entry.get("task_id", "?"))[:20],
                    outcome=str(entry.get("outcome", "?")),
                    reason=str(entry.get("reason") or entry.get("error") or "")[:40],
                )
            )
    if logs is not None:
        lines.append("")
        lines.append(f"Session logs (redacted)  count={logs.get('count', 0)}")
        for entry in list(logs.get("entries") or [])[-12:]:
            lines.append(
                "  {ts} {level:<8} {logger:<14} {message}".format(
                    ts=str(entry.get("ts", ""))[11:19],
                    level=str(entry.get("level", "")),
                    logger=str(entry.get("logger", ""))[:14],
                    message=str(entry.get("message", ""))[:90],
                )
            )
    lines.append("=" * 78)
    return "\n".join(lines)


def _read_key() -> str | None:
    if os.name != "nt":
        return None
    try:
        import msvcrt
    except ImportError:  # pragma: no cover - non-Windows
        return None
    if not msvcrt.kbhit():
        return None
    try:
        return msvcrt.getwch()
    except (OSError, UnicodeDecodeError):
        return None


def _export_logs(client: httpx.Client) -> Path | None:
    try:
        response = client.get("/api/system/monitor/logs/export")
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = Path.cwd() / f"advp-monitor-{stamp}.jsonl"
    target.write_text(response.text, encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="advp-monitor")
    parser.add_argument("--interval", type=float, default=1.5)
    parser.add_argument("--once", action="store_true", help="render one frame and exit")
    args = parser.parse_args(argv)
    if not args.once:
        _attach_console()
    with _client() as client:
        while True:
            try:
                snapshot = client.get("/api/system/monitor").json()
                logs = client.get("/api/system/monitor/logs", params={"limit": 200}).json()
            except (httpx.HTTPError, json.JSONDecodeError) as exc:
                if args.once:
                    print(f"monitor unavailable: {exc}")
                    return 1
                print("\rwaiting for local service ...", end="", flush=True)
                time.sleep(max(args.interval, 0.5))
                continue
            frame = render_snapshot(snapshot, logs)
            if args.once:
                print(frame)
                return 0
            os.system("cls" if os.name == "nt" else "clear")
            print(frame)
            deadline = time.monotonic() + max(args.interval, 0.2)
            while time.monotonic() < deadline:
                key = _read_key()
                if key is None:
                    time.sleep(0.05)
                    continue
                if key.lower() == "q" or key == "\x03":
                    return 0
                if key.lower() == "e":
                    exported = _export_logs(client)
                    if exported is None:
                        print("export failed")
                    else:
                        print(f"exported {exported}")
                    time.sleep(1.0)


if __name__ == "__main__":
    raise SystemExit(main())

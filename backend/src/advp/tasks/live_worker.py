"""Isolated live-source worker: streams decoded records to the API process."""

from __future__ import annotations

import argparse
import json
import sys
import threading
from typing import Any

from advp import live
from advp.tasks.protocol import encode_event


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
    payload = message.get("payload") if isinstance(message, dict) else None
    return payload if isinstance(payload, dict) else {}


def _watch_control(stop_event: threading.Event) -> None:
    try:
        for line in sys.stdin:
            if line.strip() == "stop":
                stop_event.set()
                return
    except (OSError, ValueError):
        stop_event.set()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="advp-live-worker")
    parser.add_argument("--kind", required=True, choices=["websocket", "kafka"])
    parser.add_argument("--id", required=True)
    args = parser.parse_args(argv)
    payload = _read_payload()
    stop_event = threading.Event()
    threading.Thread(
        target=_watch_control,
        args=(stop_event,),
        name=f"advp-live-control-{args.id[:8]}",
        daemon=True,
    ).start()

    def on_records(records: list[dict[str, Any]]) -> None:
        _emit({"event": "records", "records": records})

    def on_status(status: str, error: str | None) -> None:
        _emit({"event": "status", "status": status, "error": error})

    raw_config = payload.get("config")
    config = raw_config if isinstance(raw_config, dict) else {}
    try:
        live.run_source(
            args.kind,
            config,
            on_records=on_records,
            on_status=on_status,
            stop_event=stop_event,
        )
    except BaseException as exc:  # noqa: BLE001 - surface a final status before exit
        _emit({"event": "status", "status": "error", "error": str(exc)[:300]})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

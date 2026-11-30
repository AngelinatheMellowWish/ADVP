"""In-memory live WebSocket/Kafka sessions for realtime chart windows.

Sources run in-process by default and in an isolated worker process when
``ADVP_TASK_ISOLATION=process``. Either way the API owns the bounded ring buffer
and reads it through the same snapshot contract.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from confluent_kafka import Consumer, KafkaError
from websockets.sync.client import connect as ws_connect

from advp.config import get_settings
from advp.ingest.message_formats import build_decoder
from advp.ingest.remote import auth_headers
from advp.tasks.protocol import decode_event, encode_event

logger = logging.getLogger("advp.live")

CONSUMER_FACTORY: Callable[..., Consumer] = Consumer
_CREATE_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

RecordsCallback = Callable[[list[dict[str, Any]]], None]
StatusCallback = Callable[[str, str | None], None]


class LiveError(Exception):
    """A live session cannot be created or is no longer available."""

    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass(slots=True)
class LiveSession:
    id: str
    kind: str
    config: dict[str, Any]
    max_messages: int
    sample_interval_ms: int = 0
    status: str = "connecting"
    paused: bool = False
    error: str | None = None
    records: deque[dict[str, Any]] = field(default_factory=deque)
    sequence: int = 0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    last_emit: float = 0.0
    stop_event: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None
    process: subprocess.Popen[str] | None = None
    mode: str = "inline"
    reader: threading.Thread | None = None

    def snapshot(self, since: int | None = None) -> dict[str, Any]:
        records = list(self.records)
        oldest_sequence = self.sequence - len(records) + 1 if records else 0
        reset = since is None or since >= self.sequence or since < oldest_sequence - 1
        if reset:
            selected = records
            from_sequence = oldest_sequence
        else:
            assert since is not None
            offset = max(0, since - oldest_sequence + 1)
            selected = records[offset:]
            from_sequence = oldest_sequence + offset
        return {
            "session_id": self.id,
            "kind": self.kind,
            "status": self.status,
            "paused": self.paused,
            "error": self.error,
            "sequence": self.sequence,
            "count": len(selected),
            "buffer_count": len(records),
            "records": selected,
            "reset": reset,
            "oldest_sequence": oldest_sequence,
            "from_sequence": from_sequence,
            "to_sequence": self.sequence,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def apply_status(self, status: str, error: str | None) -> None:
        self.status = status
        self.error = error
        self.updated_at = time.time()

    def append_records(self, records: list[dict[str, Any]]) -> None:
        """Append decoded records respecting pause and sampling."""
        if not records or self.paused or self.stop_event.is_set():
            return
        now = time.monotonic()
        if self.sample_interval_ms > 0 and now - self.last_emit < self.sample_interval_ms / 1000:
            return
        self.last_emit = now
        for record in records:
            self.records.append(record)
        self.sequence += len(records)
        if self.status != "live":
            self.status = "live"
        self.updated_at = time.time()


class LiveSessionManager:
    """Own live source threads or worker processes and bounded ring buffers."""

    def __init__(self, *, ttl_seconds: float = 1800.0) -> None:
        self._sessions: dict[str, LiveSession] = {}
        self._lock = threading.Lock()
        self.ttl_seconds = ttl_seconds

    def create(
        self,
        *,
        kind: str,
        config: dict[str, Any],
        max_messages: int = 1000,
        sample_interval_ms: int = 0,
    ) -> LiveSession:
        self.cleanup()
        limit = min(max(max_messages, 10), 5000)
        session = LiveSession(
            id=uuid.uuid4().hex,
            kind=kind,
            config=dict(config),
            max_messages=limit,
            sample_interval_ms=min(max(sample_interval_ms, 0), 60_000),
            records=deque(maxlen=limit),
        )
        with self._lock:
            self._sessions[session.id] = session
        if get_settings().task_isolation == "process":
            session.mode = "process"
            self._start_worker(session)
        else:
            thread = threading.Thread(
                target=self._run,
                args=(session,),
                name=f"advp-live-{session.id[:8]}",
                daemon=True,
            )
            session.thread = thread
            thread.start()
        return session

    def get(self, session_id: str) -> LiveSession:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise LiveError("live_session_not_found", "live session was not found", 404)
        return session

    def active_count(self) -> int:
        """Return the number of sessions that are not stopped or errored."""
        with self._lock:
            return sum(
                1
                for session in self._sessions.values()
                if session.status not in {"stopped", "error"}
            )

    def snapshot(self, session_id: str, since: int | None = None) -> dict[str, Any]:
        return self.get(session_id).snapshot(since=since)

    def pause(self, session_id: str) -> dict[str, Any]:
        session = self.get(session_id)
        session.paused = True
        session.updated_at = time.time()
        self._control(session, "pause")
        return session.snapshot()

    def resume(self, session_id: str) -> dict[str, Any]:
        session = self.get(session_id)
        session.paused = False
        session.updated_at = time.time()
        if session.status == "paused":
            session.status = "live"
        self._control(session, "resume")
        return session.snapshot()

    def stop(self, session_id: str) -> dict[str, Any]:
        session = self.get(session_id)
        self._stop_session(session)
        return session.snapshot()

    def cleanup(self) -> None:
        now = time.time()
        expired: list[LiveSession] = []
        with self._lock:
            for session_id, session in list(self._sessions.items()):
                if session.status == "stopped" or now - session.updated_at > self.ttl_seconds:
                    expired.append(session)
                    self._sessions.pop(session_id, None)
        for session in expired:
            self._stop_session(session)

    def shutdown(self) -> None:
        """Stop every session on service shutdown."""
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            self._stop_session(session)

    def _stop_session(self, session: LiveSession) -> None:
        session.stop_event.set()
        session.paused = False
        if session.status not in {"stopped", "error"}:
            session.status = "stopped"
        session.updated_at = time.time()
        process = session.process
        if process is None:
            return
        self._control(session, "stop")
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                process.terminate()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    process.kill()
                    process.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    pass
        session.process = None

    def _start_worker(self, session: LiveSession) -> None:
        env = os.environ.copy()
        env["ADVP_TASK_WORKER"] = "1"
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "advp.tasks.live_worker",
                    "--kind",
                    session.kind,
                    "--id",
                    session.id,
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                creationflags=_CREATE_FLAGS,
            )
        except OSError as exc:
            session.apply_status("error", f"live source error (details redacted): {exc}")
            return
        session.process = process
        try:
            if process.stdin is not None:
                process.stdin.write(
                    json.dumps(
                        {
                            "payload": {
                                "config": session.config,
                                "max_messages": session.max_messages,
                                "sample_interval_ms": session.sample_interval_ms,
                            }
                        },
                        ensure_ascii=False,
                        default=str,
                    )
                )
                process.stdin.write("\n")
                process.stdin.flush()
        except (OSError, ValueError):
            pass
        reader = threading.Thread(
            target=self._read_worker,
            args=(session, process),
            name=f"advp-live-reader-{session.id[:8]}",
            daemon=True,
        )
        session.reader = reader
        reader.start()

    def _read_worker(self, session: LiveSession, process: subprocess.Popen[str]) -> None:
        stream = process.stdout
        if stream is None:
            return
        try:
            for line in stream:
                event = decode_event(line)
                if event is None:
                    continue
                if event.get("event") == "records":
                    records = event.get("records")
                    if isinstance(records, list):
                        session.append_records([item for item in records if isinstance(item, dict)])
                elif event.get("event") == "status":
                    status = str(event.get("status") or session.status)
                    error = event.get("error")
                    session.apply_status(status, str(error) if error else None)
        except (OSError, ValueError):
            pass
        finally:
            if not session.stop_event.is_set() and session.status not in {"error", "stopped"}:
                session.apply_status(
                    "error",
                    "live worker exited unexpectedly; restart the session",
                )
            session.updated_at = time.time()

    @staticmethod
    def _control(session: LiveSession, command: str) -> None:
        process = session.process
        if process is None or process.stdin is None:
            return
        try:
            process.stdin.write(command + "\n")
            process.stdin.flush()
        except (OSError, ValueError):
            return

    def _run(self, session: LiveSession) -> None:
        """Inline source loop used by development and tests."""
        run_source(
            session.kind,
            session.config,
            on_records=session.append_records,
            on_status=session.apply_status,
            stop_event=session.stop_event,
        )


def run_source(
    kind: str,
    config: dict[str, Any],
    *,
    on_records: RecordsCallback,
    on_status: StatusCallback,
    stop_event: threading.Event,
) -> None:
    """Consume one source until the stop event fires."""
    if kind == "websocket":
        _run_websocket(config, on_records, on_status, stop_event)
    else:
        _run_kafka(config, on_records, on_status, stop_event)


def _run_websocket(
    config: dict[str, Any],
    on_records: RecordsCallback,
    on_status: StatusCallback,
    stop_event: threading.Event,
) -> None:
    url = str(config.get("url", ""))
    headers = dict(config.get("headers") or {})
    headers.update(auth_headers(config.get("auth")))
    try:
        decoder = build_decoder(config.get("decode"))
    except Exception as exc:  # noqa: BLE001 - surface decode setup failures
        on_status("error", _safe_error(exc, config))
        return
    backoff = 0.5
    while not stop_event.is_set():
        try:
            with ws_connect(
                url,
                additional_headers=headers or None,
                open_timeout=float(config.get("open_timeout", 10)),
            ) as socket:
                on_status("live", None)
                backoff = 0.5
                while not stop_event.is_set():
                    try:
                        raw = socket.recv(timeout=1.0)
                    except TimeoutError:
                        continue
                    on_records(decoder(raw))
        except Exception as exc:  # noqa: BLE001 - live source errors are surfaced
            if stop_event.is_set():
                break
            on_status("reconnecting", _safe_error(exc, config))
            stop_event.wait(backoff)
            backoff = min(5.0, backoff * 2)
    on_status("stopped", None)


def _run_kafka(
    config: dict[str, Any],
    on_records: RecordsCallback,
    on_status: StatusCallback,
    stop_event: threading.Event,
) -> None:
    consumer_config = dict(config.get("consumer_config") or {})
    topic = str(config.get("topic", ""))
    try:
        decoder = build_decoder(config.get("decode"))
    except Exception as exc:  # noqa: BLE001 - surface decode setup failures
        on_status("error", _safe_error(exc, config))
        return
    backoff = 0.5
    while not stop_event.is_set():
        consumer: Consumer | None = None
        try:
            consumer = CONSUMER_FACTORY(consumer_config)
            consumer.subscribe([topic])
            on_status("live", None)
            backoff = 0.5
            while not stop_event.is_set():
                message = consumer.poll(1.0)
                if message is None:
                    continue
                error = message.error()
                if error is not None:
                    if error.code() == KafkaError._PARTITION_EOF:
                        continue
                    raise RuntimeError(f"Kafka consume error: {error}")
                records = decoder(message.value())
                for record in records:
                    record.setdefault("_kafka_topic", message.topic())
                    record.setdefault("_kafka_partition", message.partition())
                    record.setdefault("_kafka_offset", message.offset())
                on_records(records)
                consumer.commit(message=message, asynchronous=True)
        except Exception as exc:  # noqa: BLE001 - live source errors are surfaced
            if stop_event.is_set():
                break
            on_status("reconnecting", _safe_error(exc, config))
            stop_event.wait(backoff)
            backoff = min(5.0, backoff * 2)
        finally:
            if consumer is not None:
                consumer.close()
    on_status("stopped", None)


def encode_worker_event(event: dict[str, Any]) -> str:
    """Encode one live worker event for the parent reader."""
    return encode_event(event)


def _safe_error(exc: Exception, config: dict[str, Any]) -> str:
    text = str(exc)[:300]
    for value in _secret_values(config):
        if len(value) >= 4:
            text = text.replace(value, "***")
    lowered = text.lower()
    if any(key in lowered for key in ("password", "token", "secret", "sasl")):
        return "live source error (details redacted)"
    return text


def _secret_values(config: dict[str, Any]) -> list[str]:
    values: list[str] = []
    consumer = config.get("consumer_config") or {}
    if isinstance(consumer, dict):
        values.extend(
            str(value)
            for key, value in consumer.items()
            if any(part in str(key).lower() for part in ("password", "secret", "token"))
        )
    headers = config.get("headers") or {}
    if isinstance(headers, dict):
        values.extend(str(value) for value in headers.values())
    auth = config.get("auth") or {}
    if isinstance(auth, dict):
        values.extend(
            str(value)
            for key, value in auth.items()
            if any(part in str(key).lower() for part in ("token", "password", "value"))
        )
    return values


MANAGER = LiveSessionManager()

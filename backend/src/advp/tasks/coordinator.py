"""Task coordinator: isolated worker subprocesses, limits, recovery, metrics.

The coordinator owns scheduling state and every terminal status transition for
isolated tasks. Workers perform the long-running work with their own database
session against the shared WAL database. Progress stays in the persisted task
rows, so the API and monitor can observe it without IPC polling.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from advp.config import get_settings
from advp.logging_config import redact_text
from advp.tasks.limits import ProcessLimit, apply_memory_limit, process_memory_mb, process_usage
from advp.tasks.protocol import (
    TASK_KINDS,
    ResourceLimits,
    decode_event,
    limits_for,
)

logger = logging.getLogger("advp.tasks")

_CREATE_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
_QUEUED = "queued"
_STARTED = "started"
_FAILED = "failed"


@dataclass(slots=True)
class _WorkerHandle:
    kind: str
    task_id: str
    process: subprocess.Popen[str]
    limits: ResourceLimits
    started_at: float
    started_iso: str
    deadline: float
    limit: ProcessLimit = field(default_factory=ProcessLimit)
    watcher: threading.Thread | None = None
    cancelled: bool = False
    exit_code: int | None = None
    finished_at: float | None = None
    progress: int | None = None
    memory_mb: float | None = None
    last_event: str | None = None
    error: str | None = None
    stderr_tail: deque[str] = field(default_factory=lambda: deque(maxlen=40))

    @property
    def key(self) -> tuple[str, str]:
        return (self.kind, self.task_id)

    def as_dict(self) -> dict[str, Any]:
        usage = process_usage(self.process.pid) if self.process.poll() is None else None
        ended = self.finished_at or time.monotonic()
        return {
            "kind": self.kind,
            "task_id": self.task_id,
            "pid": self.process.pid,
            "state": "running" if self.process.poll() is None else "exiting",
            "started_at": self.started_iso,
            "elapsed_ms": int((ended - self.started_at) * 1000),
            "progress": self.progress,
            "memory_mb": round(usage.memory_mb, 1) if usage else self.memory_mb,
            "cpu_percent": usage.cpu_percent if usage else None,
            "threads": usage.threads if usage else None,
            "limits": self.limits.as_dict(),
            "last_event": self.last_event,
            "error": self.error,
        }


class TaskCoordinator:
    """Schedule task workers and enforce per-kind concurrency and limits."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._workers: dict[tuple[str, str], _WorkerHandle] = {}
        self._queues: dict[str, deque[tuple[str, dict[str, Any] | None]]] = {
            kind: deque() for kind in TASK_KINDS
        }
        self._history: deque[dict[str, Any]] = deque(maxlen=50)

    def submit(
        self,
        kind: str,
        task_id: str,
        *,
        payload: dict[str, Any] | None = None,
    ) -> str:
        """Start a worker or queue it; returns ``started``/``queued``/``failed``."""
        if kind not in TASK_KINDS:
            raise ValueError(f"unsupported task kind: {kind}")
        key = (kind, task_id)
        with self._lock:
            if key in self._workers:
                return _STARTED
            if any(item[0] == task_id for item in self._queues[kind]):
                return _QUEUED
            if self._running_count(kind) >= self._capacity(kind):
                self._queues[kind].append((task_id, payload))
                logger.info("task_queued", extra={"kind": kind, "task_id": task_id})
                return _QUEUED
            return self._start_locked(kind, task_id, payload)

    def cancel(self, kind: str, task_id: str) -> bool:
        """Drop a queued task or terminate a running worker."""
        key = (kind, task_id)
        with self._lock:
            queue = self._queues.get(kind)
            if queue is not None:
                for index, item in enumerate(queue):
                    if item[0] == task_id:
                        del queue[index]
                        return True
            handle = self._workers.get(key)
        if handle is None:
            return False
        handle.cancelled = True
        self._terminate(handle.process)
        return True

    def running(self, kind: str | None = None, task_id: str | None = None) -> bool:
        """Return True when a worker is currently running."""
        with self._lock:
            if kind is not None and task_id is not None:
                return (kind, task_id) in self._workers
            if kind is None:
                return bool(self._workers)
            return any(handle.kind == kind for handle in self._workers.values())

    def snapshot(self) -> dict[str, Any]:
        """Return worker, queue, and process metrics for the monitor."""
        with self._lock:
            workers = [handle.as_dict() for handle in self._workers.values()]
            queues = {
                kind: [item[0] for item in queue] for kind, queue in self._queues.items() if queue
            }
            history = list(self._history)
        usage = process_usage(os.getpid())
        return {
            "mode": get_settings().task_isolation,
            "backend_pid": os.getpid(),
            "backend": usage.as_dict() if usage else None,
            "workers": workers,
            "queues": queues,
            "queue_total": sum(len(queue) for queue in queues.values()),
            "limits": {kind: limits_for(kind).as_dict() for kind in TASK_KINDS},
            "recent": history,
        }

    def recover(self, session: Session) -> dict[str, Any]:
        """Recover or fail tasks left behind by a previous service process."""
        from advp import export_jobs, import_jobs, pipelines, render3d

        if get_settings().task_isolation != "process":
            render3d.recover_jobs(session)
            interrupted = import_jobs.recover_import_jobs(session)
            import_jobs.resume_pending_import_jobs(session)
            return {"mode": "inline", "interrupted": len(interrupted or [])}

        render3d.recover_jobs(session, requeue_pending=False)
        import_rows = import_jobs.recover_import_jobs(session)
        pipeline_rows = pipelines.recover_runs(session)
        export_rows = export_jobs.recover_jobs(session)

        pending = (
            [("import", job_id) for job_id in import_jobs.pending_import_job_ids(session)]
            + [("pipeline", run_id) for run_id in pipelines.pending_run_ids(session)]
            + [("export", job_id) for job_id in export_jobs.pending_job_ids(session)]
            + [("render", job_id) for job_id in render3d.pending_job_ids(session)]
        )
        resumed = 0
        for kind, task_id in pending:
            if self.submit(kind, task_id) == _STARTED:
                resumed += 1
        result = {
            "mode": "process",
            "interrupted": len(import_rows) + len(pipeline_rows) + len(export_rows),
            "resumed": resumed,
        }
        logger.info("tasks_recovered", extra=result)
        return result

    def shutdown(self, timeout: float = 5.0) -> None:
        """Terminate every worker on service shutdown."""
        with self._lock:
            handles = list(self._workers.values())
            for queue in self._queues.values():
                queue.clear()
        for handle in handles:
            handle.cancelled = True
            self._terminate(handle.process)
        deadline = time.monotonic() + timeout
        for handle in handles:
            watcher = handle.watcher
            if watcher is not None:
                watcher.join(timeout=max(0.0, deadline - time.monotonic()))

    def _start_locked(
        self,
        kind: str,
        task_id: str,
        payload: dict[str, Any] | None,
    ) -> str:
        if kind == "import":
            from advp import import_jobs

            if not import_jobs.claim_import_job(task_id):
                return _QUEUED
        limits = limits_for(kind)
        env = os.environ.copy()
        env["ADVP_TASK_WORKER"] = "1"
        env.setdefault("PYTHONIOENCODING", "utf-8")
        command = [
            sys.executable,
            "-m",
            "advp.tasks.worker",
            "--kind",
            kind,
            "--id",
            task_id,
        ]
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                creationflags=_CREATE_FLAGS,
            )
        except OSError as exc:
            self._fail(kind, task_id, f"task_runner_failed: {redact_text(str(exc))}")
            return _FAILED
        try:
            if process.stdin is not None:
                process.stdin.write(json.dumps({"payload": payload or {}}, ensure_ascii=False))
                process.stdin.write("\n")
                process.stdin.flush()
        except (OSError, ValueError):
            pass
        now = time.monotonic()
        handle = _WorkerHandle(
            kind=kind,
            task_id=task_id,
            process=process,
            limits=limits,
            started_at=now,
            started_iso=datetime.now(UTC).isoformat(),
            deadline=now + limits.timeout_seconds,
        )
        handle.limit = apply_memory_limit(process.pid, limits.memory_mb)
        self._workers[handle.key] = handle
        watcher = threading.Thread(
            target=self._watch,
            args=(handle,),
            name=f"advp-task-{kind}-{task_id[:8]}",
            daemon=True,
        )
        handle.watcher = watcher
        watcher.start()
        logger.info(
            "task_started",
            extra={
                "kind": kind,
                "task_id": task_id,
                "pid": process.pid,
                "memory_mb": limits.memory_mb,
                "timeout_seconds": limits.timeout_seconds,
            },
        )
        return _STARTED

    def _watch(self, handle: _WorkerHandle) -> None:
        process = handle.process
        reader = threading.Thread(target=self._read_stdout, args=(handle,), daemon=True)
        reader.start()
        stderr_reader = threading.Thread(target=self._read_stderr, args=(handle,), daemon=True)
        stderr_reader.start()
        reason: str | None = None
        while process.poll() is None:
            if time.monotonic() > handle.deadline:
                reason = "task_timeout"
                break
            memory = process_memory_mb(process.pid)
            if memory is not None:
                handle.memory_mb = memory
                if memory > handle.limits.memory_mb:
                    reason = "task_memory_limit"
                    break
            time.sleep(0.1)
        if reason is not None:
            self._terminate(process)
        try:
            code = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            code = process.wait(timeout=10)
        reader.join(timeout=2)
        stderr_reader.join(timeout=2)
        self._finalize(handle, code, reason)

    def _read_stdout(self, handle: _WorkerHandle) -> None:
        stream = handle.process.stdout
        if stream is None:
            return
        try:
            for line in stream:
                event = decode_event(line)
                if event is None:
                    continue
                handle.last_event = str(event.get("event") or "")
                progress = event.get("progress")
                if isinstance(progress, (int, float)):
                    handle.progress = int(progress)
                error = event.get("error")
                if isinstance(error, str) and error:
                    handle.error = redact_text(error)[:2000]
        except (OSError, ValueError):
            return

    def _read_stderr(self, handle: _WorkerHandle) -> None:
        stream = handle.process.stderr
        if stream is None:
            return
        try:
            for line in stream:
                text = redact_text(line.strip())
                if text:
                    handle.stderr_tail.append(text[:400])
        except (OSError, ValueError):
            return

    def _finalize(self, handle: _WorkerHandle, code: int, reason: str | None) -> None:
        handle.exit_code = code
        handle.finished_at = time.monotonic()
        with self._lock:
            self._workers.pop(handle.key, None)
        handle.limit.close()
        error: str | None = None
        if handle.cancelled:
            self._mark_cancelled(handle.kind, handle.task_id)
            outcome = "cancelled"
        elif reason == "task_timeout":
            error = f"task_timeout: {handle.kind} task exceeded {handle.limits.timeout_seconds}s"
            self._fail(handle.kind, handle.task_id, error)
            outcome = "failed"
        elif reason == "task_memory_limit":
            error = f"task_memory_limit_exceeded: worker exceeded {handle.limits.memory_mb} MiB"
            self._fail(handle.kind, handle.task_id, error)
            outcome = "failed"
        elif code != 0 or handle.last_event == "failed":
            error = handle.error or (handle.stderr_tail[-1] if handle.stderr_tail else "")
            message = error or f"task_worker_failed: worker exited with code {code}"
            self._fail(handle.kind, handle.task_id, message)
            outcome = "failed"
        else:
            outcome = "succeeded"
        handle.error = error or handle.error
        self._record(
            handle,
            {
                "kind": handle.kind,
                "task_id": handle.task_id,
                "pid": handle.process.pid,
                "outcome": outcome,
                "exit_code": code,
                "reason": reason,
                "error": handle.error,
                "elapsed_ms": int(
                    ((handle.finished_at or time.monotonic()) - handle.started_at) * 1000
                ),
            },
        )
        logger.info(
            "task_finished",
            extra={
                "kind": handle.kind,
                "task_id": handle.task_id,
                "pid": handle.process.pid,
                "outcome": outcome,
                "exit_code": code,
                "reason": reason,
            },
        )
        self._drain_queue(handle.kind)

    def _drain_queue(self, kind: str) -> None:
        with self._lock:
            while self._running_count(kind) < self._capacity(kind):
                queue = self._queues[kind]
                if not queue:
                    return
                task_id, payload = queue.popleft()
                self._start_locked(kind, task_id, payload)

    def _running_count(self, kind: str) -> int:
        return sum(1 for handle in self._workers.values() if handle.kind == kind)

    def _capacity(self, kind: str) -> int:
        if kind == "import":
            return max(1, min(get_settings().import_concurrency, 8))
        return {"pipeline": 2, "export": 2, "render": 1, "live": 8, "selftest": 4}.get(kind, 1)

    def _record(self, handle: _WorkerHandle, entry: dict[str, Any]) -> None:
        with self._lock:
            self._history.append(entry)

    def _fail(self, kind: str, task_id: str, error: str) -> None:
        message = redact_text(error)[:2000] or "task failed"
        if kind == "selftest":
            return
        try:
            if kind == "import":
                from advp import import_jobs

                import_jobs.fail_import_job(task_id, message)
            elif kind == "pipeline":
                from advp import pipelines

                pipelines.fail_run(task_id, message)
            elif kind == "export":
                from advp import export_jobs

                export_jobs.fail_job(task_id, message)
            elif kind == "render":
                from advp import render3d

                render3d.fail_job(task_id, message)
        except Exception:  # noqa: BLE001 - failure reporting must not crash the watcher
            logger.exception(
                "task_failure_persist_failed", extra={"kind": kind, "task_id": task_id}
            )
            return
        logger.error(
            "task_failure_recorded",
            extra={"kind": kind, "task_id": task_id, "error": message},
        )

    def _mark_cancelled(self, kind: str, task_id: str) -> None:
        try:
            if kind == "import":
                from advp import import_jobs

                import_jobs.mark_cancelled(task_id)
            elif kind == "pipeline":
                from advp import pipelines

                pipelines.seal_cancelled_run(task_id)
            elif kind == "render":
                from advp import render3d

                render3d.mark_cancelled(task_id)
        except Exception:  # noqa: BLE001 - cancellation reporting is best effort
            logger.exception("task_cancel_persist_failed", extra={"kind": kind, "task_id": task_id})

    @staticmethod
    def _terminate(process: subprocess.Popen[str]) -> None:
        if process.poll() is not None:
            return
        try:
            process.terminate()
        except OSError:
            return
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except OSError:
                return
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                return


TASK_COORDINATOR = TaskCoordinator()

__all__ = ["TASK_COORDINATOR", "TaskCoordinator"]

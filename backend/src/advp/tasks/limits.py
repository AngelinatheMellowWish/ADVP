"""Windows process limits and cross-platform memory sampling."""

from __future__ import annotations

import contextlib
import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass
from typing import Any

try:
    import psutil
except ImportError:  # pragma: no cover - psutil is an optional runtime probe
    psutil = None  # type: ignore[assignment]
_MB = 1024 * 1024
_kernel32: Any = None


@dataclass(slots=True)
class ProcessLimit:
    """A Windows Job Object that caps memory and kills its process on close."""

    handle: int | None = None

    def close(self) -> None:
        """Release the job; with kill-on-close this also terminates the worker."""
        if self.handle is None:
            return
        handle, self.handle = self.handle, None
        with contextlib.suppress(OSError):
            _kernel32.CloseHandle(wintypes.HANDLE(handle))


def apply_memory_limit(pid: int, memory_mb: int) -> ProcessLimit:
    """Assign a process to a memory-limited Job Object when supported."""
    if sys.platform != "win32" or memory_mb <= 0 or _kernel32 is None:
        return ProcessLimit()
    try:
        kernel32 = _kernel32
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return ProcessLimit()
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = (
            _JOB_OBJECT_LIMIT_PROCESS_MEMORY | _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        info.ProcessMemoryLimit = memory_mb * _MB
        configured = kernel32.SetInformationJobObject(
            job,
            _JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not configured:
            kernel32.CloseHandle(job)
            return ProcessLimit()
        access = _PROCESS_SET_QUOTA | _PROCESS_TERMINATE | _PROCESS_QUERY_LIMITED_INFORMATION
        process = kernel32.OpenProcess(access, False, pid)
        if not process:
            kernel32.CloseHandle(job)
            return ProcessLimit()
        try:
            assigned = kernel32.AssignProcessToJobObject(job, process)
        finally:
            kernel32.CloseHandle(process)
        if not assigned:
            kernel32.CloseHandle(job)
            return ProcessLimit()
        return ProcessLimit(handle=int(job))
    except OSError:
        return ProcessLimit()


@dataclass(frozen=True, slots=True)
class ProcessUsage:
    """One resource sample for a live process."""

    pid: int
    cpu_percent: float
    memory_mb: float
    threads: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "pid": self.pid,
            "cpu_percent": round(self.cpu_percent, 1),
            "memory_mb": round(self.memory_mb, 1),
            "threads": self.threads,
        }


def process_usage(pid: int) -> ProcessUsage | None:
    """Sample CPU, memory, and thread counts when psutil is available."""
    if psutil is None:
        return None
    try:
        process = psutil.Process(pid)
        with process.oneshot():
            memory = process.memory_info().rss / _MB
            cpu = process.cpu_percent(interval=None)
            threads = process.num_threads()
    except Exception:
        return None
    return ProcessUsage(pid=pid, cpu_percent=cpu, memory_mb=memory, threads=threads)


def process_memory_mb(pid: int) -> float | None:
    """Return resident memory in MiB, or None when sampling is unavailable."""
    usage = process_usage(pid)
    return None if usage is None else usage.memory_mb


if sys.platform == "win32":  # pragma: no cover - exercised only on Windows
    _JobObjectExtendedLimitInformation = 9
    _JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _PROCESS_SET_QUOTA = 0x0100
    _PROCESS_TERMINATE = 0x0001
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_uint64),
            ("WriteOperationCount", ctypes.c_uint64),
            ("OtherOperationCount", ctypes.c_uint64),
            ("ReadTransferCount", ctypes.c_uint64),
            ("WriteTransferCount", ctypes.c_uint64),
            ("OtherTransferCount", ctypes.c_uint64),
        ]

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    _kernel32.SetInformationJobObject.restype = wintypes.BOOL
    _kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    _kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
else:  # pragma: no cover - non-Windows path
    _kernel32 = None  # type: ignore[assignment]


__all__ = [
    "ProcessLimit",
    "ProcessUsage",
    "apply_memory_limit",
    "process_memory_mb",
    "process_usage",
]

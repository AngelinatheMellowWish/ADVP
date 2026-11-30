"""Packaged local launcher: random port, one-time token, browser bootstrap."""

from __future__ import annotations

import argparse
import os
import secrets
import socket
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import quote


def free_port() -> int:
    """Ask the OS for an unused loopback port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _install_root() -> Path:
    return Path(sys.executable).resolve().parent.parent


def _find_static(explicit: Path | None) -> Path | None:
    candidates = [
        explicit,
        _install_root() / "static",
        Path.cwd() / "static",
        Path(__file__).resolve().parents[3] / "frontend" / "dist",
        Path(__file__).resolve().parents[3] / "backend" / "static",
    ]
    for candidate in candidates:
        if candidate is not None and (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


def _find_share() -> Path | None:
    candidates = [
        _install_root() / "static-share",
        Path.cwd() / "static-share",
        Path(__file__).resolve().parents[3] / "frontend" / "dist-share",
    ]
    for candidate in candidates:
        if candidate is not None and (candidate / "share-plotly.js").is_file():
            return candidate.resolve()
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="advp-launcher")
    parser.add_argument("--port", type=int, default=0, help="0 chooses a free port")
    parser.add_argument("--static-dir", type=Path, help="frontend build directory")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-monitor", action="store_true", help="do not open the monitor console")
    args = parser.parse_args(argv)

    port = args.port or free_port()
    token = secrets.token_urlsafe(32)
    os.environ["ADVP_HOST"] = "127.0.0.1"
    os.environ["ADVP_PORT"] = str(port)
    os.environ["ADVP_AUTH_TOKEN"] = token
    os.environ["ADVP_ALLOW_SHUTDOWN"] = "1"
    os.environ["ADVP_TASK_ISOLATION"] = "process"
    static = _find_static(args.static_dir)
    if static is not None:
        os.environ["ADVP_STATIC_DIR"] = str(static)
    share = _find_share()
    if share is not None:
        os.environ["ADVP_SHARE_DIR"] = str(share)

    url = f"http://127.0.0.1:{port}/?token={quote(token)}"
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    monitor = None
    if not args.no_monitor and _monitor_auto_open():
        monitor = _open_monitor(port, token)

    import uvicorn

    from advp import lifecycle

    server = uvicorn.Server(
        uvicorn.Config(
            "advp.main:app",
            host="127.0.0.1",
            port=port,
            reload=False,
        )
    )
    lifecycle.configure_shutdown(
        enabled=True,
        mode="launcher",
        callback=lambda: setattr(server, "should_exit", True),
    )
    try:
        server.run()
    finally:
        if monitor is not None and monitor.poll() is None:
            monitor.terminate()
    return 0


def _monitor_auto_open() -> bool:
    """Resolve the stored monitor preference, defaulting to open."""
    try:
        from advp.config import get_settings
        from advp.eu2_settings import runtime_setting

        return bool(runtime_setting(get_settings(), "monitor_auto_open"))
    except Exception:
        return True


def _open_monitor(port: int, token: str) -> subprocess.Popen[str] | None:
    """Open the monitor console in its own window; failures are non-fatal."""
    env = os.environ.copy()
    env["ADVP_MONITOR_URL"] = f"http://127.0.0.1:{port}"
    env["ADVP_MONITOR_TOKEN"] = token
    env["ADVP_MONITOR_CONSOLE"] = "1"
    flags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
    try:
        return subprocess.Popen(
            [sys.executable, "-m", "advp.monitor"],
            env=env,
            creationflags=flags,
            stdin=subprocess.DEVNULL,
            text=True,
        )
    except OSError:
        return None


if __name__ == "__main__":
    raise SystemExit(main())

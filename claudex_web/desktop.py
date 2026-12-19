"""Launcher for the packaged desktop app (ClaudeX-Studio.exe).

Double-clicking the app runs this: it makes the ClaudeX home folder, picks a
free port, starts ClaudeX Studio on this machine only and opens the browser.
The console window stays open while Studio runs; closing it stops Studio.

From a checkout the same thing is:  python -m claudex_web.desktop
"""

from __future__ import annotations

import shutil
import socket
import sys

from claudex.config import BUNDLE_ROOT, PROJECT_ROOT

FIRST_PORT = 8765
PORT_TRIES = 20


def _free_port() -> int:
    """The first free port from 8765 up; 0 (any free port) if all are taken."""
    for port in range(FIRST_PORT, FIRST_PORT + PORT_TRIES):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    return 0


def _prepare_home() -> None:
    """Make ~/ClaudeX with runs/ and a .env.example next to where .env goes."""
    (PROJECT_ROOT / "runs").mkdir(parents=True, exist_ok=True)
    example = BUNDLE_ROOT / ".env.example"
    target = PROJECT_ROOT / ".env.example"
    if example.exists() and not target.exists():
        shutil.copyfile(example, target)


def _set_title(title: str) -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except (AttributeError, OSError):
            pass


def _pause_if_frozen() -> None:
    """Keep the window open after an error, so the message can be read."""
    if getattr(sys, "frozen", False):
        try:
            input("\n  Press Enter to close this window.")
        except (EOFError, KeyboardInterrupt):
            pass


def main() -> int:
    _set_title("ClaudeX Studio")
    try:
        _prepare_home()
    except OSError as exc:
        print(f"  XX could not create {PROJECT_ROOT} - {exc}", file=sys.stderr)
        print("     set CLAUDEX_HOME to a folder you can write to, then start again.", file=sys.stderr)
        _pause_if_frozen()
        return 2

    print(f"  home     {PROJECT_ROOT}")
    print("           runs are saved here; put a .env with API keys here to use --via api")
    print("  close this window to stop ClaudeX Studio.")

    from .__main__ import main as studio_main

    # Extra arguments pass through, e.g. ClaudeX-Studio.exe --no-browser
    code = studio_main(["--port", str(_free_port()), *sys.argv[1:]])
    if code:
        _pause_if_frozen()
    return code


if __name__ == "__main__":
    sys.exit(main())

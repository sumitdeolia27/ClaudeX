"""Start ClaudeX Studio:  python -m claudex_web   (or  python -m claudex web)."""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser

from claudex.config import load_dotenv

from . import __version__
from .server import LOOPBACK, make_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="claudex-web",
        description="ClaudeX Studio - the web edition. Same engine as the CLI.",
    )
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to bind (default 127.0.0.1 - this machine only)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true",
                        help="do not open a browser tab")
    parser.add_argument("--verbose", action="store_true", help="log every request")
    args = parser.parse_args(argv)

    load_dotenv()
    if args.host not in LOOPBACK:
        print("  !! Binding to a non-loopback address. Anyone who can reach it can "
              "start model runs on your keys and subscriptions.", flush=True)
    try:
        httpd, app = make_server(args.host, args.port, verbose=args.verbose)
    except OSError as exc:
        print(f"  XX could not bind {args.host}:{args.port} - {exc}", file=sys.stderr)
        print("     try another port:  python -m claudex_web --port 8766", file=sys.stderr)
        return 2

    shown = "localhost" if args.host in {"127.0.0.1", "::1"} else args.host
    url = f"http://{shown}:{app.port}/"
    print(f"\nClaudeX Studio {__version__}  -  web edition", flush=True)
    print(f"  serving  {url}", flush=True)
    print(f"  runs     {app.settings.runs_dir}", flush=True)
    print("  stop     Ctrl+C\n", flush=True)
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  stopped.", flush=True)
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

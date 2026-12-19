"""HTTP server for ClaudeX Studio. Standard library only.

Routes
  GET  /                                    the single-page app
  GET  /static/...                          app assets
  GET  /api/health                          version and edition info
  GET  /api/setup                           which transports are ready
  POST /api/setup/probe                     run each CLI's version check
  GET  /api/models                          model registry and routing
  GET  /api/phases                          the phase catalog
  GET  /api/runs                            run gallery
  POST /api/runs                            create a run (claudex init)
  GET  /api/runs/<slug>                     full run detail
  GET  /api/runs/<slug>/phases/<id>         one section, rendered, with its debate
  GET  /api/runs/<slug>/docs/<name>         blueprint / open questions, rendered
  GET  /api/runs/<slug>/raw/<name>          the same files, raw, as downloads
  GET  /api/runs/<slug>/product             product file tree
  GET  /api/runs/<slug>/product/file?path=  one product file
  GET  /api/runs/<slug>/jobs                live and past jobs for the run
  POST /api/runs/<slug>/jobs                start run | build | make | pipeline
  GET  /api/jobs/<id>                       job status and log
  GET  /api/jobs/<id>/events                Server-Sent Events stream of the log
  POST /api/jobs/<id>/cancel                cooperative cancel
  GET  /runs/<slug>/report.html             the CLI's report, sandboxed

Safety. The server binds to 127.0.0.1 by default. Requests must carry a Host
header naming the address it is bound to (blocks DNS rebinding), and every
state-changing request must send `X-ClaudeX-Client` (a header a cross-site
form or image cannot add without a CORS preflight, which is never granted).
"""

from __future__ import annotations

import json
import mimetypes
import re
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from claudex import __version__ as core_version
from claudex.config import ModelRegistry, Settings
from claudex.providers import ProviderPool
from claudex.state import Run

from . import __version__, views
from .jobs import JobError, JobManager

# Windows registries often lack these; fonts must not go out as octet-stream.
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/svg+xml", ".svg")

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY = 64 * 1024
SSE_HEARTBEAT = 15.0
CLIENT_HEADER = "X-ClaudeX-Client"

APP_CSP = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; frame-src 'self'; font-src 'self' data:; "
    "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# The CLI's report is self-contained (inline CSS and JS, no network). Serve it
# in an opaque-origin sandbox so nothing in it can reach this server's API.
REPORT_CSP = (
    "sandbox allow-scripts allow-popups; default-src 'none'; "
    "style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; "
    "frame-ancestors 'self'"
)
LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]"}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------- app ----


class StudioApp:
    """Everything the handler needs, created once per server."""

    def __init__(self, settings: Settings | None = None, host: str = "127.0.0.1",
                 port: int = 8765):
        self.settings = settings or Settings()
        self.settings.runs_dir.mkdir(parents=True, exist_ok=True)
        self.jobs = JobManager(self.settings)
        self.host, self.port = host, port
        self.started = time.time()

    def allowed_hosts(self) -> set[str]:
        names = set(LOOPBACK) if self.host in LOOPBACK | {"0.0.0.0", "::"} else set()
        names.add(self.host)
        return {f"{n}:{self.port}" for n in names} | (
            # Browsers omit the port only for 80/443.
            names if self.port in (80, 443) else set()
        )


# ------------------------------------------------------------- routing ----


ROUTES: list[tuple[str, re.Pattern, str]] = []


def route(method: str, pattern: str):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn.__name__))
        return fn
    return deco


class Handler(BaseHTTPRequestHandler):
    server_version = f"ClaudeXStudio/{__version__}"
    protocol_version = "HTTP/1.1"
    app: StudioApp  # injected by make_server()

    # -- plumbing ---------------------------------------------------------

    def log_message(self, fmt, *args):  # quiet by default; errors still print
        if getattr(self.app, "verbose", False):
            super().log_message(fmt, *args)

    def _headers(self, status: int, ctype: str, length: int | None = None,
                 extra: dict | None = None, csp: str = APP_CSP) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", csp)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def send_json(self, data, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self._headers(status, "application/json; charset=utf-8", len(body))
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_bytes(self, body: bytes, ctype: str, status: int = 200,
                   extra: dict | None = None, csp: str = APP_CSP) -> None:
        self._headers(status, ctype, len(body), extra, csp)
        if self.command != "HEAD":
            self.wfile.write(body)

    def _drain_body(self) -> None:
        """Read the body before anything can reject the request.

        Answering without reading it leaves bytes in the socket; the next
        keep-alive parse fails and Windows resets the connection, so the
        client sees an abort instead of the error it was sent.
        """
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        self._body_too_large = length > MAX_BODY
        if self._body_too_large:
            self.close_connection = True
            self._body = b""
            return
        self._body = self.rfile.read(length) if length > 0 else b""

    def read_json(self) -> dict:
        if self._body_too_large:
            raise ApiError(413, "request body too large")
        raw = self._body
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "body must be JSON")
        if not isinstance(data, dict):
            raise ApiError(400, "body must be a JSON object")
        return data

    def _guard(self) -> None:
        host = (self.headers.get("Host") or "").lower()
        if host not in self.app.allowed_hosts():
            raise ApiError(421, "unexpected Host header")
        if self.command not in {"GET", "HEAD"}:
            if self.headers.get(CLIENT_HEADER) != "studio":
                raise ApiError(403, f"missing {CLIENT_HEADER} header")
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc.lower() != host:
                raise ApiError(403, "cross-origin request refused")

    def _dispatch(self) -> None:
        parts = urlsplit(self.path)
        self.query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
        try:
            self._drain_body()
            self._guard()
            path = parts.path
            if self.command in {"GET", "HEAD"} and not path.startswith("/api/") \
                    and not path.startswith("/runs/"):
                return self.serve_static(path)
            for method, pattern, name in ROUTES:
                if method != self.command and not (method == "GET" and self.command == "HEAD"):
                    continue
                match = pattern.match(path)
                if match:
                    return getattr(self, name)(*match.groups())
            raise ApiError(404, "no such endpoint")
        except ApiError as exc:
            self.send_json({"error": str(exc)}, exc.status)
        except views.NotFound as exc:
            self.send_json({"error": str(exc)}, 404)
        except views.BadRequest as exc:
            self.send_json({"error": str(exc)}, 400)
        except JobError as exc:
            self.send_json({"error": str(exc)}, exc.status)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as exc:  # a bug: answer with JSON, keep serving
            self.log_error("unhandled %s: %s", type(exc).__name__, exc)
            try:
                self.send_json({"error": f"server error: {type(exc).__name__}: {exc}"}, 500)
            except OSError:
                pass

    do_GET = do_HEAD = do_POST = _dispatch

    # -- static -----------------------------------------------------------

    def serve_static(self, path: str) -> None:
        rel = path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        else:
            rel = "index.html"  # client-side routes all land on the app shell
        target = (STATIC_DIR / rel).resolve()
        if not target.is_relative_to(STATIC_DIR) or not target.is_file():
            raise ApiError(404, "not found")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in {"application/javascript"}:
            ctype += "; charset=utf-8"
        if target.suffix == ".js":
            ctype = "text/javascript; charset=utf-8"
        self.send_bytes(target.read_bytes(), ctype)

    # -- system -----------------------------------------------------------

    @route("GET", r"/api/health")
    def api_health(self):
        self.send_json({
            "ok": True, "edition": "web", "studio_version": __version__,
            "core_version": core_version,
            "uptime": round(time.time() - self.app.started, 1),
            "cli_hint": "python -m claudex --help",
        })

    @route("GET", r"/api/setup")
    def api_setup(self):
        self.send_json(views.setup_status(self.app.settings))

    @route("POST", r"/api/setup/probe")
    def api_probe(self):
        settings = self.app.settings
        registry = ModelRegistry.load(settings, transport="cli")
        pool = ProviderPool(registry, settings, offline=False, console=None)
        out = {}
        for vendor in registry.vendors:
            if not registry.cli_available(vendor):
                out[vendor] = {"ok": False, "detail": "not on PATH"}
                continue
            try:
                out[vendor] = {"ok": True, "detail": str(pool.get(vendor).check())[:200]}
            except Exception as exc:  # report, never crash the server
                out[vendor] = {"ok": False, "detail": str(exc)[:200]}
        self.send_json({"probe": out})

    @route("GET", r"/api/models")
    def api_models(self):
        self.send_json(views.models_view(self.app.settings))

    @route("GET", r"/api/phases")
    def api_phases(self):
        self.send_json({"phases": views.phase_catalog(self.app.settings)})

    # -- runs -------------------------------------------------------------

    @route("GET", r"/api/runs")
    def api_runs(self):
        runs = views.list_runs(self.app.settings)
        for card in runs:
            job = self.app.jobs.active_for(card["slug"])
            card["active_job"] = job.summary() if job else None
        self.send_json({"runs": runs})

    @route("POST", r"/api/runs")
    def api_create_run(self):
        body = self.read_json()
        idea = " ".join(str(body.get("idea") or "").split())
        if len(idea) < 8:
            raise ApiError(400, "describe the project in at least a few words")
        if len(idea) > 2000:
            raise ApiError(400, "keep the idea under 2000 characters")
        name = " ".join(str(body.get("name") or "").split())[:80] or " ".join(idea.split()[:7])
        constraints = " ".join(str(body.get("constraints") or "").split())[:2000]
        try:
            run = Run.create(self.app.settings, name=name, brief=idea,
                             constraints=constraints)
        except SystemExit as exc:  # same-name run with a different brief
            raise ApiError(409, str(exc))
        job = None
        if body.get("start"):
            job = self.app.jobs.start(run.slug, str(body.get("action") or "run"),
                                      body.get("options") or {})
        self.send_json({"slug": run.slug, "job": job.summary() if job else None}, 201)

    @route("GET", r"/api/runs/([a-z0-9-]+)")
    def api_run(self, slug):
        data = views.run_detail(self.app.settings, slug)
        job = self.app.jobs.active_for(slug)
        data["active_job"] = job.summary() if job else None
        self.send_json(data)

    @route("GET", r"/api/runs/([a-z0-9-]+)/phases/(\d+)")
    def api_phase(self, slug, pid):
        self.send_json(views.phase_detail(self.app.settings, slug, int(pid)))

    @route("GET", r"/api/runs/([a-z0-9-]+)/docs/([a-z.-]+)")
    def api_doc(self, slug, name):
        self.send_json(views.document(self.app.settings, slug, name))

    @route("GET", r"/api/runs/([a-z0-9-]+)/raw/([a-z.-]+)")
    def api_raw(self, slug, name):
        path = views.raw_document_path(self.app.settings, slug, name)
        ctype = "application/json" if name.endswith(".json") else "text/markdown"
        self.send_bytes(path.read_bytes(), f"{ctype}; charset=utf-8", extra={
            "Content-Disposition": f'attachment; filename="{slug}-{name}"',
        })

    @route("GET", r"/api/runs/([a-z0-9-]+)/product")
    def api_product(self, slug):
        self.send_json(views.product_tree(self.app.settings, slug))

    @route("GET", r"/api/runs/([a-z0-9-]+)/product/file")
    def api_product_file(self, slug):
        self.send_json(views.product_file(self.app.settings, slug,
                                          self.query.get("path", "")))

    @route("GET", r"/runs/([a-z0-9-]+)/report\.html")
    def report(self, slug):
        path = views.report_path(self.app.settings, slug)
        self.send_bytes(path.read_bytes(), "text/html; charset=utf-8", csp=REPORT_CSP)

    # -- jobs -------------------------------------------------------------

    @route("GET", r"/api/runs/([a-z0-9-]+)/jobs")
    def api_run_jobs(self, slug):
        views.load_run(self.app.settings, slug)
        self.send_json({"jobs": self.app.jobs.list(slug)})

    @route("POST", r"/api/runs/([a-z0-9-]+)/jobs")
    def api_start_job(self, slug):
        views.load_run(self.app.settings, slug)
        body = self.read_json()
        job = self.app.jobs.start(slug, str(body.get("action") or ""),
                                  body.get("options") or {})
        self.send_json({"job": job.summary()}, 202)

    def _job(self, job_id: str):
        job = self.app.jobs.get(job_id)
        if job is None:
            raise ApiError(404, "no such job (jobs live in memory until restart)")
        return job

    @route("GET", r"/api/jobs/([a-f0-9]+)")
    def api_job(self, job_id):
        self.send_json({"job": self._job(job_id).summary(with_events=True, tail=1500)})

    @route("POST", r"/api/jobs/([a-f0-9]+)/cancel")
    def api_cancel(self, job_id):
        self.send_json({"job": self.app.jobs.cancel(job_id).summary()})

    @route("GET", r"/api/jobs/([a-f0-9]+)/events")
    def api_events(self, job_id):
        job = self._job(job_id)
        try:
            since = int(self.headers.get("Last-Event-ID") or self.query.get("since") or 0)
        except ValueError:
            since = 0
        self._headers(200, "text/event-stream; charset=utf-8",
                      extra={"Connection": "keep-alive", "X-Accel-Buffering": "no"})
        self.close_connection = True

        def send(event: str, data, event_id: int | None = None) -> None:
            chunk = ""
            if event_id is not None:
                chunk += f"id: {event_id}\n"
            chunk += f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
            self.wfile.write(chunk.encode("utf-8"))
            self.wfile.flush()

        send("job", job.summary())
        while True:
            batch = job.wait(since, SSE_HEARTBEAT)
            for event in batch:
                send("log", event, event["seq"])
                since = event["seq"]
            if job.done and not job.events_after(since):
                send("end", job.summary())
                return
            if not batch:
                self.wfile.write(b": ping\n\n")
                self.wfile.flush()


# -------------------------------------------------------------- server ----


def make_server(host: str = "127.0.0.1", port: int = 8765,
                settings: Settings | None = None, verbose: bool = False):
    app = StudioApp(settings, host, port)
    app.verbose = verbose
    handler = type("StudioHandler", (Handler,), {"app": app})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    # Port 0 asks the OS for a free port; keep the Host check in step with it.
    app.port = httpd.server_address[1]
    return httpd, app

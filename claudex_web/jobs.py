"""Background jobs: a `claudex` command running in a thread, streamed as events.

A job never re-implements the pipeline. It builds the same argv a person would
type, parses it with `claudex.cli.build_parser()`, and calls the matching
function in `claudex.cli.COMMANDS`. The only difference from the terminal is
the console: `EventConsole` records every line as a structured event that the
browser receives over Server-Sent Events.

Cancelling is cooperative. The next time the engine writes a line, the console
raises `JobCancelled` (a KeyboardInterrupt), which the CLI already treats as
"stop now, finished phases are saved". A model call already in flight finishes
first.
"""

from __future__ import annotations

import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field

from claudex.util import Console, now_iso, read_json, write_json

ACTIONS = ("run", "build", "make", "pipeline")
MAX_EVENTS = 6000          # per job, oldest dropped first
MAX_PARALLEL_JOBS = 3      # across all runs; one job per run at a time
HISTORY_KEEP = 25          # finished jobs remembered per run
HISTORY_TAIL = 400         # log lines kept per finished job


class JobCancelled(KeyboardInterrupt):
    """Raised from inside the engine's console when the user cancels."""


class JobError(Exception):
    """A request the job manager refuses (bad options, run already busy)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------- console ----


class EventConsole(Console):
    """A claudex Console that records lines as events instead of printing."""

    def __init__(self, job: "Job"):
        super().__init__(quiet=False, color=False)
        self.job = job

    def _emit(self, kind: str, text: str) -> None:
        if self.job.cancel_requested:
            raise JobCancelled()
        self.job.push(kind, str(text))

    # Every method is overridden on its own: the base class routes step/ok/dim
    # through say() with terminal prefixes, and the browser wants the kind.
    def say(self, text: str = "") -> None:
        self._emit("say", text)

    def step(self, text: str) -> None:
        self._emit("step", text)

    def head(self, text: str) -> None:
        self._emit("head", text)

    def ok(self, text: str) -> None:
        self._emit("ok", text)

    def warn(self, text: str) -> None:
        self._emit("warn", text)

    def err(self, text: str) -> None:
        self._emit("err", text)

    def dim(self, text: str) -> None:
        self._emit("dim", text)


# ----------------------------------------------------------------- job ----


@dataclass
class Job:
    id: str
    slug: str
    action: str
    options: dict
    steps: list[list[str]]
    status: str = "queued"          # queued|running|succeeded|failed|cancelled
    created: str = field(default_factory=now_iso)
    started: str = ""
    finished: str = ""
    exit_code: int | None = None
    error: str = ""
    cancel_requested: bool = False
    events: list[dict] = field(default_factory=list)
    _seq: int = 0
    _cond: threading.Condition = field(default_factory=threading.Condition, repr=False)

    # -- events -----------------------------------------------------------

    def push(self, kind: str, text: str) -> None:
        with self._cond:
            self._seq += 1
            self.events.append({"seq": self._seq, "t": time.time(),
                                "kind": kind, "text": text})
            if len(self.events) > MAX_EVENTS:
                del self.events[: len(self.events) - MAX_EVENTS]
            self._cond.notify_all()

    def events_after(self, seq: int) -> list[dict]:
        with self._cond:
            return [e for e in self.events if e["seq"] > seq]

    def wait(self, seq: int, timeout: float) -> list[dict]:
        """Block until there is an event after `seq`, the job ends, or timeout."""
        with self._cond:
            if not self._has_after(seq) and not self.done:
                self._cond.wait(timeout)
            return [e for e in self.events if e["seq"] > seq]

    def _has_after(self, seq: int) -> bool:
        return bool(self.events) and self.events[-1]["seq"] > seq

    def wake(self) -> None:
        with self._cond:
            self._cond.notify_all()

    # -- state ------------------------------------------------------------

    @property
    def done(self) -> bool:
        return self.status in {"succeeded", "failed", "cancelled"}

    @property
    def last_seq(self) -> int:
        return self._seq

    def summary(self, with_events: bool = False, tail: int = 0) -> dict:
        data = {
            "id": self.id, "slug": self.slug, "action": self.action,
            "options": self.options, "status": self.status,
            "created": self.created, "started": self.started,
            "finished": self.finished, "exit_code": self.exit_code,
            "error": self.error, "cancel_requested": self.cancel_requested,
            "last_seq": self._seq,
            "commands": ["claudex " + " ".join(step) for step in self.steps],
        }
        if with_events:
            events = self.events_after(0)
            data["events"] = events[-tail:] if tail else events
        return data


# ------------------------------------------------------------- options ----


def _flag(value) -> bool:
    return value is True or str(value).lower() in {"1", "true", "yes", "on"}


def _choice(options: dict, key: str, allowed: tuple, default: str) -> str:
    value = str(options.get(key) or default).strip().lower()
    if value not in allowed:
        raise JobError(f"{key} must be one of: {', '.join(allowed)}")
    return value


def _number(options: dict, key: str, default, lo, hi, cast=int):
    raw = options.get(key, default)
    try:
        value = cast(raw)
    except (TypeError, ValueError):
        raise JobError(f"{key} must be a number")
    if not lo <= value <= hi:
        raise JobError(f"{key} must be between {lo} and {hi}")
    return value


def build_steps(slug: str, action: str, options: dict) -> tuple[list[list[str]], dict]:
    """Translate browser options into the argv a person would type.

    Returns the argv list(s) and the normalised options. Deliberately absent:
    `--verify-command` (runs a program) and `--project-dir` (lets the agents
    read an arbitrary folder). Those stay CLI-only, typed by a person.
    """
    if action not in ACTIONS:
        raise JobError(f"action must be one of: {', '.join(ACTIONS)}")
    via = _choice(options, "via", ("auto", "cli", "api", "offline"), "auto")
    offline = via == "offline" or _flag(options.get("offline"))
    if via == "offline":
        via = "auto"
    quality = _choice(options, "quality", ("economy", "max"), "economy")
    lead = _choice(options, "lead", ("alternate", "claude", "gpt"), "alternate")
    rounds = _number(options, "rounds", 2, 1, 4)
    accept = _number(options, "accept_score", 80, 50, 100, float)
    phases = str(options.get("phases") or "all").strip().replace(" ", "")
    if phases != "all" and not all(c.isdigit() or c in ",-" for c in phases):
        raise JobError("phases must look like 1-9,12,20 or 'all'")
    solo = _choice(options, "solo", ("", "claude", "gpt"), "")
    force = _flag(options.get("force"))
    dual_judge = options.get("dual_judge", True) is not False
    summary = options.get("summary", True) is not False

    common = ["--via", via] + (["--offline"] if offline else [])

    run_argv = ["run", "--run", slug, "--yes", *common,
                "--rounds", str(rounds), "--quality", quality,
                "--accept-score", f"{accept:g}", "--phases", phases,
                "--lead", lead]
    if force:
        run_argv.append("--force")
    if not dual_judge:
        run_argv.append("--no-dual-judge")

    make_argv = ["make", "--run", slug, "--yes", *common, "--quality", quality,
                 "--lead", lead]
    if solo:
        make_argv += ["--solo", solo]

    build_argv = ["build", "--run", slug, *common]
    if not summary:
        build_argv.append("--no-summary")

    steps = {
        "run": [run_argv],
        "build": [build_argv],
        "make": [make_argv],
        "pipeline": [run_argv, make_argv],
    }[action]
    normalised = {
        "via": "offline" if offline else via, "quality": quality, "lead": lead,
        "rounds": rounds, "accept_score": accept, "phases": phases,
        "solo": solo, "force": force, "dual_judge": dual_judge, "summary": summary,
    }
    return steps, normalised


# ------------------------------------------------------------- manager ----


class JobManager:
    """Owns every job. One running job per run; a few runs in parallel."""

    def __init__(self, settings):
        self.settings = settings
        self.jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    # -- queries ----------------------------------------------------------

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def active_for(self, slug: str) -> Job | None:
        for job in self.jobs.values():
            if job.slug == slug and not job.done:
                return job
        return None

    def list(self, slug: str | None = None) -> list[dict]:
        live = [j.summary() for j in self.jobs.values() if slug in (None, j.slug)]
        if slug:
            seen = {j["id"] for j in live}
            live += [h for h in self.history(slug) if h["id"] not in seen]
        return sorted(live, key=lambda j: j["created"], reverse=True)

    def history(self, slug: str) -> list[dict]:
        data = read_json(self._history_path(slug), []) or []
        return data if isinstance(data, list) else []

    # -- lifecycle --------------------------------------------------------

    def start(self, slug: str, action: str, options: dict | None = None) -> Job:
        steps, normalised = build_steps(slug, action, options or {})
        with self._lock:
            if self.active_for(slug):
                raise JobError(f"run '{slug}' already has a job running", 409)
            running = sum(1 for j in self.jobs.values() if not j.done)
            if running >= MAX_PARALLEL_JOBS:
                raise JobError(
                    f"{running} jobs are already running - wait for one to finish",
                    429,
                )
            job = Job(id=uuid.uuid4().hex[:12], slug=slug, action=action,
                      options=normalised, steps=steps)
            self.jobs[job.id] = job
        thread = threading.Thread(target=self._execute, args=(job,),
                                  name=f"claudex-job-{job.id}", daemon=True)
        thread.start()
        return job

    def cancel(self, job_id: str) -> Job:
        job = self.jobs.get(job_id)
        if job is None:
            raise JobError("no such job", 404)
        if not job.done:
            job.cancel_requested = True
            job.push("warn", "Cancel requested - stopping after the current model call.")
        return job

    # -- execution --------------------------------------------------------

    def _execute(self, job: Job) -> None:
        from claudex import cli  # imported late: tests patch it freely

        job.status, job.started = "running", now_iso()
        console = EventConsole(job)
        try:
            for argv in job.steps:
                job.push("cmd", "claudex " + " ".join(argv))
                args = cli.build_parser().parse_args(argv)
                code = cli.COMMANDS[args.command](args, self.settings, console)
                job.exit_code = int(code or 0)
                if job.exit_code:
                    break
            if job.cancel_requested and job.exit_code == 130:
                job.status = "cancelled"
            elif job.exit_code == 3:
                job.status = "failed"
                job.error = "stopped early (quota) - finished phases are saved"
            else:
                job.status = "succeeded" if job.exit_code == 0 else "failed"
                if job.exit_code:
                    job.error = f"command exited with code {job.exit_code}"
        except KeyboardInterrupt:
            job.status, job.exit_code = "cancelled", 130
        except SystemExit as exc:
            # The engine raises SystemExit("message") for user-facing errors.
            message = exc.code if isinstance(exc.code, str) else f"exit {exc.code}"
            job.status, job.error = "failed", str(message)
            job.exit_code = exc.code if isinstance(exc.code, int) else 2
            self._safe_push(job, "err", job.error)
        except Exception as exc:  # anything else is a bug worth showing
            job.status, job.exit_code = "failed", 1
            job.error = f"{type(exc).__name__}: {exc}"
            self._safe_push(job, "err", job.error)
            tail = traceback.format_exc().strip().splitlines()[-6:]
            for line in tail:
                self._safe_push(job, "dim", line)
        finally:
            job.finished = now_iso()
            self._safe_push(job, "end", job.status)
            self._remember(job)
            job.wake()

    @staticmethod
    def _safe_push(job: Job, kind: str, text: str) -> None:
        # push() directly: EventConsole would raise again on a cancelled job.
        job.push(kind, text)

    def _history_path(self, slug: str):
        return self.settings.runs_dir / slug / "web-jobs.json"

    def _remember(self, job: Job) -> None:
        """Keep a short record of finished jobs next to the run's state."""
        path = self._history_path(job.slug)
        if not path.parent.is_dir():
            return
        try:
            entries = self.history(job.slug)
            entries = [e for e in entries if e.get("id") != job.id]
            entries.insert(0, job.summary(with_events=True, tail=HISTORY_TAIL))
            write_json(path, entries[:HISTORY_KEEP])
        except (OSError, SystemExit):
            pass

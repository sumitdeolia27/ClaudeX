"""The web edition: same engine as the CLI, reached over HTTP.

These tests start a real server on a free port against a temporary runs
folder, drive it with urllib, and run the offline mock end to end. No model is
called and nothing outside the temp folder is written.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from claudex.config import Settings  # noqa: E402
from claudex_web.jobs import EventConsole, Job, JobError, build_steps  # noqa: E402
from claudex_web.server import make_server  # noqa: E402


class TestBuildSteps(unittest.TestCase):
    def test_run_maps_to_cli_flags(self):
        steps, opts = build_steps("demo", "run", {"via": "offline", "rounds": 1,
                                                  "quality": "max", "force": True})
        self.assertEqual(len(steps), 1)
        argv = steps[0]
        self.assertEqual(argv[:3], ["run", "--run", "demo"])
        for flag in ("--yes", "--offline", "--force"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--rounds") + 1], "1")
        self.assertEqual(argv[argv.index("--quality") + 1], "max")
        self.assertEqual(opts["via"], "offline")

    def test_pipeline_is_run_then_make(self):
        steps, _ = build_steps("demo", "pipeline", {})
        self.assertEqual([s[0] for s in steps], ["run", "make"])

    def test_every_step_parses_with_the_cli_parser(self):
        from claudex.cli import build_parser
        parser = build_parser()
        for action in ("run", "build", "make", "pipeline"):
            for argv in build_steps("demo", action, {"solo": "claude", "summary": False})[0]:
                parser.parse_args(argv)  # raises SystemExit on a bad flag

    def test_dangerous_options_are_not_reachable(self):
        steps, _ = build_steps("demo", "make", {"verify_command": "rm -rf /",
                                                "project_dir": "C:/"})
        flat = " ".join(steps[0])
        self.assertNotIn("--verify-command", flat)
        self.assertNotIn("--project-dir", flat)

    def test_bad_options_are_refused(self):
        for options in ({"via": "ssh"}, {"rounds": 9}, {"phases": "1;rm"},
                        {"quality": "ultra"}, {"rounds": "x"}):
            with self.assertRaises(JobError):
                build_steps("demo", "run", options)
        with self.assertRaises(JobError):
            build_steps("demo", "delete", {})


class TestEventConsole(unittest.TestCase):
    def test_lines_become_typed_events(self):
        job = Job(id="j", slug="s", action="run", options={}, steps=[])
        console = EventConsole(job)
        console.head("Phase 1: X")
        console.step("round 1/2")
        console.ok("done")
        self.assertEqual([e["kind"] for e in job.events], ["head", "step", "ok"])
        self.assertEqual(job.events[0]["text"], "Phase 1: X")

    def test_cancel_raises_keyboard_interrupt(self):
        job = Job(id="j", slug="s", action="run", options={}, steps=[])
        job.cancel_requested = True
        with self.assertRaises(KeyboardInterrupt):
            EventConsole(job).say("next line")


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="claudex-web-"))
        settings = Settings()
        settings.runs_dir = cls.tmp / "runs"
        settings.cache_dir = cls.tmp / "cache"
        cls.httpd, cls.app = make_server("127.0.0.1", 0, settings=settings)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.app.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, method, path, body=None, headers=None):
        merged = {"X-ClaudeX-Client": "studio", "Content-Type": "application/json"}
        merged.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.base + path, data=data, method=method, headers=merged)
        try:
            with urlopen(req, timeout=30) as res:
                raw = res.read()
                return res.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
        except HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def wait_job(self, job_id, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            _, data = self.call("GET", f"/api/jobs/{job_id}")
            if data["job"]["status"] not in {"queued", "running"}:
                return data["job"]
            time.sleep(0.25)
        self.fail("job did not finish")

    # -- shell and safety -------------------------------------------------

    def test_app_shell_and_assets(self):
        status, body = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"ClaudeX Studio", body)
        status, body = self.call("GET", "/static/js/app.js")
        self.assertEqual(status, 200)

    def test_health(self):
        status, data = self.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["edition"], "web")

    def test_setup_never_returns_key_values(self):
        status, data = self.call("GET", "/api/setup")
        self.assertEqual(status, 200)
        for vendor in data["vendors"].values():
            self.assertIsInstance(vendor["api_key"], bool)

    def test_foreign_host_header_is_refused(self):
        status, _ = self.call("GET", "/api/health", headers={"Host": "attacker.example"})
        self.assertEqual(status, 421)

    def test_write_without_client_header_is_refused(self):
        status, _ = self.call("POST", "/api/runs", {"idea": "a long enough idea here"},
                              headers={"X-ClaudeX-Client": ""})
        self.assertEqual(status, 403)

    def test_cross_origin_write_is_refused(self):
        status, _ = self.call("POST", "/api/runs", {"idea": "a long enough idea here"},
                              headers={"Origin": "http://attacker.example"})
        self.assertEqual(status, 403)

    def test_static_traversal_is_refused(self):
        status, _ = self.call("GET", "/static/../server.py")
        self.assertEqual(status, 404)

    def test_bad_slug_and_unknown_run(self):
        self.assertEqual(self.call("GET", "/api/runs/nope-not-here")[0], 404)
        self.assertEqual(self.call("GET", "/api/runs/..%2F..")[0], 404)

    def test_short_idea_is_refused(self):
        status, data = self.call("POST", "/api/runs", {"idea": "tiny"})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    # -- the whole flow, offline -----------------------------------------

    def test_offline_pipeline_end_to_end(self):
        status, created = self.call("POST", "/api/runs", {
            "idea": "a command line tool that renames photos by the date they were taken",
            "name": "photo renamer web test",
            "start": True, "action": "pipeline",
            "options": {"via": "offline", "rounds": 2},
        })
        self.assertEqual(status, 201)
        slug = created["slug"]
        job = self.wait_job(created["job"]["id"])
        self.assertEqual(job["status"], "succeeded", job["error"])
        kinds = {e["kind"] for e in job["events"]}
        self.assertTrue({"cmd", "head", "step", "end"} <= kinds)

        status, data = self.call("GET", f"/api/runs/{slug}")
        self.assertEqual(status, 200)
        self.assertEqual(data["phases_done"], data["phases_total"])
        self.assertEqual(data["product"]["status"], "complete")
        self.assertTrue(data["offline"])
        self.assertTrue(data["files"]["blueprint.md"])

        pid = data["phases"][0]["id"]
        status, phase = self.call("GET", f"/api/runs/{slug}/phases/{pid}")
        self.assertEqual(status, 200)
        self.assertTrue(phase["html"])
        self.assertTrue(phase["rounds"])

        status, doc = self.call("GET", f"/api/runs/{slug}/docs/blueprint.md")
        self.assertEqual(status, 200)
        self.assertTrue(doc["toc"])

        status, tree = self.call("GET", f"/api/runs/{slug}/product")
        self.assertEqual(status, 200)
        self.assertTrue(tree["files"])
        first = tree["files"][0]["path"]
        status, file = self.call("GET", f"/api/runs/{slug}/product/file?path={first}")
        self.assertEqual(status, 200)
        self.assertFalse(file["binary"])

        # Product file reads stay inside the product workspace.
        status, _ = self.call("GET", f"/api/runs/{slug}/product/file?path=../state.json")
        self.assertEqual(status, 404)

        # The report is served sandboxed, away from the API's origin.
        with urlopen(self.base + f"/runs/{slug}/report.html", timeout=10) as res:
            self.assertIn("sandbox", res.headers["Content-Security-Policy"])

        # The run shows up in the gallery and its job is remembered on disk.
        _, runs = self.call("GET", "/api/runs")
        self.assertIn(slug, [r["slug"] for r in runs["runs"]])
        _, jobs = self.call("GET", f"/api/runs/{slug}/jobs")
        self.assertTrue(jobs["jobs"])
        self.assertTrue((self.app.settings.runs_dir / slug / "web-jobs.json").exists())

    def test_sse_stream_replays_and_ends(self):
        status, created = self.call("POST", "/api/runs", {
            "idea": "an offline flashcard app for learning kanji on the train",
            "name": "sse stream web test",
            "start": True, "action": "build", "options": {"via": "offline"},
        })
        self.assertEqual(status, 201)
        job_id = created["job"]["id"]
        self.wait_job(job_id)
        req = Request(self.base + f"/api/jobs/{job_id}/events")
        with urlopen(req, timeout=30) as res:
            self.assertEqual(res.headers["Content-Type"].split(";")[0], "text/event-stream")
            text = res.read().decode("utf-8")
        self.assertIn("event: job", text)
        self.assertIn("event: log", text)
        self.assertTrue(text.rstrip().split("\n\n")[-1].startswith("event: end"))

    def test_one_job_per_run(self):
        status, created = self.call("POST", "/api/runs", {
            "idea": "a tiny static site generator for a personal blog",
            "name": "busy run web test",
        })
        slug = created["slug"]
        gate = threading.Event()
        from claudex import cli
        original = cli.COMMANDS["build"]
        cli.COMMANDS["build"] = lambda *a, **k: gate.wait(10) and 0
        try:
            status, first = self.call("POST", f"/api/runs/{slug}/jobs",
                                      {"action": "build", "options": {"via": "offline"}})
            self.assertEqual(status, 202)
            status, _ = self.call("POST", f"/api/runs/{slug}/jobs",
                                  {"action": "build", "options": {"via": "offline"}})
            self.assertEqual(status, 409)
        finally:
            gate.set()
            cli.COMMANDS["build"] = original
        self.wait_job(first["job"]["id"])


if __name__ == "__main__":
    unittest.main()

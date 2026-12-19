"""Read-only JSON views over runs, phases, the registry and product files.

Nothing here calls a model or writes to a run. Every path that comes from a
request is validated before it touches the filesystem: run slugs against a
strict pattern, product paths against the product workspace.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from claudex import markdown, profiler
from claudex.config import ModelRegistry
from claudex.phases import load_phases
from claudex.state import Run
from claudex.util import mean_score, read_json

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv",
             "venv", ".next", ".cache", "coverage"}
TEXT_LIMIT = 200_000        # bytes of a product file sent to the browser
TREE_LIMIT = 600            # product files listed
CRITIQUE_LIMIT = 24_000     # characters of a critique rendered per round
_HEADER_COMMENT = re.compile(r"^\s*<!--.*?-->\s*", re.S)


class NotFound(Exception):
    pass


class BadRequest(Exception):
    pass


# ---------------------------------------------------------------- runs ----


def valid_slug(slug: str) -> str:
    if not SLUG_RE.match(slug or ""):
        raise BadRequest("invalid run slug")
    return slug


def load_run(settings, slug: str) -> Run:
    valid_slug(slug)
    if not (settings.runs_dir / slug / "state.json").exists():
        raise NotFound(f"no run named '{slug}'")
    for attempt in range(10):
        try:
            return Run.load(settings, slug)
        except SystemExit as exc:
            raise NotFound(str(exc))
        except PermissionError:
            # The engine is replacing state.json this instant (Windows).
            if attempt == 9:
                raise
            time.sleep(0.03 * (attempt + 1))
    raise NotFound(f"no run named '{slug}'")


def _phase_meta(run: Run, pid: int) -> dict:
    # Read without run.phase(), which inserts an empty dict as a side effect.
    return (run.data.get("phases") or {}).get(str(pid)) or {}


def tailored_phases(settings, run: Run) -> list[dict]:
    return profiler.apply_plan(load_phases(settings), run.data.get("plan"))


def _is_offline(run: Run) -> bool:
    ledger = run.data.get("ledger") or []
    return bool(ledger) and all(e.get("offline") for e in ledger)


def _product_summary(run: Run) -> dict:
    product = run.data.get("product") or {}
    plan = product.get("plan") or []
    tasks = product.get("tasks") or {}
    return {
        "status": product.get("status") or ("none" if not product else "unknown"),
        "tasks_total": len(plan),
        "tasks_accepted": sum(1 for t in tasks.values() if t.get("status") == "accepted"),
        "plan": [
            {
                "id": t.get("id"), "title": t.get("title"),
                "objective": (t.get("objective") or "")[:400],
                "status": (tasks.get(t.get("id")) or {}).get("status", "pending"),
                "files": (tasks.get(t.get("id")) or {}).get("files", []),
                "author": (tasks.get(t.get("id")) or {}).get("author"),
                "critic": (tasks.get(t.get("id")) or {}).get("critic"),
            }
            for t in plan
        ],
        "workspace": (run.dir / "product").is_dir(),
        "completed_at": product.get("completed_at", ""),
    }


def run_card(settings, run: Run) -> dict:
    """The compact shape the gallery cards need."""
    phases = tailored_phases(settings, run)
    metas = [_phase_meta(run, p["id"]) for p in phases]
    accepted = sum(1 for m in metas if m.get("status") == "accepted")
    plan = run.data.get("plan") or {}
    totals = run.totals()
    product = run.data.get("product") or {}
    if accepted == len(phases) and phases:
        stage = "built" if product.get("status") == "complete" else "blueprint"
    elif any(m.get("status") for m in metas):
        stage = "debating"
    else:
        stage = "new"
    return {
        "slug": run.slug,
        "name": run.name,
        "brief": run.brief,
        "created": run.data.get("created", ""),
        "updated": run.data.get("updated", ""),
        "project_type": plan.get("project_type") or "general",
        "tags": plan.get("domain_tags") or [],
        "phases_total": len(phases),
        "phases_done": accepted,
        "avg_score": mean_score(m.get("score") for m in metas if m.get("status")),
        "calls": totals["calls"],
        "cost": totals["cost"],
        "offline": _is_offline(run),
        "stage": stage,
        "product_status": product.get("status") or "none",
    }


def list_runs(settings) -> list[dict]:
    cards = []
    for path in settings.runs_dir.glob("*/state.json"):
        slug = path.parent.name
        if not SLUG_RE.match(slug):
            continue
        try:
            cards.append(run_card(settings, load_run(settings, slug)))
        except (NotFound, SystemExit, OSError, ValueError, KeyError):
            continue
    return sorted(cards, key=lambda c: c.get("updated") or "", reverse=True)


def run_detail(settings, slug: str) -> dict:
    run = load_run(settings, slug)
    phases = tailored_phases(settings, run)
    plan = run.data.get("plan") or {}
    all_titles = {p["id"]: p["title"] for p in load_phases(settings)}
    items = []
    for p in phases:
        meta = _phase_meta(run, p["id"])
        items.append({
            "id": p["id"], "title": p["title"], "slug": p.get("slug"),
            "profile": p.get("profile", "standard"),
            "goal": p.get("goal", ""),
            "depends_on": p.get("depends_on", []),
            "domain_note": p.get("domain_note", ""),
            "status": meta.get("status") or "pending",
            "score": meta.get("score"),
            "scores": meta.get("scores") or {},
            "rounds": meta.get("rounds", 0),
            "author": meta.get("author"),
            "critic": meta.get("critic"),
            "blocking_gaps": meta.get("blocking_gaps") or [],
            "seconds": meta.get("seconds"),
            "updated": meta.get("updated", ""),
            "has_section": bool(meta.get("section_file")),
        })
    totals = run.totals()
    files = {
        name: (run.dir / name).is_file()
        for name in ("blueprint.md", "report.html", "open-questions.md")
    }
    return {
        **run_card(settings, run),
        "constraints": run.constraints,
        "accept_score": run.data.get("accept_score", 80),
        "phases": items,
        "plan": {
            "project_type": plan.get("project_type") or "general",
            "tags": plan.get("domain_tags") or [],
            "characteristics": plan.get("characteristics") or {},
            "dropped": [
                {"id": d.get("id"), "title": all_titles.get(d.get("id"), ""),
                 "reason": d.get("reason", "")}
                for d in plan.get("drop", [])
            ],
            "added": [{"id": a.get("id"), "title": a.get("title", "")}
                      for a in plan.get("add", [])],
        } if plan else None,
        "totals": totals,
        "product": _product_summary(run),
        "files": files,
    }


def phase_detail(settings, slug: str, pid: int) -> dict:
    run = load_run(settings, slug)
    phase = next((p for p in tailored_phases(settings, run) if p["id"] == pid), None)
    if phase is None:
        raise NotFound(f"phase {pid} is not part of this run")
    meta = _phase_meta(run, pid)
    section = _HEADER_COMMENT.sub("", run.section_text(pid) if meta.get("section_file") else "")
    rounds = []
    transcript_rel = meta.get("transcript_file")
    if transcript_rel:
        transcript = read_json(run.dir / transcript_rel, {}) or {}
        for rnd in transcript.get("rounds", []):
            judgement = rnd.get("judgement") or {}
            critique = (rnd.get("critique") or "")[:CRITIQUE_LIMIT]
            rounds.append({
                "round": rnd.get("round"),
                "author": rnd.get("author"), "critic": rnd.get("critic"),
                "tiers": rnd.get("tiers") or {},
                "escalation": rnd.get("escalation", 0),
                "issues": rnd.get("issues") or {},
                "score": judgement.get("total"),
                "verdict": judgement.get("verdict"),
                "scores": judgement.get("scores") or {},
                "blocking_gaps": judgement.get("blocking_gaps") or [],
                "critique_html": markdown.render(critique, heading_offset=2),
            })
    return {
        "id": pid, "title": phase["title"], "profile": phase.get("profile"),
        "goal": phase.get("goal", ""),
        "checklist": phase.get("checklist", []),
        "status": meta.get("status") or "pending",
        "score": meta.get("score"), "scores": meta.get("scores") or {},
        "author": meta.get("author"), "critic": meta.get("critic"),
        "seconds": meta.get("seconds"),
        "blocking_gaps": meta.get("blocking_gaps") or [],
        "html": markdown.render(section, heading_offset=1) if section else "",
        "rounds": rounds,
    }


def document(settings, slug: str, name: str) -> dict:
    run = load_run(settings, slug)
    if name not in {"blueprint.md", "open-questions.md"}:
        raise NotFound("unknown document")
    path = run.dir / name
    if not path.is_file():
        raise NotFound(f"{name} has not been assembled yet")
    text = path.read_text(encoding="utf-8", errors="replace")
    headings = [
        {"level": len(m.group(1)), "text": m.group(2).strip(),
         "id": markdown.slug(m.group(2).strip())}
        for m in re.finditer(r"^(#{1,3})\s+(.+?)\s*#*\s*$", text, re.M)
    ]
    return {"name": name, "bytes": len(text.encode("utf-8")),
            "html": markdown.render(text), "toc": headings[:120]}


def report_path(settings, slug: str) -> Path:
    run = load_run(settings, slug)
    path = run.dir / "report.html"
    if not path.is_file():
        raise NotFound("report.html has not been built yet - assemble the blueprint")
    return path


def raw_document_path(settings, slug: str, name: str) -> Path:
    run = load_run(settings, slug)
    if name not in {"blueprint.md", "open-questions.md", "decisions.json",
                    "summary.json"}:
        raise NotFound("unknown file")
    path = run.dir / name
    if not path.is_file():
        raise NotFound(f"{name} does not exist yet")
    return path


# ------------------------------------------------------------- product ----


def _workspace(run: Run) -> Path:
    return (run.dir / "product").resolve()


def product_tree(settings, slug: str) -> dict:
    run = load_run(settings, slug)
    root = _workspace(run)
    files = []
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(root)
            if any(part in SKIP_DIRS for part in rel.parts) or not path.is_file():
                continue
            files.append({"path": rel.as_posix(), "bytes": path.stat().st_size})
            if len(files) >= TREE_LIMIT:
                break
    return {"files": files, "truncated": len(files) >= TREE_LIMIT}


def product_file(settings, slug: str, rel: str) -> dict:
    run = load_run(settings, slug)
    root = _workspace(run)
    if not rel or "\x00" in rel:
        raise BadRequest("path required")
    target = (root / rel).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise NotFound("no such product file")
    raw = target.read_bytes()[: TEXT_LIMIT + 1]
    if b"\x00" in raw[:4096]:
        return {"path": rel, "binary": True, "text": "", "truncated": False}
    return {"path": rel, "binary": False,
            "text": raw[:TEXT_LIMIT].decode("utf-8", errors="replace"),
            "truncated": len(raw) > TEXT_LIMIT}


# ------------------------------------------------------- system & config ----


def phase_catalog(settings) -> list[dict]:
    return [
        {"id": p["id"], "title": p["title"], "slug": p.get("slug"),
         "profile": p.get("profile", "standard"), "goal": p.get("goal", ""),
         "depends_on": p.get("depends_on", []),
         "checklist": p.get("checklist", [])[:12]}
        for p in load_phases(settings)
    ]


def setup_status(settings) -> dict:
    """Which transports can run. Booleans only - never a key's value."""
    registry = ModelRegistry.load(settings)
    vendors = {}
    for vendor in registry.vendors:
        spec = registry.vendor(vendor)
        try:
            cli_spec = registry.transport_spec(vendor, "cli")
        except SystemExit:
            cli_spec = {}
        vendors[vendor] = {
            "label": spec.get("label") or vendor,
            "api_key_env": spec.get("api_key_env", ""),
            "api_key": registry.has_key(vendor),
            "cli_command": (registry.cli_command(vendor) or [""])[0],
            "cli": registry.cli_available(vendor),
            "login_hint": cli_spec.get("login_hint", ""),
            "install_hint": cli_spec.get("install_hint", ""),
        }
    api_ready = [v for v, s in vendors.items() if s["api_key"]]
    cli_ready = [v for v, s in vendors.items() if s["cli"]]
    if len(api_ready) >= 2 or len(cli_ready) >= 2:
        verdict, mode = "Cross-vendor debate available", "cross"
    elif api_ready or cli_ready:
        verdict, mode = "Single vendor only - critique becomes self-critique", "single"
    else:
        verdict, mode = "Nothing configured - runs use the offline mock", "offline"
    return {"vendors": vendors, "api_ready": api_ready, "cli_ready": cli_ready,
            "verdict": verdict, "mode": mode}


def models_view(settings) -> dict:
    registry = ModelRegistry.load(settings)
    vendors = []
    for vendor in registry.vendors:
        tiers = []
        for tier in registry.vendor(vendor).get("tiers", {}):
            spec = registry.tier_spec(vendor, tier)
            tiers.append({
                "tier": tier, "model": spec.get("model"),
                "cli_model": spec.get("cli_model") or spec.get("model"),
                "price_in": spec.get("price_in", 0), "price_out": spec.get("price_out", 0),
            })
        vendors.append({"vendor": vendor, "tiers": tiers})
    routing = {k: v for k, v in registry.routing.items() if not k.startswith("_")}
    return {"vendors": vendors, "routing": routing,
            "cli": {k: v for k, v in registry.cli_settings.items()
                    if not str(k).startswith("_")}}

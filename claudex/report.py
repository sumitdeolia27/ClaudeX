"""Self-contained HTML report: the whole blueprint, readable and navigable.

One file, no network, no external assets. It shows the plan itself (every
accepted section, rendered), how each section was argued (author, critic,
issues raised, rubric scores), every decision with a link from wherever it is
cited, the open questions, model usage, and the product build if there is one.
"""

from __future__ import annotations

import html
import json
import re

from . import markdown
from .assembler import _clean, collect_decisions, collect_open_questions, saved_opening
from .util import extract_json, mean_score, now_iso, read_json, score_text, write_text

RUBRIC = (
    ("coverage", "Coverage"),
    ("specificity", "Specificity"),
    ("consistency", "Consistency"),
    ("feasibility", "Feasibility"),
    ("risk_handling", "Risk handling"),
)
VENDOR_NAMES = {"claude": "Claude", "gpt": "GPT"}
DEFAULT_ACCEPT = 80.0
_LEADING_HEADING_RE = re.compile(r"^\s*#{1,2}\s+[^\n]*\n")


def _e(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _vendor(name: str | None) -> str:
    name = name or ""
    return VENDOR_NAMES.get(name.lower(), name.title() or "Unknown")


def _vendor_class(name: str | None) -> str:
    return "vb" if (name or "").lower() == "gpt" else "va"


def _score_state(score, accept: float) -> str:
    # None means the judge reply never parsed. That is not a bad score, and
    # rendering it as one made a formatting glitch look like a failed section.
    if score is None:
        return "unscored"
    if score >= accept:
        return "good"
    return "warn" if score >= accept - 15 else "bad"


def _status_text(meta: dict) -> str:
    return {
        "accepted": "Accepted",
        "needs_work": "Open gaps",
        "unscored": "Unscored",
    }.get(meta.get("status", ""), "Not run")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


# ------------------------------------------------------------- pieces ----


def _rubric(scores: dict | None) -> str:
    scores = scores or {}
    rows = []
    for key, label in RUBRIC:
        value = scores.get(key)
        width = 0 if value is None else max(0, min(100, float(value)))
        rows.append(
            f'<div class="rb"><span class="rb-l">{label}</span>'
            f'<span class="rb-t" aria-hidden="true"><i style="width:{width:.0f}%"></i></span>'
            f'<span class="rb-v">{score_text(value)}</span></div>'
        )
    return f'<div class="rubric" aria-label="Rubric scores out of 100">{"".join(rows)}</div>'


def _issues_html(critique_text: str) -> tuple[str, dict]:
    inline = markdown.Renderer().inline  # escapes first, then formats `code`
    data = extract_json(critique_text) or {}
    issues = data.get("issues") if isinstance(data, dict) else None
    issues = [i for i in issues if isinstance(i, dict)] if isinstance(issues, list) else []
    counts = {"blocker": 0, "major": 0, "minor": 0}
    items = []
    for issue in issues[:12]:
        sev = str(issue.get("severity", "minor")).lower()
        sev = sev if sev in counts else "minor"
        counts[sev] += 1
        problem = str(issue.get("problem", "")).strip()[:420]
        fix = str(issue.get("fix", "")).strip()[:420]
        where = str(issue.get("item", "")).strip()[:80]
        items.append(
            f'<li class="issue"><span class="sev sev-{sev}">{sev.title()}</span>'
            f'<div>{f"<p class=where>{_e(where)}</p>" if where else ""}'
            f"<p>{inline(problem)}</p>"
            f'{f"<p class=fix><b>Fix asked for:</b> {inline(fix)}</p>" if fix else ""}</div></li>'
        )
    # Count every issue, not just the ones listed.
    counts = {"blocker": 0, "major": 0, "minor": 0}
    for issue in issues:
        sev = str(issue.get("severity", "minor")).lower()
        counts[sev if sev in counts else "minor"] += 1
    body = f'<ul class="issues">{"".join(items)}</ul>' if items else (
        '<p class="quiet">The critic raised no structured issues this round.</p>'
    )
    return body, counts


def _debate(transcript: dict | None, accept: float) -> str:
    rounds = (transcript or {}).get("rounds") or []
    if not rounds:
        return ""
    parts = []
    total_issues = 0
    for rnd in rounds:
        issues_html, counts = _issues_html(rnd.get("critique", ""))
        total_issues += sum(counts.values())
        judgement = rnd.get("judgement") or {}
        score = judgement.get("total")
        judges = judgement.get("judges") or []
        judge_note = ""
        if len(judges) > 1:
            judge_note = " (borderline, so two judges: " + ", ".join(
                f"{_vendor(j.get('vendor'))} {score_text(j.get('total'))}" for j in judges
            ) + ")"
        tally = ", ".join(
            f"{counts[s]} {s}" for s in ("blocker", "major", "minor") if counts[s]
        ) or "no issues"
        gaps = judgement.get("blocking_gaps") or []
        gaps_html = (
            '<p class="sub">What the judge still wanted</p><ul class="gaps">'
            + "".join(f"<li>{_e(g)}</li>" for g in gaps[:6]) + "</ul>"
        ) if gaps else ""
        parts.append(
            f'<section class="round">'
            f'<h4>Round {rnd.get("round", "?")}: {_vendor(rnd.get("author"))} wrote, '
            f'{_vendor(rnd.get("critic"))} attacked</h4>'
            f'<p class="round-sum">Critique: {tally}. Score after revision: '
            f'<b class="s-{_score_state(score, accept)}">{score_text(score)}</b>{judge_note}.</p>'
            f"{issues_html}{gaps_html}</section>"
        )
    summary = (
        f"How this section was argued: {_plural(len(rounds), 'round')}, "
        f"{_plural(total_issues, 'issue')} raised"
    )
    return f'<details class="debate"><summary>{summary}</summary>{"".join(parts)}</details>'


def _axis_floor(scores: list, accept: float) -> int:
    """Lowest value on the score axis.

    Judges mostly score between 70 and 95. On a 0-100 axis every column looks
    the same height, so the axis starts just below the lowest score instead,
    rounded down to a multiple of 10 and never above 50.
    """
    low = min([float(s) for s in scores if s is not None] + [accept])
    return int(max(0, min(50, (low - 5) // 10 * 10)))


def _argument_map(done: list[dict], run, accept: float) -> str:
    scores = [run.phase(p["id"]).get("score") for p in done]
    floor = _axis_floor(scores, accept)
    span = 100 - floor

    def pos(value: float) -> float:
        return max(0.0, min(100.0, (float(value) - floor) / span * 100))

    ticks = "".join(
        f'<span class="tick" style="bottom:{pos(v):.1f}%"><span>{v}</span></span>'
        for v in range(floor, 101, 10)
    )
    cols = []
    for phase in done:
        meta = run.phase(phase["id"])
        score = meta.get("score")
        height = 4 if score is None else max(2, pos(score))
        state = _score_state(score, accept)
        author = meta.get("author")
        label = (
            f"Phase {phase['id']}, {phase['title']}: "
            + ("unscored" if score is None else f"{score:.0f} of 100")
            + f", written by {_vendor(author)}, {_status_text(meta).lower()}"
        )
        cols.append(
            f'<li><a class="col {_vendor_class(author)} st-{state}" href="#phase-{phase["id"]}" '
            f'style="--h:{height:.0f}%" aria-label="{_e(label)}" title="{_e(label)}">'
            f'<span class="bar"><span class="bar-v">{score_text(score)}</span></span>'
            f'<span class="lab">{phase["id"]}</span></a></li>'
        )
    vendors = sorted({run.phase(p["id"]).get("author") for p in done} - {None, ""})
    hatch = (
        '<span class="key hatch"><i></i>No score (judge reply unreadable)</span>'
        if any(s is None for s in scores) else ""
    )
    legend = "".join(
        f'<span class="key {_vendor_class(v)}"><i></i>Written by {_vendor(v)}</span>'
        for v in vendors
    )
    return f"""<section class="map" aria-labelledby="map-h">
<h2 id="map-h">Argument map</h2>
<p class="lede">One column per phase, in blueprint order. Height is the judge's score,
colour is the model that wrote the section, and the dashed line is the score a section
needs to be accepted ({accept:.0f}). Select a column to read that section.</p>
<div class="plot" style="--accept:{pos(accept):.1f}%">
<div class="axis" aria-hidden="true">{ticks}</div>
<span class="accept" aria-hidden="true"></span>
<ol class="cols">{''.join(cols)}</ol>
</div>
<p class="legend">{legend}<span class="key dash"><i></i>Accept score ({accept:.0f})</span>
{hatch}
<span class="axis-note">Scale starts at {floor}.</span></p>
</section>"""


def _phase_article(phase: dict, run, accept: float, decision_ids: set[str]) -> str:
    meta = run.phase(phase["id"])
    score = meta.get("score")
    state = _score_state(score, accept)
    body = _LEADING_HEADING_RE.sub("", _clean(run.section_text(phase["id"])), count=1)
    prose = markdown.render(
        body, heading_offset=1, id_prefix=f"p{phase['id']}-", decisions=decision_ids
    )
    transcript = read_json(run.transcript_path(phase), {}) if meta.get("transcript_file") else {}
    gaps = meta.get("blocking_gaps") or []
    gaps_html = (
        '<aside class="open-gaps" aria-label="Unresolved gaps"><p>Still open after the '
        'final round</p><ul>' + "".join(f"<li>{_e(g)}</li>" for g in gaps) + "</ul></aside>"
    ) if gaps and meta.get("status") != "accepted" else ""
    rounds = meta.get("rounds", 0)
    search = " ".join([str(phase["id"]), phase["title"], phase.get("goal", "")]).lower()
    return f"""<article class="phase" id="phase-{phase['id']}" data-search="{_e(search)}">
<header class="ph-head">
<div class="ph-title">
<h2><span class="pid">{phase['id']}</span>{_e(phase['title'])}</h2>
<p class="ph-by"><span class="who {_vendor_class(meta.get('author'))}">{_vendor(meta.get('author'))}</span> wrote it,
<span class="who {_vendor_class(meta.get('critic'))}">{_vendor(meta.get('critic'))}</span> attacked it,
{_plural(rounds, 'round')}.</p>
</div>
<div class="verdict s-{state}"><span class="v-num">{score_text(score)}</span>
<span class="v-txt">{_status_text(meta)}</span></div>
{_rubric(meta.get('scores'))}
</header>
{gaps_html}
<div class="prose">{prose}</div>
{_debate(transcript, accept)}
</article>"""


def _decisions_table(decisions: list[dict]) -> str:
    if not decisions:
        return ('<p class="quiet">No decisions were recorded. They come from the JSON '
                "block that closes each section.</p>")
    groups: dict[int, list[dict]] = {}
    titles: dict[int, str] = {}
    for d in decisions:
        groups.setdefault(d["phase"], []).append(d)
        titles[d["phase"]] = d["phase_title"]
    out = []
    for pid, items in groups.items():
        lis = []
        for d in items:
            anchor = markdown.decision_anchor(d["id"])
            search = f"{d['id']} {d['choice']} {d['why']} {d['phase_title']}".lower()
            why = f'<p class="why">Why: {_e(d["why"])}</p>' if d["why"] else ""
            lis.append(
                f'<li id="{_e(anchor)}" data-search="{_e(search)}">'
                f'<a href="#{_e(anchor)}" class="did">{_e(d["id"])}</a>'
                f'<div><p class="choice">{_e(d["choice"])}</p>{why}</div></li>'
            )
        out.append(
            f'<div class="dgroup">'
            f'<h3><a href="#phase-{pid}">{_e(titles[pid])}</a>'
            f' <span class="count">{len(items)}</span></h3>'
            f'<ol class="dec-list">{"".join(lis)}</ol></div>'
        )
    return "".join(out)


def _questions(questions: list[dict]) -> str:
    if not questions:
        return '<p class="quiet">The models left nothing for you to decide.</p>'
    groups: dict[int, list[dict]] = {}
    titles: dict[int, str] = {}
    for q in questions:
        groups.setdefault(q["phase"], []).append(q)
        titles[q["phase"]] = q["title"]
    out = []
    for pid, items in groups.items():
        lis = "".join(
            f'<li data-search="{_e(q["question"].lower())}"'
            f'{" class=uncovered" if q["question"].startswith("Not covered:") else ""}>'
            f"{_e(q['question'])}</li>"
            for q in items
        )
        out.append(
            f'<div class="qgroup"><h3><a href="#phase-{pid}">{_e(titles[pid])}</a></h3>'
            f"<ul>{lis}</ul></div>"
        )
    return "".join(out)


def _usage(totals: dict, transport_cli: bool) -> str:
    rows = []
    for label, stats in sorted(totals["by_model"].items()):
        vendor = label.split(":")[0]
        rows.append(
            f"<tr><th scope=row><span class='who {_vendor_class(vendor)}'>{_vendor(vendor)}</span> "
            f"{_e(stats.get('model', ''))}</th><td class=num>{stats['calls']}</td>"
            f"<td class=num>{stats['tokens_in']:,}</td><td class=num>{stats['tokens_out']:,}</td>"
            f"<td class=num>${stats['cost']:.2f}</td></tr>"
        )
    body = "".join(rows) or "<tr><td colspan=5>No calls recorded.</td></tr>"
    notes = [f"{totals['cached_calls']} of {totals['calls']} calls came from the local cache "
             "and cost nothing."]
    if totals.get("cost_is_estimate"):
        notes.append("This was an offline run, so nothing was spent." + (
            " The cost column is what the same calls would cost at API prices."
            if totals["cost"] > 0 else ""
        ))
    if transport_cli:
        notes.append("Subscription CLI calls report no token usage, so these token counts are "
                     "estimates from the prompt and the answer, and cost shows as $0.")
    return (
        '<div class="table-wrap" tabindex="0"><table class="usage"><thead><tr>'
        "<th scope=col>Model</th><th scope=col class=num>Calls</th>"
        "<th scope=col class=num>Tokens in</th><th scope=col class=num>Tokens out</th>"
        f"<th scope=col class=num>Cost</th></tr></thead><tbody>{body}</tbody></table></div>"
        + "".join(f'<p class="quiet">{_e(n)}</p>' for n in notes)
    )


def _product(product: dict | None, slug: str) -> str:
    if not product or not product.get("plan"):
        return ""
    tasks = product.get("tasks", {})
    rows = []
    for task in product["plan"]:
        saved = tasks.get(task["id"], {})
        status = saved.get("status", "pending")
        state = {"accepted": "good", "needs_work": "bad"}.get(status, "unscored")
        label = {"accepted": "Built", "needs_work": "Failed check", "pending": "Not built"}.get(
            status, status
        )
        rows.append(
            f"<tr><th scope=row>{_e(task['id'])}</th><td>{_e(task['title'])}</td>"
            f"<td class=num>{len(saved.get('files', []))}</td>"
            f"<td><span class='pill s-{state}'>{_e(label)}</span></td></tr>"
        )
    built = sum(1 for t in product["plan"] if tasks.get(t["id"], {}).get("status") == "accepted")
    return f"""<section class="block" id="build" aria-labelledby="build-h">
<h2 id="build-h">Product build</h2>
<p class="lede">{built} of {_plural(len(product['plan']), 'task')} built and checked. The files
are in <code>runs/{_e(slug)}/product/</code>.</p>
<div class="table-wrap" tabindex="0"><table><thead><tr><th scope=col>Task</th>
<th scope=col>What it builds</th><th scope=col class=num>Files</th><th scope=col>Status</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>"""


def _cost_fact(totals: dict, transport_cli: bool) -> tuple[str, str]:
    if totals.get("cost_is_estimate"):
        if totals["cost"] > 0:
            return "Est. cost", f"${totals['cost']:.2f} at API prices"
        return "Cost", "Nothing (offline)"
    if transport_cli:
        return "Cost", "Subscription quota"
    return "Cost", f"${totals['cost']:.2f}"


# -------------------------------------------------------------- build ----


def build(run, phases: list[dict]) -> str:
    done = [p for p in phases if run.phase(p["id"]).get("section_file")]
    accept = float(run.data.get("accept_score") or DEFAULT_ACCEPT)
    totals = run.totals()
    scores = [run.phase(p["id"]).get("score") for p in done]
    avg = mean_score(scores)
    unscored = sum(1 for v in scores if v is None)
    accepted = sum(1 for p in done if run.phase(p["id"]).get("status") == "accepted")
    decisions = collect_decisions(run, done)
    decision_ids = {d["id"] for d in decisions}
    questions = collect_open_questions(run, done)
    plan = run.data.get("plan") or {}
    product = run.data.get("product")
    transport_cli = any(
        e.get("cost", 0) == 0 and not e.get("offline") and not e.get("cached")
        and e.get("tokens_in") for e in run.data.get("ledger", [])
    ) and totals["cost"] == 0

    authors = {run.phase(p["id"]).get("author") for p in done} - {None, ""}
    if totals.get("cost_is_estimate"):
        mode = "Offline mock run"
    elif len(authors) >= 2:
        mode = "Two vendors, cross-examined"
    elif authors:
        mode = f"{_vendor(next(iter(authors)))} only, self-reviewed"
    else:
        mode = "Not run yet"

    nav = "".join(
        f'<li data-search="{_e((str(p["id"]) + " " + p["title"]).lower())}">'
        f'<a href="#phase-{p["id"]}"><span class="pid">{p["id"]}</span>'
        f'<span class="pt">{_e(p["title"])}</span>'
        f'<span class="ps s-{_score_state(run.phase(p["id"]).get("score"), accept)}">'
        f'{score_text(run.phase(p["id"]).get("score"))}</span></a></li>'
        for p in done
    )
    kind = str(plan.get("project_type") or "").strip()
    facts = [
        ("Debate", mode),
        ("Phases accepted", f"{accepted} of {len(done)}"),
        ("Average score", f"{score_text(avg)} / 100"),
        ("Decisions", str(len(decisions))),
        ("Open questions", str(len(questions))),
        ("Model calls", f"{totals['calls']:,}"),
        _cost_fact(totals, transport_cli),
        ("Generated", now_iso()[:16].replace("T", " ") + " UTC"),
    ]
    facts_html = "".join(f"<div><dt>{_e(k)}</dt><dd>{_e(v)}</dd></div>" for k, v in facts)

    notices = []
    if totals.get("cost_is_estimate"):
        notices.append("This blueprint came from the offline mock provider. The text is "
                       "placeholder structure, not a design. Add API keys or sign in to the "
                       "CLIs and run it again for a real plan.")
    if unscored:
        notices.append(f"{_plural(unscored, 'section')} show -- instead of a score: the "
                       "judge's reply could not be read, so no score exists. That is not a "
                       "low score.")
    notices_html = "".join(f'<p class="notice">{_e(n)}</p>' for n in notices)

    opening = saved_opening(run)
    opening_html = (
        f'<section class="block opening" id="summary" aria-label="Executive summary">'
        f'{markdown.render(opening, heading_offset=0, id_prefix="sum-", decisions=decision_ids)}'
        f"</section>"
    ) if opening else ""

    articles = "".join(_phase_article(p, run, accept, decision_ids) for p in done)
    if not done:
        articles = ('<p class="empty">No phase has been argued yet. Run '
                    '<code>python -m claudex run</code> to start.</p>')

    product_html = _product(product, run.slug)
    summary_nav = '<li><a href="#summary">Executive summary</a></li>' if opening else ""
    product_nav = '<li><a href="#build">Product build</a></li>' if product_html else ""

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{_e(run.name)} blueprint</title>
<style>{CSS}</style>
<script>try{{var t=localStorage.getItem('claudex-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
</head>
<body>
<a class="skip" href="#main">Skip to the blueprint</a>
<div class="app">
<aside class="side" id="side">
<div class="side-top">
<a class="brand" href="#top">ClaudeX</a>
<button type="button" class="icon-btn" id="theme" aria-label="Switch between light and dark">
<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9 7 7 0 0 1-9-9z" fill="currentColor"/></svg></button>
<button type="button" class="icon-btn menu" id="menu" aria-expanded="false" aria-controls="nav">Contents</button>
</div>
<div class="search"><label for="q">Search the blueprint</label>
<input id="q" type="search" placeholder="Phase, decision or question" autocomplete="off">
<p class="hint" aria-live="polite">Press <kbd>/</kbd> to search</p></div>
<nav id="nav" aria-label="Blueprint contents">
<ul class="top-links"><li><a href="#top">Overview</a></li>{summary_nav}</ul>
<p class="nav-h" id="phases-h">Phases</p>
<ol class="phase-nav" aria-labelledby="phases-h">{nav}</ol>
<ul class="top-links">
<li><a href="#decisions">Decisions <span class="count">{len(decisions)}</span></a></li>
<li><a href="#questions">Open questions <span class="count">{len(questions)}</span></a></li>
<li><a href="#usage">Model usage</a></li>{product_nav}
</ul>
<p class="no-match" id="no-match" hidden>Nothing matches. <button type="button" id="clear">Clear search</button></p>
</nav>
</aside>

<main id="main">
<header class="titleblock" id="top">
<h1>{_e(run.name)}</h1>
{f'<p class="kind">{_e(kind[:1].upper() + kind[1:])}</p>' if kind else ''}
<p class="brief">{_e(run.brief.strip())}</p>
{f'<p class="constraints"><b>Constraints:</b> {_e(run.constraints.strip())}</p>' if run.constraints.strip() else ''}
<dl class="facts">{facts_html}</dl>
{notices_html}
</header>

{_argument_map(done, run, accept) if done else ''}
{opening_html}

<div class="phases">
<div class="phases-bar"><h2 class="phases-h">The blueprint</h2>
<button type="button" class="text-btn" id="toggle-debates">Open every debate</button></div>
{articles}
</div>

<section class="block" id="decisions" aria-labelledby="dec-h">
<h2 id="dec-h">Decisions</h2>
<p class="lede">Every decision the sections committed to. Decision IDs in the text link here.</p>
{_decisions_table(decisions)}
</section>

<section class="block" id="questions" aria-labelledby="q-h">
<h2 id="q-h">Open questions</h2>
<p class="lede">What the models could not settle without you, and checklist items a section did not cover.</p>
{_questions(questions)}
</section>

<section class="block" id="usage" aria-labelledby="u-h">
<h2 id="u-h">Model usage</h2>
{_usage(totals, transport_cli)}
</section>

{product_html}

<footer class="foot"><p>Generated by ClaudeX from run <code>{_e(run.slug)}</code>.
Scores are the models' rubric judgement of how complete and concrete the plan is.
They are not evidence that the plan is right.</p></footer>
</main>
</div>
<script>{JS}</script>
</body></html>"""

    path = run.dir / "report.html"
    write_text(path, doc)
    return str(path)


def write_summary_json(run, phases: list[dict]) -> str:
    done = [p for p in phases if run.phase(p["id"]).get("section_file")]
    payload = {
        "project": run.name,
        "slug": run.slug,
        "generated": now_iso(),
        "totals": run.totals(),
        "phases": [
            {
                "id": p["id"], "title": p["title"],
                **{
                    k: run.phase(p["id"]).get(k)
                    for k in ("status", "score", "rounds", "author", "critic", "seconds")
                },
            }
            for p in done
        ],
    }
    path = run.dir / "summary.json"
    write_text(path, json.dumps(payload, indent=2))
    return str(path)


# --------------------------------------------------------------- style ----

CSS = r"""
:root{
--paper:#f3f5f7;--sheet:#ffffff;--ink:#14202b;--ink-2:#46525e;--rule:#c9d2db;--rule-2:#e2e7ec;
--va:#4338ca;--va-soft:#e4e2fb;--vb:#0f766e;--vb-soft:#d5efec;
--good:#1e7a46;--warn:#a85a07;--bad:#b42318;--none:#7b8794;--link:#1d4ed8;
--mark:#fff1c2;--code:#eef1f4;
--ui:"Bahnschrift","DIN Alternate","D-DIN","Barlow","Roboto Condensed","Segoe UI",system-ui,sans-serif;
--serif:"Charter","Bitstream Charter","Sitka Text","Iowan Old Style","Source Serif Pro",Georgia,serif;
--mono:"Cascadia Code","SF Mono","JetBrains Mono",Consolas,"Liberation Mono",monospace;
--side:296px;
}
:root[data-theme=dark]{
--paper:#0e151c;--sheet:#141d26;--ink:#e3e9ef;--ink-2:#a3b0bd;--rule:#2b3846;--rule-2:#1f2a35;
--va:#a5a8ff;--va-soft:#262a55;--vb:#4fd1c0;--vb-soft:#113a37;
--good:#5fd08e;--warn:#f0b45a;--bad:#ff8a7a;--none:#8a97a5;--link:#8fb3ff;
--mark:#4a3d12;--code:#1b2631;
}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){
--paper:#0e151c;--sheet:#141d26;--ink:#e3e9ef;--ink-2:#a3b0bd;--rule:#2b3846;--rule-2:#1f2a35;
--va:#a5a8ff;--va-soft:#262a55;--vb:#4fd1c0;--vb-soft:#113a37;
--good:#5fd08e;--warn:#f0b45a;--bad:#ff8a7a;--none:#8a97a5;--link:#8fb3ff;
--mark:#4a3d12;--code:#1b2631;}}
*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:16px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.65 var(--serif);
-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
a{color:var(--link);text-underline-offset:.18em;text-decoration-thickness:1px}
a:hover{text-decoration-thickness:2px}
:focus-visible{outline:2px solid var(--link);outline-offset:2px;border-radius:2px}
code,pre{font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0}
code{font:.86em/1.4 var(--mono);background:var(--code);padding:.08em .35em;border-radius:3px}
kbd{font:12px var(--ui);border:1px solid var(--rule);border-bottom-width:2px;border-radius:3px;padding:0 5px;background:var(--sheet)}
.skip{position:absolute;left:-999px;top:8px;background:var(--ink);color:var(--paper);padding:8px 12px;z-index:9;font-family:var(--ui)}
.skip:focus{left:8px}
[hidden]{display:none!important}

.app{display:grid;grid-template-columns:var(--side) minmax(0,1fr);min-height:100vh}
.side{position:sticky;top:0;height:100vh;overflow:auto;border-right:1px solid var(--rule);
background:var(--sheet);font-family:var(--ui);padding:20px 16px 32px}
.side-top{display:flex;align-items:center;gap:8px;margin-bottom:18px}
.brand{font-weight:700;font-size:19px;letter-spacing:.01em;color:var(--ink);text-decoration:none;flex:1}
.icon-btn{font:14px var(--ui);color:var(--ink);background:none;border:1px solid var(--rule);
border-radius:4px;padding:6px 8px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.icon-btn:hover{border-color:var(--ink-2)}
.menu{display:none}
.search label{display:block;font-size:14px;color:var(--ink-2);margin-bottom:6px}
.search input{width:100%;font:15px var(--ui);color:var(--ink);background:var(--paper);
border:1px solid var(--rule);border-radius:4px;padding:8px 10px}
.search input:focus{outline:2px solid var(--link);outline-offset:0;border-color:transparent}
.hint{font-size:12.5px;color:var(--ink-2);margin:6px 0 18px}
nav ul,nav ol{list-style:none;margin:0;padding:0}
.nav-h{font-size:13.5px;color:var(--ink-2);margin:16px 0 6px;font-weight:600}
.top-links a,.phase-nav a{display:flex;align-items:baseline;gap:10px;padding:5px 8px;
border-radius:4px;color:var(--ink);text-decoration:none;font-size:15px;line-height:1.3}
.top-links a:hover,.phase-nav a:hover{background:var(--paper)}
.phase-nav a[aria-current=true]{background:var(--paper);box-shadow:inset 3px 0 0 var(--ink)}
.phase-nav .pid{min-width:22px;color:var(--ink-2);font-variant-numeric:tabular-nums}
.phase-nav .pt{flex:1}
.ps{font-variant-numeric:tabular-nums;font-weight:600;font-size:14px}
.count{margin-left:auto;color:var(--ink-2);font-variant-numeric:tabular-nums}
.no-match{font-size:14px;color:var(--ink-2);margin-top:14px}
.no-match button,.text-btn{font:inherit;font-family:var(--ui);color:var(--link);background:none;border:0;padding:0;cursor:pointer;text-decoration:underline;text-underline-offset:.18em}

.s-good{color:var(--good)}.s-warn{color:var(--warn)}.s-bad{color:var(--bad)}.s-unscored{color:var(--none)}

main{min-width:0;padding:44px clamp(20px,5vw,72px) 80px;max-width:1080px}
h1,h2,h3,h4{font-family:var(--ui);line-height:1.2;color:var(--ink);font-weight:600}
h1{font-size:clamp(34px,5vw,52px);margin:0 0 6px;letter-spacing:-.01em;font-weight:700}
.kind{font:500 17px var(--ui);color:var(--ink-2);margin:0 0 16px}
h2{font-size:28px;margin:0 0 10px}
.lede{color:var(--ink-2);max-width:68ch;margin:0 0 20px}
.quiet{color:var(--ink-2);font-size:15px}

.titleblock{border:2px solid var(--ink);background:var(--sheet);padding:28px 28px 22px;margin-bottom:56px}
.brief{font-size:19px;max-width:66ch;margin:0 0 8px}
.constraints{max-width:66ch;color:var(--ink-2);margin:0 0 8px}
.facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:24px -28px -22px;
border-top:2px solid var(--ink)}
.facts div{padding:12px 16px 14px 28px;border-right:1px solid var(--rule);border-bottom:1px solid var(--rule)}
.facts div:nth-child(4n){border-right:0}
.facts div:nth-last-child(-n+4){border-bottom:0}
.facts dt{font:13.5px var(--ui);color:var(--ink-2)}
.facts dd{margin:2px 0 0;font:600 17px/1.3 var(--ui);font-variant-numeric:tabular-nums}
.notice{font:15px/1.5 var(--ui);background:var(--mark);border-left:4px solid var(--warn);
padding:10px 14px;margin:30px 0 0;max-width:72ch}

.map{margin-bottom:64px}
.plot{position:relative;height:260px;border-bottom:2px solid var(--ink);margin:30px 0 0 34px}
.axis{position:absolute;inset:0;pointer-events:none}
.tick{position:absolute;left:0;right:0;border-top:1px solid var(--rule-2)}
.tick span{position:absolute;left:-34px;top:-9px;width:26px;text-align:right;font:12.5px var(--ui);color:var(--ink-2);font-variant-numeric:tabular-nums}
.cols{position:relative;list-style:none;margin:0;padding:0;display:flex;align-items:flex-end;height:100%;gap:clamp(3px,.8vw,10px)}
.cols li{flex:1;height:100%;min-width:0}
.col{display:flex;flex-direction:column;justify-content:flex-end;height:100%;text-decoration:none;position:relative}
.bar{display:block;height:var(--h);background:var(--va);position:relative;
border-radius:2px 2px 0 0;transition:filter .15s}
.vb .bar{background:var(--vb)}
.st-unscored .bar{background:repeating-linear-gradient(45deg,var(--none) 0 3px,transparent 3px 7px)}
.st-warn .bar,.st-bad .bar{opacity:.55}
.col:hover .bar,.col:focus-visible .bar{filter:brightness(1.15)}
.bar-v{position:absolute;top:-22px;left:0;right:0;text-align:center;font:600 13px var(--ui);
color:var(--ink);font-variant-numeric:tabular-nums}
.lab{position:absolute;bottom:-26px;left:0;right:0;text-align:center;font:13px var(--ui);color:var(--ink-2)}
.accept{position:absolute;left:0;right:0;bottom:var(--accept);border-top:2px dashed var(--ink);z-index:2;pointer-events:none}
.legend{display:flex;flex-wrap:wrap;gap:8px 22px;margin:40px 0 0;font:14px var(--ui);color:var(--ink-2)}
.key{display:inline-flex;align-items:center;gap:8px}
.key i{width:14px;height:14px;border-radius:2px;background:var(--va);display:inline-block}
.key.vb i{background:var(--vb)}
.key.dash i{height:0;border-top:2px dashed var(--ink);background:none;border-radius:0}
.axis-note{color:var(--ink-2)}
.key.hatch i{background:repeating-linear-gradient(45deg,var(--none) 0 3px,transparent 3px 7px);border:1px solid var(--none)}

.opening{background:var(--sheet);border-left:4px solid var(--ink);padding:6px 28px 10px;margin-bottom:64px}
.opening h2{font-size:22px;margin-top:22px}

.phases-bar{display:flex;align-items:baseline;justify-content:space-between;gap:16px;
border-bottom:2px solid var(--ink);padding-bottom:10px;margin-bottom:8px}
.phases-h{font-size:32px;margin:0}
.phase{padding:40px 0 44px;border-bottom:1px solid var(--rule)}
.ph-head{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px 28px;align-items:start;margin-bottom:22px}
.ph-title h2{display:flex;gap:14px;align-items:baseline;font-size:28px;margin:0 0 6px}
.ph-title .pid{font-weight:400;color:var(--ink-2);font-variant-numeric:tabular-nums;min-width:1.4em}
.ph-by{margin:0;font:15.5px var(--ui);color:var(--ink-2)}
.who{font-weight:600;padding:1px 7px;border-radius:3px;background:var(--va-soft);color:var(--va)}
.who.vb{background:var(--vb-soft);color:var(--vb)}
.verdict{text-align:right;font-family:var(--ui);line-height:1}
.v-num{display:block;font-size:46px;font-weight:700;font-variant-numeric:tabular-nums}
.v-txt{display:block;font-size:14px;margin-top:6px;font-weight:600}
.rubric{grid-column:1/-1;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px 20px;
font:13.5px var(--ui);color:var(--ink-2)}
.rb{display:grid;grid-template-columns:1fr auto;gap:4px 8px;align-items:center}
.rb-t{grid-column:1/-1;grid-row:2;height:4px;background:var(--rule-2);border-radius:2px;overflow:hidden}
.rb-t i{display:block;height:100%;background:var(--ink-2)}
.rb-v{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.open-gaps{font:15px/1.5 var(--ui);border:1px solid var(--warn);border-left-width:4px;padding:10px 16px;margin:0 0 22px;max-width:72ch}
.open-gaps p{margin:0 0 4px;font-weight:600;color:var(--warn)}
.open-gaps ul{margin:0;padding-left:18px}

.prose{max-width:72ch}
.prose,.dec-list,.issues,.qgroup,.brief,.constraints,.gaps{overflow-wrap:anywhere}
.prose h3{font-size:21px;margin:30px 0 8px}
.prose h4{font-size:18px;margin:24px 0 6px}
.prose h5,.prose h6{font-size:16px;margin:20px 0 4px}
.prose p{margin:0 0 14px}
.prose ul,.prose ol{padding-left:24px;margin:0 0 14px}
.prose li{margin:3px 0}
.prose li>ul,.prose li>ol{margin:4px 0}
.prose blockquote{margin:0 0 14px;padding:2px 16px;border-left:3px solid var(--rule);color:var(--ink-2)}
.prose hr{border:0;border-top:1px solid var(--rule);margin:24px 0}
.dref{font-family:var(--ui);font-weight:600;font-size:.92em;text-decoration:none;border-bottom:1px dotted currentColor;white-space:nowrap}
mark.verify{background:var(--mark);color:var(--ink);font:600 12px var(--ui);padding:1px 5px;border-radius:3px;vertical-align:1px}
.code{margin:0 0 16px;border:1px solid var(--rule);border-radius:4px;background:var(--code);max-width:100%}
.code figcaption{display:flex;justify-content:space-between;align-items:center;font:13px var(--ui);
color:var(--ink-2);padding:6px 10px;border-bottom:1px solid var(--rule)}
.code .copy{font:13px var(--ui);color:var(--ink);background:var(--sheet);border:1px solid var(--rule);border-radius:3px;padding:2px 9px;cursor:pointer}
.code pre{margin:0;padding:12px 14px;overflow:auto;max-height:520px}
.code pre code{background:none;padding:0;font-size:13.5px;line-height:1.5}
.table-wrap{overflow:auto;margin:0 0 16px;border:1px solid var(--rule);border-radius:4px;background:var(--sheet)}
table{border-collapse:collapse;width:100%;font:15px/1.45 var(--ui)}
th,td{text-align:left;vertical-align:top;padding:9px 12px;border-bottom:1px solid var(--rule-2)}
thead th{font-weight:600;color:var(--ink-2);background:var(--paper);border-bottom:1px solid var(--rule);white-space:nowrap}
tbody tr:last-child>*{border-bottom:0}
.num{text-align:right;font-variant-numeric:tabular-nums}

.debate{margin-top:26px;border:1px solid var(--rule);border-radius:4px;background:var(--sheet);max-width:72ch}
.debate>summary{cursor:pointer;font:600 15.5px var(--ui);padding:12px 16px;list-style:none;display:flex;gap:10px;align-items:center}
.debate>summary::-webkit-details-marker{display:none}
.debate>summary::before{content:"";width:0;height:0;border-left:6px solid var(--ink);border-top:5px solid transparent;border-bottom:5px solid transparent;transition:transform .15s}
.debate[open]>summary::before{transform:rotate(90deg)}
.round{padding:4px 18px 14px;border-top:1px solid var(--rule-2)}
.round h4{font-size:16.5px;margin:14px 0 4px}
.round-sum{font:15px var(--ui);color:var(--ink-2);margin:0 0 10px}
.issues{list-style:none;padding:0;margin:0}
.issue{display:grid;grid-template-columns:72px minmax(0,1fr);gap:12px;padding:10px 0;border-top:1px dashed var(--rule-2);font-size:15.5px}
.issue p{margin:0 0 4px}
.issue .where{font:13.5px var(--ui);color:var(--ink-2)}
.issue .fix{color:var(--ink-2)}
.sev{font:600 12.5px var(--ui);padding:2px 0;text-align:center;border-radius:3px;height:fit-content;border:1px solid currentColor}
.sev-blocker{color:var(--bad)}.sev-major{color:var(--warn)}.sev-minor{color:var(--ink-2)}
.sub{font:600 14px var(--ui);margin:12px 0 4px}
.gaps{margin:0;padding-left:20px;font-size:15.5px}

.block{margin-top:72px}
.dgroup h3{font-size:19px;margin:30px 0 4px;display:flex;gap:10px;align-items:baseline}
.dgroup h3 a{color:var(--ink);text-decoration:none}
.dgroup h3 a:hover{text-decoration:underline}
.dgroup .count{font:14px var(--ui);color:var(--ink-2)}
.dec-list{list-style:none;margin:0;padding:0;max-width:80ch}
.dec-list li{display:grid;grid-template-columns:64px minmax(0,1fr);gap:14px;padding:10px 0;border-top:1px solid var(--rule-2)}
.dec-list li:target{background:var(--mark);box-shadow:-10px 0 0 var(--mark),10px 0 0 var(--mark)}
.dec-list p{margin:0}
.did{font:600 15px var(--ui);text-decoration:none;padding-top:2px;font-variant-numeric:tabular-nums}
.choice{font-size:16.5px}
.why{color:var(--ink-2);font-size:15.5px;margin-top:3px!important}
.qgroup h3{font-size:18px;margin:22px 0 6px}
.qgroup ul{margin:0;padding-left:22px;max-width:72ch}
.qgroup li{margin:4px 0}
.qgroup li.uncovered{color:var(--warn)}
.pill{font:600 13px var(--ui);padding:2px 8px;border-radius:3px;border:1px solid currentColor}
.empty{font-family:var(--ui);color:var(--ink-2);padding:24px 0}
.foot{margin-top:80px;padding-top:18px;border-top:1px solid var(--rule);font:14px var(--ui);color:var(--ink-2);max-width:72ch}

@media (max-width:1100px){.rubric{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:900px){
:root{--side:0px}
.app{display:block}
.side{position:sticky;top:0;height:auto;max-height:100vh;z-index:5;border-right:0;border-bottom:1px solid var(--rule);padding:10px 16px}
.side-top{margin:0}
.menu{display:inline-flex}
.side .search,.side nav{display:none}
.side.open .search,.side.open nav{display:block}
.side.open{padding-bottom:20px;overflow:auto}
.side.open .search{margin-top:14px}
main{padding:28px 18px 60px}
.facts{grid-template-columns:repeat(2,minmax(0,1fr))}
.facts div{border-right:1px solid var(--rule)!important;border-bottom:1px solid var(--rule)!important}
.facts div:nth-child(2n){border-right:0!important}
.facts div:nth-last-child(-n+2){border-bottom:0!important}
.titleblock{padding:22px 20px 18px}
.facts{margin:20px -20px -18px}
.facts div{padding-left:20px}
.ph-head{grid-template-columns:1fr}
.verdict{text-align:left;display:flex;align-items:baseline;gap:12px}
.v-num{font-size:34px}
.rubric{grid-template-columns:repeat(2,minmax(0,1fr))}
.bar-v{font-size:11px}
.plot{height:200px}
.issue{grid-template-columns:1fr}
.sev{width:fit-content;padding:2px 8px}
}
@media print{
.side,.skip,#toggle-debates,.copy{display:none!important}
.app{display:block}
body{background:#fff;font-size:11pt}
main{padding:0;max-width:none}
.phase{break-inside:auto;page-break-before:always}
.debate{display:none}
a{color:inherit;text-decoration:none}
.code pre{max-height:none;white-space:pre-wrap}
}
"""

JS = r"""
(function(){
var root=document.documentElement;
var themeBtn=document.getElementById('theme');
themeBtn.addEventListener('click',function(){
  var dark=root.dataset.theme?root.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme=dark?'light':'dark';
  try{localStorage.setItem('claudex-theme',root.dataset.theme)}catch(e){}
});
var side=document.getElementById('side'),menu=document.getElementById('menu');
menu.addEventListener('click',function(){
  var open=side.classList.toggle('open');menu.setAttribute('aria-expanded',open);
});
document.querySelectorAll('#nav a').forEach(function(a){a.addEventListener('click',function(){
  if(side.classList.contains('open')){side.classList.remove('open');menu.setAttribute('aria-expanded','false')}
})});

// Search: matches the full text of phases, decisions and questions, and
// mirrors the phase matches in the contents list.
var q=document.getElementById('q'),noMatch=document.getElementById('no-match'),hint=document.querySelector('.hint');
var hintText=hint.innerHTML;
function index(sel){return Array.prototype.map.call(document.querySelectorAll(sel),function(el){
  return {el:el,text:(el.dataset.search+' '+el.textContent).toLowerCase()}})}
var phases=index('article.phase'),decs=index('.dec-list li'),qs=index('.qgroup li');
var navItems={};document.querySelectorAll('.phase-nav li').forEach(function(li){
  navItems[li.querySelector('a').getAttribute('href').slice(1)]=li});
function count(n,w){return n+' '+w+(n===1?'':'s')}
function filter(list,term){var n=0;list.forEach(function(it){
  var hit=!term||it.text.indexOf(term)>-1;it.el.hidden=!hit;if(hit)n++});return n}
function run(){
  var term=q.value.trim().toLowerCase();
  var np=filter(phases,term),nd=filter(decs,term),nq=filter(qs,term);
  phases.forEach(function(it){var li=navItems[it.el.id];if(li)li.hidden=it.el.hidden});
  document.querySelectorAll('.dgroup,.qgroup').forEach(function(g){
    g.hidden=!!term&&!g.querySelector('li:not([hidden])')});
  noMatch.hidden=!(term&&np+nd+nq===0);
  hint.innerHTML=term?(count(np,'phase')+', '+count(nd,'decision')+', '+count(nq,'question')+' match'):hintText;
}
q.addEventListener('input',run);
document.getElementById('clear').addEventListener('click',function(){q.value='';run();q.focus()});
document.addEventListener('keydown',function(e){
  if(e.key==='/'&&document.activeElement!==q&&!/input|textarea/i.test(document.activeElement.tagName)){
    e.preventDefault();if(innerWidth<=900&&!side.classList.contains('open'))menu.click();q.focus();
  }
  if(e.key==='Escape'&&document.activeElement===q){q.value='';run();q.blur()}
});

// Open or close every debate record at once.
var tog=document.getElementById('toggle-debates'),allOpen=false;
if(tog)tog.addEventListener('click',function(){
  allOpen=!allOpen;
  document.querySelectorAll('details.debate').forEach(function(d){d.open=allOpen});
  tog.textContent=allOpen?'Close every debate':'Open every debate';
});

// Copy buttons on code blocks.
document.querySelectorAll('.code .copy').forEach(function(b){b.addEventListener('click',function(){
  var code=b.closest('.code').querySelector('code').textContent;
  var done=function(){var t=b.textContent;b.textContent='Copied';setTimeout(function(){b.textContent=t},1400)};
  if(navigator.clipboard)navigator.clipboard.writeText(code).then(done,function(){});
  else{var ta=document.createElement('textarea');ta.value=code;document.body.appendChild(ta);ta.select();
  try{document.execCommand('copy');done()}catch(e){}ta.remove();}
})});

// Mark the phase being read in the contents list.
var links={};document.querySelectorAll('.phase-nav a').forEach(function(a){links[a.getAttribute('href').slice(1)]=a});
if('IntersectionObserver' in window){
  var io=new IntersectionObserver(function(es){es.forEach(function(en){
    if(en.isIntersecting){Object.values(links).forEach(function(a){a.removeAttribute('aria-current')});
    var a=links[en.target.id];if(a)a.setAttribute('aria-current','true');}
  })},{rootMargin:'-20% 0px -70% 0px'});
  document.querySelectorAll('article.phase').forEach(function(s){io.observe(s)});
}
})();
"""

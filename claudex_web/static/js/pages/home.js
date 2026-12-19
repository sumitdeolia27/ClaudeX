// Home: the headline argues with itself, then you start a run.

import { api } from "../api.js";
import { coverSVG } from "../cover.js";
import { $, $$, el, esc, reduceMotion, seg, segValue, toast, wireSegs, score, STAGE_LABEL } from "../ui.js";

// Each act: Claude's draft, GPT's margin note, Claude's revision, the score.
const ACTS = [
  {
    draft: "Build a habit app.",
    note: ["Too vague.", "For whom? Which platform? Offline?"],
    revision: "Offline habit tracker for night-shift nurses.",
    score: 91,
  },
  {
    draft: "Make a fast game.",
    note: ["Fast how?", "No frame budget, no input latency target."],
    revision: "60 fps browser shooter, input under 50 ms.",
    score: 88,
  },
  {
    draft: "Add AI to search.",
    note: ["Unfalsifiable.", "Which metric moves, and by how much?"],
    revision: "Semantic search that lifts click-through 15%.",
    score: 86,
  },
];

const EXAMPLES = [
  "A browser-based 2D arcade space shooter",
  "A CLI that keeps dotfiles in sync across three laptops",
  "A recipe recommender that learns from what you cooked",
  "An inventory dashboard for a two-person bakery",
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function heroHTML() {
  return `
  <section class="hero wrap">
   <div class="hero-split">
    <div class="hero-copy">
    <span class="pill"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9z"/></svg>Claude &#8644; GPT &middot; cross-vendor debate</span>
    <h1 class="argument" id="argument" aria-label="Two models argue your idea into a blueprint.">
      <span class="line draft" aria-hidden="true"><span class="draft-text"></span><span class="strike"></span>
        <span class="margin-note"><b></b><span class="note-text"></span></span></span>
      <span class="line revision" aria-hidden="true"><span class="rev-text"></span><span class="caret"></span></span>
    </h1>
    <div class="stamp" id="stamp" aria-hidden="true"></div>
    <p class="hero-lede"><strong class="who-claude">Claude</strong> drafts, <strong class="who-gpt">GPT</strong> attacks the draft, the author revises and the other vendor scores it. Every phase, from requirements to deployment. What survives becomes your blueprint, and then your product.</p>
    </div>
    <div class="stage3d" aria-hidden="true">
      <div class="term3d"><div class="term-bar"><i></i><i></i><i></i><b>live debate &mdash; phase 01</b></div>
        <div class="term-code" id="term-code"></div></div>
      <div class="stage-glow"></div>
    </div>
   </div>

    <form class="composer" id="composer" autocomplete="off">
      <label class="vis-hidden" for="idea">Describe your project in one line</label>
      <textarea class="idea" id="idea" name="idea" rows="2" placeholder="Describe your project in one line" maxlength="2000"></textarea>
      <div class="composer-row">
        <div class="opt">Models ${seg("via", [["auto", "Auto"], ["cli", "Subscriptions"], ["api", "API keys"], ["offline", "Offline mock"]], "auto", "Which models to use")}</div>
        <div class="opt">Rounds ${seg("rounds", [["1", "1"], ["2", "2"], ["3", "3"]], "2", "Debate rounds per phase")}</div>
        <div class="opt">Quality ${seg("quality", [["economy", "Economy"], ["max", "Max"]], "economy", "Quality")}</div>
      </div>
      <div class="composer-advanced" id="advanced">
        <div><label class="field-label" for="constraints">Constraints</label>
          <input type="text" id="constraints" name="constraints" placeholder="Solo dev, 6 weeks, no paid services" maxlength="2000"></div>
        <div><label class="field-label" for="name">Run name</label>
          <input type="text" id="name" name="name" placeholder="Taken from the idea if empty" maxlength="80"></div>
      </div>
      <div class="composer-foot">
        <div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">
          <label class="switch"><input type="checkbox" id="build-after"> Build the product when the blueprint passes</label>
          <button type="button" class="btn btn-ghost btn-sm" id="toggle-adv" aria-expanded="false">Add constraints</button>
        </div>
        <button class="btn btn-primary" type="submit" id="start">Start the debate</button>
      </div>
      <div class="examples" aria-label="Example ideas">
        ${EXAMPLES.map((x) => `<button type="button" class="example">${esc(x)}</button>`).join("")}
      </div>
    </form>
  </section>`;
}

async function playArgument(root, alive) {
  const h1 = $("#argument", root);
  const stamp = $("#stamp", root);
  const draftText = $(".draft-text", h1), revText = $(".rev-text", h1);
  const noteHead = $(".margin-note b", h1), noteText = $(".note-text", h1);
  const term = $("#term-code", root);
  const line = (html) => { if (!term) return; $$(".tcaret", term).forEach((c) => c.remove()); term.insertAdjacentHTML("beforeend", html + '<span class="tcaret"></span>\n'); };
  const termStart = (act) => { if (!term) return; term.innerHTML = ""; line('<span class="c-d">$</span> python -m claudex run <span class="c-s">--via cli</span>'); line('<span class="c-d">mode:</span> <span class="c-t">cross-vendor</span> - authorship alternates'); line(""); line('<span class="c-p">phase 01</span>  Problem Definition'); line(`  <span class="c-p">claude</span>  propose   <span class="c-s">"${esc(act.draft)}"</span>`); };
  const type = async (node, text, speed) => {
    node.textContent = "";
    for (const ch of text) {
      if (!alive()) return;
      node.textContent += ch;
      await sleep(speed);
    }
  };

  if (reduceMotion()) {
    const act = ACTS[0];
    draftText.textContent = act.draft; revText.textContent = act.revision;
    noteHead.textContent = act.note[0]; noteText.textContent = act.note[1];
    h1.classList.add("struck");
    stamp.textContent = `Judged ${act.score}/100, accepted`; stamp.classList.add("on");
    termStart(act);
    line(`  <span class="c-t">gpt   </span>  critique  <span class="c-r">${esc(act.note.join(" "))}</span>`);
    line(`  <span class="c-p">claude</span>  revise    <span class="c-s">"${esc(act.revision)}"</span>`);
    line(`  <span class="c-t">gpt   </span>  judge     score <span class="c-k">${act.score}/100</span> -> <span class="c-ok">ACCEPT</span>`);
    return;
  }

  for (let i = 0; alive(); i = (i + 1) % ACTS.length) {
    const act = ACTS[i];
    h1.classList.remove("struck"); stamp.classList.remove("on");
    revText.textContent = ""; noteHead.textContent = act.note[0]; noteText.textContent = act.note[1];
    await type(draftText, act.draft, 55);
    termStart(act);
    await sleep(700);
    if (!alive()) return;
    h1.classList.add("struck");
    line(`  <span class="c-t">gpt   </span>  critique  <span class="c-r">${esc(act.note.join(" "))}</span>`);
    await sleep(1100);
    await type(revText, act.revision, 38);
    line(`  <span class="c-p">claude</span>  revise    <span class="c-s">"${esc(act.revision)}"</span>`);
    await sleep(350);
    if (!alive()) return;
    line(`  <span class="c-t">gpt   </span>  judge     score <span class="c-k">${act.score}/100</span> -> <span class="c-ok">ACCEPT</span>`);
    stamp.textContent = `Judged ${act.score}/100, accepted`;
    stamp.classList.add("on");
    await sleep(3600);
  }
}

function tickerHTML(phases) {
  const items = phases.map((p) =>
    `<div class="ticker-item ${p.profile === "deep" ? "deep" : ""}"><span>${String(p.id).padStart(2, "0")}</span>${esc(p.title)}</div>`).join("");
  return `<div class="ticker" aria-label="The phases a project is argued through"><div class="ticker-track">${items}${items}</div></div>`;
}

const MOVES_HTML = `
  <section class="section wrap" aria-labelledby="moves-title">
    <div class="section-head"><div>
      <span class="eyebrow">The loop</span><h2 class="h2" id="moves-title">How one phase is <em>argued</em></h2>
      <p>The critic is always the other vendor. A model reviewing its own work tends to agree with itself.</p>
    </div></div>
    <ol class="moves" style="list-style:none;padding:0;margin:0">
      <li class="move c"><div class="move-num"></div><h3>Propose</h3><p>The author writes the section against a checklist and every earlier decision.</p><span class="who">Author, e.g. Claude</span></li>
      <li class="move g"><div class="move-num"></div><h3>Critique</h3><p>The other vendor attacks it: gaps, contradictions, things that will not ship.</p><span class="who">Critic, e.g. GPT</span></li>
      <li class="move c"><div class="move-num"></div><h3>Revise</h3><p>The author answers every point and rewrites. Unresolved items go to open questions.</p><span class="who">Author again</span></li>
      <li class="move g"><div class="move-num"></div><h3>Judge</h3><p>Scored on coverage, specificity, consistency, feasibility and risk. Below 80, it goes another round.</p><span class="who">Critic as judge</span></li>
    </ol>
  </section>`;

function runCard(r) {
  const stage = r.offline ? "mock" : r.stage;
  const label = r.offline ? "Offline mock" : STAGE_LABEL[r.stage] || r.stage;
  const pct = r.phases_total ? (100 * r.phases_done) / r.phases_total : 0;
  return `<a class="run-card" href="#/run/${esc(r.slug)}">
    <div class="run-cover">${coverSVG(r)}
      <span class="tag badge ${esc(stage)}">${esc(label)}</span>
      ${r.active_job ? '<span class="tag busy"><span class="dot live"></span>Running</span>' : ""}
    </div>
    <div class="run-meta"><h3>${esc(r.name)}</h3><span class="kind">${esc(r.project_type)}</span></div>
    <div class="run-progress"><div class="bar"><i style="width:${pct}%"></i></div>
      <span>${r.phases_done}/${r.phases_total} accepted</span><span>avg ${score(r.avg_score)}</span></div>
  </a>`;
}
export { runCard };

export async function mount(view) {
  let alive = true;
  view.append(el(`<div>${heroHTML()}<div id="ticker-slot"></div>${MOVES_HTML}
    <section class="section wrap" aria-labelledby="recent-title">
      <div class="section-head"><div><span class="eyebrow">Your work</span><h2 class="h2" id="recent-title">Recent <em>runs</em></h2>
        <p>Runs live in the <code>runs/</code> folder, shared with the CLI edition.</p></div>
        <a class="btn btn-sm" href="#/runs">All runs</a></div>
      <div class="gallery" id="recent"><div class="skel" style="height:260px"></div><div class="skel" style="height:260px"></div><div class="skel" style="height:260px"></div></div>
    </section></div>`));

  const form = $("#composer", view);
  wireSegs(form);
  playArgument(view, () => alive);

  $$(".example", form).forEach((b) => b.addEventListener("click", () => {
    const idea = $("#idea", form);
    idea.value = b.textContent;
    idea.focus();
  }));
  $("#toggle-adv", form).addEventListener("click", (e) => {
    const open = $("#advanced", form).classList.toggle("open");
    e.currentTarget.setAttribute("aria-expanded", String(open));
    e.currentTarget.textContent = open ? "Hide constraints" : "Add constraints";
    if (open) $("#constraints", form).focus();
  });
  $("#idea", form).addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) form.requestSubmit();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const idea = $("#idea", form).value.trim();
    if (idea.split(/\s+/).length < 3) {
      toast("Describe the project in a few more words", "error");
      $("#idea", form).focus();
      return;
    }
    const btn = $("#start", form);
    btn.disabled = true; btn.textContent = "Starting";
    try {
      const res = await api.createRun({
        idea,
        name: $("#name", form).value.trim(),
        constraints: $("#constraints", form).value.trim(),
        start: true,
        action: $("#build-after", form).checked ? "pipeline" : "run",
        options: {
          via: segValue(form, "via"),
          rounds: Number(segValue(form, "rounds")),
          quality: segValue(form, "quality"),
        },
      });
      location.hash = `#/run/${res.slug}`;
    } catch (err) {
      toast(err.message, "error");
      btn.disabled = false; btn.textContent = "Start the debate";
    }
  });

  api.phases().then(({ phases }) => {
    if (alive) $("#ticker-slot", view).innerHTML = tickerHTML(phases);
  }).catch(() => {});

  api.runs().then(({ runs }) => {
    if (!alive) return;
    const host = $("#recent", view);
    host.innerHTML = runs.length
      ? runs.slice(0, 6).map(runCard).join("")
      : `<div class="empty" style="grid-column:1/-1"><h3>No runs yet</h3><p>Describe a project above. With no models set up, the offline mock shows the whole flow for free.</p></div>`;
  }).catch((err) => { if (alive) $("#recent", view).innerHTML = `<div class="empty" style="grid-column:1/-1">${esc(err.message)}</div>`; });

  return () => { alive = false; };
}

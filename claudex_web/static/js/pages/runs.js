// Runs gallery: every run in runs/, filterable by stage and searchable.

import { api } from "../api.js";
import { $, el, esc, seg, wireSegs } from "../ui.js";
import { runCard } from "./home.js";

export async function mount(view) {
  let alive = true;
  let all = [];
  let stage = "all";
  let query = "";

  view.append(el(`<div class="wrap">
    <header class="page-head">
      <h1>Runs</h1>
      <p>Every project ClaudeX has argued, from either edition. Open one to watch it live, read the blueprint or browse the product.</p>
    </header>
    <div class="section-head">
      <div class="toolbar">
        ${seg("stage", [["all", "All"], ["debating", "Debating"], ["blueprint", "Blueprint ready"], ["built", "Built"], ["mock", "Offline mock"]], "all", "Filter by stage")}
      </div>
      <div class="toolbar">
        <label class="vis-hidden" for="run-search">Search runs</label>
        <input type="search" id="run-search" placeholder="Search by name or idea">
        <a class="btn btn-primary btn-sm" href="#/">New run</a>
      </div>
    </div>
    <div class="gallery" id="gallery"><div class="skel" style="height:260px"></div><div class="skel" style="height:260px"></div><div class="skel" style="height:260px"></div></div>
  </div>`));

  const render = () => {
    const q = query.toLowerCase();
    const shown = all.filter((r) => {
      const st = r.offline ? "mock" : r.stage;
      if (stage !== "all" && st !== stage) return false;
      return !q || `${r.name} ${r.brief} ${r.project_type}`.toLowerCase().includes(q);
    });
    const host = $("#gallery", view);
    if (!all.length) {
      host.innerHTML = `<div class="empty" style="grid-column:1/-1"><h3>No runs yet</h3>
        <p>Start one from the home page, or from a terminal with <code>python -m claudex init "your idea"</code>.</p>
        <a class="btn btn-primary" href="#/">Start a run</a></div>`;
    } else if (!shown.length) {
      host.innerHTML = '<div class="empty" style="grid-column:1/-1"><h3>Nothing matches</h3><p>Clear the search or pick another stage.</p></div>';
    } else {
      host.innerHTML = shown.map(runCard).join("");
    }
  };

  wireSegs(view, (_name, value) => { stage = value; render(); });
  $("#run-search", view).addEventListener("input", (e) => { query = e.target.value; render(); });

  const load = async () => {
    try {
      all = (await api.runs()).runs;
      if (alive) render();
    } catch (err) {
      if (alive) $("#gallery", view).innerHTML = `<div class="empty" style="grid-column:1/-1">${esc(err.message)}</div>`;
    }
  };
  await load();
  // Keep "Running" badges honest while jobs move.
  const timer = setInterval(() => { if (all.some((r) => r.active_job)) load(); }, 4000);
  return () => { alive = false; clearInterval(timer); };
}

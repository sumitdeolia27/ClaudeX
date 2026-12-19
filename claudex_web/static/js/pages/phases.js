// The phase catalog: what a project is argued through, in order.

import { api } from "../api.js";
import { $, el, esc, seg, wireSegs } from "../ui.js";

const PROFILE_NOTE = {
  deep: "Hardest thinking, top-tier models",
  standard: "Balanced tier",
  light: "Cheapest tier",
};

export async function mount(view) {
  view.append(el(`<div class="wrap">
    <header class="page-head">
      <h1>Phases</h1>
      <p>Every run walks these phases in dependency order. Before spending anything, ClaudeX profiles the idea and drops the ones that do not apply, so a CLI tool never argues about its UI.</p>
    </header>
    <div class="section-head">${seg("profile", [["all", "All"], ["deep", "Deep"], ["standard", "Standard"], ["light", "Light"]], "all", "Filter by profile")}
      <span class="muted" id="count"></span></div>
    <div class="library" id="library"><div class="skel" style="height:200px"></div><div class="skel" style="height:200px"></div></div>
  </div>`));

  let phases = [];
  let filter = "all";
  const render = () => {
    const shown = phases.filter((p) => filter === "all" || p.profile === filter);
    $("#count", view).textContent = `${shown.length} of ${phases.length} phases`;
    $("#library", view).innerHTML = shown.map((p) => `
      <article class="panel phase-card">
        <div class="top"><span class="num">${String(p.id).padStart(2, "0")}</span>
          <span class="profile ${esc(p.profile)}" title="${esc(PROFILE_NOTE[p.profile] || "")}">${esc(p.profile)}</span></div>
        <h3>${esc(p.title)}</h3>
        <p>${esc(p.goal)}</p>
        <span class="deps">${p.depends_on.length ? `Reads phases ${p.depends_on.join(", ")}` : "Starts from the brief alone"}</span>
        ${p.checklist.length ? `<details><summary>${p.checklist.length} checklist items</summary>
          <ul>${p.checklist.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></details>` : ""}
      </article>`).join("");
  };
  wireSegs(view, (_n, v) => { filter = v; render(); });
  try {
    phases = (await api.phases()).phases;
    render();
  } catch (err) {
    $("#library", view).innerHTML = `<div class="empty">${esc(err.message)}</div>`;
  }
}

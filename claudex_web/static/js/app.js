// App shell: hash router, the readiness strip, and page lifecycle.

import { api } from "./api.js";
import { $, $$, esc } from "./ui.js";
import * as home from "./pages/home.js";
import * as runs from "./pages/runs.js";
import * as run from "./pages/run.js";
import * as phases from "./pages/phases.js";
import * as setup from "./pages/setup.js";

const routes = [
  [/^#?\/?$/, home, "home"],
  [/^#\/runs\/?$/, runs, "runs"],
  [/^#\/run\/([a-z0-9-]+)\/?$/, run, "runs"],
  [/^#\/phases\/?$/, phases, "phases"],
  [/^#\/setup\/?$/, setup, "setup"],
];

let cleanup = null;
export const state = { setup: null };

async function navigate() {
  const hash = location.hash || "#/";
  const match = routes.find(([re]) => re.test(hash)) || routes[0];
  const [re, page, nav] = match;
  const params = hash.match(re)?.slice(1) || [];
  const view = $("#view");

  const swap = async () => {
    if (cleanup) { try { cleanup(); } catch { /* page already gone */ } }
    cleanup = null;
    view.innerHTML = "";
    $$("[data-nav]").forEach((a) => {
      if (a.dataset.nav === nav) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const pending = page.mount(view, ...params);
    window.scrollTo({ top: 0, behavior: "instant" });
    cleanup = (await pending) || null;
  };

  if (document.startViewTransition && document.visibilityState === "visible"
      && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const t = document.startViewTransition(swap);
    t.ready.catch(() => {});
    t.finished.catch(() => {});
  } else {
    await swap();
  }
}

async function loadStrip() {
  const strip = $("#strip");
  try {
    const s = await api.setup();
    state.setup = s;
    const v = s.vendors || {};
    const piece = (key) => {
      const info = v[key] || {};
      const via = [info.cli && "CLI", info.api_key && "API key"].filter(Boolean).join(" + ");
      return `<span><span class="dot ${via ? `on-${key}` : ""}"></span>${key === "claude" ? "Claude" : "GPT"} ${via ? esc(via) : "not set up"}</span>`;
    };
    strip.innerHTML = `${piece("claude")}${piece("gpt")}<span>${esc(s.verdict)}</span><a href="#/setup">Check setup</a>`;
  } catch {
    strip.innerHTML = '<span><span class="dot"></span>Cannot reach the Studio server</span>';
  }
}

window.addEventListener("hashchange", navigate);
$("[data-new]").addEventListener("click", (e) => {
  if (location.hash === "" || location.hash === "#/") {
    e.preventDefault();
    $("#idea")?.focus();
  }
});
loadStrip();
navigate();

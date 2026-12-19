// One run: the live debate theater, every phase, the blueprint, the product.

import { api, streamJob } from "../api.js";
import {
  $, $$, el, esc, icon, toast, copy, seg, segValue, wireSegs, tabThumb, countUp,
  ringSVG, setRing, rubricHTML, score, money, num, seconds, ago, vendorName, reduceMotion,
  STAGE_LABEL,
} from "../ui.js";

const ROLES = ["propose", "critique", "revise", "judge"];
const ROLE_ICON = { propose: "pen", critique: "slash", revise: "redo", judge: "gavel" };
const TABS = [
  ["phases", "Phases"], ["blueprint", "Blueprint"], ["product", "Product"],
  ["activity", "Activity"], ["cost", "Cost"], ["report", "Report"],
];

export async function mount(view, slug) {
  let alive = true;
  let data = null;
  let job = null;
  let closeStream = null;
  let pollTimer = null;
  let tab = "phases";
  const log = [];
  const live = { phase: null, title: "", author: null, critic: null, role: null, done: new Set(), labels: {}, score: null, status: "" };

  view.append(el(`<div class="wrap run-page">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="#/runs">Runs</a> / <span id="crumb">${esc(slug)}</span></nav>
    <div class="run-layout">
      <div class="run-main">
        <section class="panel theater" id="theater" aria-labelledby="theater-title">
          <div class="theater-head">
            <h2 id="theater-title">Debate</h2>
            <span class="now" id="now" aria-live="polite">Loading</span>
          </div>
          <div class="stage">
            <div>
              <div class="nodes" id="nodes">
                <div class="wire"><i id="wire-fill"></i></div>
                ${ROLES.map((r) => `<div class="node" data-role="${r}"><div class="node-orb">${icon(ROLE_ICON[r])}</div>
                  <b>${r[0].toUpperCase() + r.slice(1)}</b><small></small></div>`).join("")}
              </div>
              <div id="rubric"></div>
            </div>
            ${ringSVG("ring")}
          </div>
          <div class="rail-wrap"><div class="rail" id="rail" aria-label="Phases of this run"></div></div>
        </section>
        <div class="tabs" role="tablist" id="tabs">
          ${TABS.map(([k, t]) => `<button role="tab" data-tab="${k}" aria-selected="${k === tab}">${t}</button>`).join("")}
        </div>
        <div class="tab-body" id="tab-body" role="tabpanel"></div>
      </div>
      <aside class="panel side" id="side" aria-label="Run details and actions">
        <div class="skel" style="height:300px"></div>
      </aside>
    </div>
  </div>`));

  const theater = $("#theater", view);

  // ------------------------------------------------------------- data --

  async function refresh() {
    try {
      data = await api.run(slug);
    } catch (err) {
      if (!alive) return;
      if (err.status === 404) {
        view.innerHTML = `<div class="wrap"><div class="empty" style="margin-top:60px"><h3>No run called ${esc(slug)}</h3>
          <p>It may have been deleted from the runs folder.</p><a class="btn btn-primary" href="#/runs">All runs</a></div></div>`;
      } else toast(err.message, "error");
      return;
    }
    if (!alive) return;
    $("#crumb", view).textContent = data.name;
    renderSide();
    renderRail();
    if (!live.phase) showResting();
    if (tab === "phases" || tab === "cost") renderTab();
    if (data.active_job && (!job || job.id !== data.active_job.id)) attach(data.active_job);
  }

  // ------------------------------------------------------------ side ---

  function primaryAction() {
    const pending = data.phases.filter((p) => p.status !== "accepted").length;
    if (pending) {
      const fresh = data.phases.every((p) => p.status === "pending");
      return { action: "run", label: fresh ? `Debate all ${pending} phases` : `Debate ${pending} remaining phases`, icon: "play" };
    }
    if (data.product.status !== "complete") return { action: "make", label: "Build the product", icon: "build" };
    return { action: "build", label: "Reassemble the blueprint", icon: "doc" };
  }

  function cliCommand(action, opts) {
    const via = opts.via === "offline" ? "--offline" : `--via ${opts.via}`;
    if (action === "run") return `python -m claudex run --run ${slug} ${via} --rounds ${opts.rounds} --quality ${opts.quality}${opts.force ? " --force" : ""} --yes`;
    if (action === "make") return `python -m claudex make --run ${slug} ${via} --quality ${opts.quality} --yes`;
    return `python -m claudex build --run ${slug}${opts.via === "offline" ? " --offline" : ""}`;
  }

  function options() {
    const side = $("#side", view);
    return {
      via: segValue(side, "via") || "auto",
      rounds: Number(segValue(side, "rounds") || 2),
      quality: segValue(side, "quality") || "economy",
      force: $("#opt-force", side)?.checked || false,
    };
  }

  let sideBuilt = false;
  function renderSide() {
    const side = $("#side", view);
    const d = data;
    const stage = d.offline ? "mock" : d.stage;
    const head = `
      <div class="tags"><span class="tag ${esc(stage)}">${esc(d.offline ? "Offline mock" : STAGE_LABEL[d.stage])}</span>
        <span class="tag">${esc(d.project_type)}</span></div>
      <div><h1>${esc(d.name)}</h1></div>
      <div><p class="brief">${esc(d.brief)}</p>${d.constraints ? `<p class="constraints">Constraints: ${esc(d.constraints)}</p>` : ""}</div>
      <div class="stats">
        <div class="stat"><b data-count="${d.phases_done}">0</b><span>of ${d.phases_total} phases accepted</span></div>
        <div class="stat"><b data-count="${d.avg_score ?? ""}">--</b><span>average score</span></div>
        <div class="stat"><b data-count="${d.totals.calls}">0</b><span>model calls</span></div>
        <div class="stat"><b>${d.totals.cost ? money(d.totals.cost) : "$0"}</b><span>${d.offline ? "forecast, nothing spent" : "spent"}</span></div>
      </div>`;
    if (!sideBuilt) {
      side.innerHTML = `<div id="side-head"></div>
        <div class="actions" id="actions"></div>
        <details class="more"><summary>Options</summary>
          <div class="opts">
            <div class="opt-row">Models ${seg("via", [["auto", "Auto"], ["cli", "Subs"], ["api", "API"], ["offline", "Mock"]], d.offline ? "offline" : "auto", "Which models")}</div>
            <div class="opt-row">Rounds ${seg("rounds", [["1", "1"], ["2", "2"], ["3", "3"]], "2", "Rounds")}</div>
            <div class="opt-row">Quality ${seg("quality", [["economy", "Economy"], ["max", "Max"]], "economy", "Quality")}</div>
            <label class="switch"><input type="checkbox" id="opt-force"> Redo phases that already passed</label>
          </div>
        </details>
        <div id="side-cmd"></div>
        <div id="side-files"></div>`;
      wireSegs(side, () => renderCmd());
      $("#opt-force", side).addEventListener("change", () => renderCmd());
      sideBuilt = true;
    }
    $("#side-head", side).innerHTML = head;
    $$("[data-count]", side).forEach((b) => {
      const v = b.dataset.count;
      countUp(b, v === "" ? null : Number(v));
    });
    renderActions();
    renderCmd();
    $("#side-files", side).innerHTML = `<div class="actions"><div class="row">
      ${d.files["blueprint.md"] ? `<a class="btn btn-sm btn-ghost" href="/api/runs/${esc(slug)}/raw/blueprint.md">${icon("down")}blueprint.md</a>` : ""}
      ${d.files["report.html"] ? `<a class="btn btn-sm btn-ghost" href="/runs/${esc(slug)}/report.html" target="_blank" rel="noopener">${icon("ext")}Report</a>` : ""}
    </div></div>`;
  }

  function renderActions() {
    const host = $("#actions", view);
    if (!host || !data) return;
    if (job && !job.done) {
      const last = [...log].reverse().find((e) => ["step", "head", "ok", "warn"].includes(e.kind));
      host.innerHTML = `<div class="job running" aria-live="polite">
        <div class="job-top"><span class="spinner"></span><span class="grow">${esc(actionName(job.action))} running</span>
          <button class="btn btn-sm btn-danger" id="cancel" ${job.cancel_requested ? "disabled" : ""}>${icon("stop")}${job.cancel_requested ? "Stopping" : "Stop"}</button></div>
        <p>${esc(last ? last.text : "Starting")}</p></div>`;
      $("#cancel", host).addEventListener("click", cancel);
      return;
    }
    const p = primaryAction();
    const secondary = [];
    if (p.action !== "build" && data.phases.some((x) => x.status !== "pending")) secondary.push(["build", "Reassemble blueprint", "doc"]);
    if (p.action === "run") secondary.push(["pipeline", "Debate, then build", "layers"]);
    if (p.action === "build") secondary.push(["make", "Rebuild product", "build"]);
    host.innerHTML = `
      ${job && job.done && job.status !== "succeeded" ? `<div class="job ${esc(job.status)}"><div class="job-top">${esc(actionName(job.action))} ${esc(job.status)}</div><p>${esc(job.error || "")}</p></div>` : ""}
      <button class="btn btn-primary" data-act="${p.action}">${icon(p.icon)}${esc(p.label)}</button>
      ${secondary.length ? `<div class="row">${secondary.map(([a, l, i]) => `<button class="btn btn-sm" data-act="${a}">${icon(i)}${esc(l)}</button>`).join("")}</div>` : ""}`;
    $$("[data-act]", host).forEach((b) => b.addEventListener("click", () => start(b.dataset.act)));
  }

  function renderCmd() {
    const host = $("#side-cmd", view);
    if (!host || !data) return;
    const cmd = job && !job.done && job.commands ? job.commands.join(" && ").replace(/^claudex /, "python -m claudex ").replace(/&& claudex /g, "&& python -m claudex ")
      : cliCommand(primaryAction().action, options());
    host.innerHTML = `<span class="field-label">Same thing in the CLI edition</span>
      <div class="cmd"><code>${esc(cmd)}</code><button class="icon-btn" aria-label="Copy command">${icon("copy")}</button></div>`;
    $("button", host).addEventListener("click", () => copy(cmd));
  }

  const actionName = (a) => ({ run: "Debate", build: "Assembly", make: "Product build", pipeline: "Debate and build" }[a] || a);

  // ------------------------------------------------------------- jobs ---

  async function start(action) {
    const opts = options();
    if (action === "make" && data.phases.some((p) => p.status !== "accepted")) {
      toast("The blueprint has phases that did not pass yet. Debate them first.", "error");
      return;
    }
    try {
      const res = await api.startJob(slug, action, opts);
      log.length = 0;
      attach(res.job);
      toast(`${actionName(action)} started`);
    } catch (err) { toast(err.message, "error"); }
  }

  async function cancel() {
    if (!job) return;
    try { job = (await api.cancel(job.id)).job; renderActions(); } catch (err) { toast(err.message, "error"); }
  }

  function attach(summary) {
    if (closeStream) closeStream();
    job = { ...summary, done: ["succeeded", "failed", "cancelled"].includes(summary.status) };
    log.length = 0;
    resetLive();
    theater.classList.add("live");
    renderActions(); renderCmd();
    if (tab === "activity") renderTab();
    closeStream = streamJob(job.id, {
      onLog: (e) => { log.push(e); onEvent(e); },
      onEnd: (s) => finish(s),
    });
    clearInterval(pollTimer);
    pollTimer = setInterval(() => { if (alive) refresh(); }, 3000);
  }

  function finish(summary) {
    clearInterval(pollTimer);
    theater.classList.remove("live");
    if (summary) job = { ...summary, done: true };
    else if (job) job = { ...job, done: true, status: job.status === "running" ? "failed" : job.status };
    live.role = null;
    paintNodes();
    if (job) {
      const msg = { succeeded: `${actionName(job.action)} finished`, cancelled: "Stopped. Finished phases are saved.", failed: job.error || "The job failed - see Activity" }[job.status];
      if (msg) toast(msg, job.status === "failed" ? "error" : "info");
    }
    refresh();
    if (tab !== "phases" && tab !== "cost") renderTab();
  }

  // --------------------------------------------------------- theater ---

  function resetLive() {
    Object.assign(live, { phase: null, title: "", author: null, critic: null, role: null, done: new Set(), labels: {}, score: null, status: "" });
    paintNodes();
  }

  function onEvent(e) {
    const t = e.text || "";
    let m;
    if (e.kind === "head" && (m = t.match(/Phase (\d+): (.+?)\s+[([](\w+)[)\]]\s*$/))) {
      Object.assign(live, { phase: Number(m[1]), title: m[2], role: "propose", done: new Set(), labels: {}, score: null, status: "" });
      setNow(`Phase ${m[1]}: ${m[2]}`);
      setRing($("#ring", view), null, data?.accept_score || 80, "arguing");
      $("#rubric", view).innerHTML = "";
      renderRail();
    } else if (e.kind === "head" && /Profiling/i.test(t)) {
      setNow("Profiling the idea to pick the phases that apply");
    } else if (e.kind === "head" && /Building product/i.test(t)) {
      setNow("Building the product from the blueprint");
    } else if (e.kind === "step" && (m = t.match(/round (\d+)\/(\d+) - (\w+) writes, (\w+) attacks/))) {
      live.author = m[3]; live.critic = m[4];
      live.role = Number(m[1]) === 1 ? "propose" : "critique";
      live.done = new Set(Number(m[1]) === 1 ? [] : ["propose"]);
      setNow(`Phase ${live.phase}, round ${m[1]} of ${m[2]}: ${vendorName(m[3])} writes, ${vendorName(m[4])} attacks`);
    } else if (e.kind === "dim" && (m = t.match(/^(propose|critique|revise|judge|summarize)\s+(\S+)\s+(\S+)/))) {
      const role = m[1];
      if (ROLES.includes(role)) {
        live.done.add(role);
        live.labels[role] = m[3];
        const next = ROLES[ROLES.indexOf(role) + 1];
        live.role = next || null;
      }
    } else if (e.kind === "step" && (m = t.match(/score (\S+)\/100 -> (\w+)/))) {
      live.score = m[1] === "--" ? null : Number(m[1]);
      live.status = m[2];
      live.role = null;
      ROLES.forEach((r) => live.done.add(r));
      setRing($("#ring", view), live.score, data?.accept_score || 80, m[2].toLowerCase());
    } else if (e.kind === "step" && job && (job.action === "make" || job.action === "pipeline") && /^T\d+/.test(t)) {
      setNow(`Building ${t}`);
    } else if (e.kind === "end") {
      setNow(`Job ${t}`);
    }
    paintNodes();
    if (["step", "head", "ok", "warn", "err"].includes(e.kind)) renderActionsSoft();
    if (tab === "activity") appendLog(e);
  }

  let softTimer = null;
  function renderActionsSoft() {
    clearTimeout(softTimer);
    softTimer = setTimeout(() => { if (alive && job && !job.done) renderActions(); }, 150);
  }

  function setNow(text) { $("#now", view).textContent = text; }

  function paintNodes() {
    const vendorFor = { propose: live.author, revise: live.author, critique: live.critic, judge: live.critic };
    $$(".node", view).forEach((n) => {
      const role = n.dataset.role;
      n.dataset.vendor = vendorFor[role] || "";
      n.classList.toggle("active", live.role === role);
      n.classList.toggle("done", live.done.has(role));
      $("small", n).textContent = live.labels[role] || (vendorFor[role] ? vendorName(vendorFor[role]) : "");
    });
    const reached = ROLES.reduce((acc, r, i) => (live.done.has(r) ? i + 1 : acc), 0);
    $("#wire-fill", view).style.width = `${Math.min(100, (reached / (ROLES.length - 1)) * 100)}%`;
  }

  // When nothing is running, the theater shows the best or latest phase.
  function showResting() {
    const scored = data.phases.filter((p) => p.score !== null && p.score !== undefined);
    const latest = [...scored].sort((a, b) => (b.updated || "").localeCompare(a.updated || ""))[0];
    if (!latest) {
      setNow(data.phases_total ? `${data.phases_total} phases planned. Nothing argued yet.` : "Nothing argued yet.");
      setRing($("#ring", view), null, data.accept_score);
      $("#rubric", view).innerHTML = "";
      return;
    }
    Object.assign(live, { author: latest.author, critic: latest.critic, done: new Set(ROLES), role: null, labels: {} });
    paintNodes();
    setNow(`Last argued: phase ${latest.id}, ${latest.title}`);
    setRing($("#ring", view), latest.score, data.accept_score, latest.status === "accepted" ? "accepted" : "below the bar");
    $("#rubric", view).innerHTML = rubricHTML(latest.scores);
  }

  function renderRail() {
    const rail = $("#rail", view);
    if (!data) return;
    const keep = rail.scrollLeft;
    rail.innerHTML = data.phases.map((p) => {
      const cls = live.phase === p.id && job && !job.done ? "current" : p.status;
      return `<button class="chip ${esc(cls)}" data-phase="${p.id}">
        <span class="n">${String(p.id).padStart(2, "0")}</span>
        <span class="t">${esc(p.title)}</span>
        <span class="s"><span>${p.status === "pending" ? "waiting" : esc(p.status.replace("_", " "))}</span><b>${score(p.score)}</b></span></button>`;
    }).join("");
    rail.scrollLeft = keep;
    const current = $(".chip.current", rail);
    if (current) current.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", inline: "center", block: "nearest" });
    bendRail();
  }

  // Cards tilt away from the centre of the strip, like a curved wall.
  function bendRail() {
    const rail = $("#rail", view);
    if (!rail || reduceMotion()) return;
    const box = rail.getBoundingClientRect();
    const mid = box.left + box.width / 2;
    $$(".chip", rail).forEach((c) => {
      const r = c.getBoundingClientRect();
      const d = Math.max(-1, Math.min(1, (r.left + r.width / 2 - mid) / (box.width / 2)));
      c.style.setProperty("--ry", `${(-d * 38).toFixed(1)}deg`);
      c.style.setProperty("--tz", `${(-Math.abs(d) * 60).toFixed(0)}px`);
      c.style.setProperty("--op", (1 - Math.abs(d) * 0.45).toFixed(2));
    });
  }
  let bendQueued = false;
  $("#rail", view).addEventListener("scroll", () => {
    if (bendQueued) return;
    bendQueued = true;
    requestAnimationFrame(() => { bendQueued = false; bendRail(); });
  }, { passive: true });
  window.addEventListener("resize", bendRail);

  view.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-phase]");
    if (chip) openPhase(Number(chip.dataset.phase));
  });

  // ------------------------------------------------------------ tabs ---

  const tabsEl = $("#tabs", view);
  tabsEl.addEventListener("click", (e) => {
    const b = e.target.closest("[data-tab]");
    if (!b) return;
    tab = b.dataset.tab;
    $$("[data-tab]", tabsEl).forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    tabThumb(tabsEl);
    renderTab();
  });
  requestAnimationFrame(() => tabThumb(tabsEl));

  async function renderTab() {
    const body = $("#tab-body", view);
    if (!data) return;
    const render = { phases: tabPhases, blueprint: tabBlueprint, product: tabProduct, activity: tabActivity, cost: tabCost, report: tabReport }[tab];
    await render(body);
  }

  function tabPhases(body) {
    const dropped = data.plan?.dropped || [];
    body.innerHTML = `<div><div class="plist">${data.phases.map((p) => `
      <button class="prow" data-phase="${p.id}">
        <span class="pid">${String(p.id).padStart(2, "0")}</span>
        <span class="ptitle">${esc(p.title)}<small>${esc(p.goal)}</small></span>
        <span class="pvs">${p.author ? `${vendorName(p.author)} vs ${vendorName(p.critic)}` : `<span class="profile ${esc(p.profile)}">${esc(p.profile)}</span>`}</span>
        <span class="pstatus ${esc(p.status)}">${esc(p.status.replace("_", " "))}${p.rounds ? `, ${p.rounds} round${p.rounds > 1 ? "s" : ""}` : ""}</span>
        <span class="pscore">${score(p.score)}</span>
      </button>`).join("")}</div>
      ${dropped.length ? `<p class="muted" style="margin-top:22px;font-size:.9rem">Skipped for this ${esc(data.project_type)} project: ${dropped.map((d) => `${esc(d.title || `phase ${d.id}`)} (${esc(d.reason)})`).join("; ")}.</p>` : ""}</div>`;
  }

  async function tabBlueprint(body) {
    if (!data.files["blueprint.md"]) {
      body.innerHTML = `<div class="empty"><h3>No blueprint yet</h3><p>It is assembled after the debate. You can assemble what exists now.</p>
        <button class="btn btn-primary" id="assemble">${icon("doc")}Assemble the blueprint</button></div>`;
      $("#assemble", body).addEventListener("click", () => start("build"));
      return;
    }
    body.innerHTML = '<div class="skel" style="height:400px"></div>';
    try {
      const doc = await api.doc(slug, "blueprint.md");
      if (tab !== "blueprint") return;
      body.innerHTML = `<div class="doc-layout">
        <nav class="toc" aria-label="Blueprint contents">${doc.toc.filter((h) => h.level <= 3).map((h) => `<a class="l${h.level}" href="#bp-${esc(h.id)}" data-target="${esc(h.id)}">${esc(h.text)}</a>`).join("")}</nav>
        <article class="prose" id="bp">${doc.html}</article></div>`;
      $(".toc", body).addEventListener("click", (e) => {
        const a = e.target.closest("[data-target]");
        if (!a) return;
        e.preventDefault();
        const heading = $$("#bp h1, #bp h2, #bp h3", body).find((h) => h.id === a.dataset.target || h.id.endsWith(a.dataset.target) || h.textContent.trim() === a.textContent.trim());
        heading?.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
      });
    } catch (err) { body.innerHTML = `<div class="empty">${esc(err.message)}</div>`; }
  }

  async function tabProduct(body) {
    const product = data.product;
    if (product.status === "none") {
      const ready = data.phases.every((p) => p.status === "accepted");
      body.innerHTML = `<div class="empty"><h3>No product yet</h3>
        <p>${ready ? "The blueprint passed. ClaudeX can now plan tasks and write the code, with the other vendor reviewing each task." : "The product is built from an accepted blueprint. Finish the debate first."}</p>
        ${ready ? `<button class="btn btn-primary" id="make">${icon("build")}Build the product</button>` : ""}</div>`;
      $("#make", body)?.addEventListener("click", () => start("make"));
      return;
    }
    const tasks = product.plan.map((t) => `<div class="task"><b>${esc(t.id)}</b>
      <div>${esc(t.title)}<small>${esc(t.objective)}</small></div>
      <span class="pstatus ${t.status === "accepted" ? "accepted" : t.status === "pending" ? "pending" : "needs_work"}">${esc(t.status.replace("_", " "))}</span></div>`).join("");
    body.innerHTML = `<div><div class="tasks">${tasks}</div><div class="product-grid"><div class="panel tree" id="tree"><div class="skel" style="height:200px"></div></div>
      <pre class="code" id="code"><span>Pick a file to read it.</span></pre></div></div>`;
    try {
      const tree = await api.product(slug);
      const host = $("#tree", body);
      if (!tree.files.length) { host.innerHTML = '<p class="muted" style="padding:10px">No files written yet.</p>'; return; }
      host.innerHTML = tree.files.map((f) => `<button data-file="${esc(f.path)}" title="${esc(f.path)} (${num(f.bytes)} bytes)">${esc(f.path)}</button>`).join("");
      host.addEventListener("click", async (e) => {
        const b = e.target.closest("[data-file]");
        if (!b) return;
        $$("[data-file]", host).forEach((x) => x.setAttribute("aria-current", String(x === b)));
        try {
          const file = await api.productFile(slug, b.dataset.file);
          const code = $("#code", body);
          code.innerHTML = file.binary ? "<span>Binary file, not shown.</span>"
            : file.text.split("\n").map((line) => `<span>${esc(line) || " "}</span>`).join("") + (file.truncated ? "<span>... truncated</span>" : "");
        } catch (err) { toast(err.message, "error"); }
      });
      host.querySelector("[data-file]")?.click();
    } catch (err) { $("#tree", body).innerHTML = esc(err.message); }
  }

  function logLine(e) {
    const k = ["head", "step", "ok", "warn", "err", "dim", "cmd", "end"].includes(e.kind) ? e.kind : "say";
    const prefix = { ok: "ok  ", warn: "!!  ", err: "xx  ", step: "->  ", cmd: "$ ", end: "== " }[k] || "";
    return `<div class="k-${k}">${esc(prefix + (e.text || ""))}</div>`;
  }

  function appendLog(e) {
    const box = $("#log", view);
    if (!box) return;
    const nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
    box.insertAdjacentHTML("beforeend", logLine(e));
    if (nearBottom) box.scrollTop = box.scrollHeight;
  }

  async function tabActivity(body) {
    body.innerHTML = `<div><div class="log" id="log" aria-live="off">${log.length ? log.map(logLine).join("") : '<div class="k-dim">No job has run in this session. Past jobs are listed below.</div>'}</div>
      <h3 style="font-family:var(--display);margin:28px 0 0">Past jobs</h3><div class="history" id="history"></div></div>`;
    const box = $("#log", body);
    box.scrollTop = box.scrollHeight;
    try {
      const { jobs } = await api.jobs(slug);
      const host = $("#history", body);
      if (!host) return;
      host.innerHTML = jobs.length ? jobs.map((j) => `<button data-job="${esc(j.id)}">
        <b>${esc(actionName(j.action))}</b><span class="muted">${esc(j.commands?.[0] || "")}</span>
        <span class="pstatus ${j.status === "succeeded" ? "accepted" : j.status === "running" ? "needs_work" : "pending"}">${esc(j.status)}, ${esc(ago(j.finished || j.created))}</span></button>`).join("")
        : '<p class="muted">No jobs started from the web edition yet. Runs from the CLI do not appear here, but their phases do.</p>';
      host.addEventListener("click", (e) => {
        const b = e.target.closest("[data-job]");
        if (!b) return;
        const j = jobs.find((x) => x.id === b.dataset.job);
        const events = j.events || [];
        if (!events.length && job && j.id === job.id) return;
        box.innerHTML = events.length ? events.map(logLine).join("") : '<div class="k-dim">This job is live - its log is above.</div>';
        box.scrollTop = 0;
      });
    } catch { /* the log alone is still useful */ }
  }

  function tabCost(body) {
    const t = data.totals;
    const rows = Object.entries(t.by_model || {}).sort();
    if (!rows.length) {
      body.innerHTML = '<div class="empty"><h3>No model calls yet</h3><p>Token and spend figures appear here as soon as the debate starts.</p></div>';
      return;
    }
    const maxTok = Math.max(...rows.map(([, s]) => s.tokens_in + s.tokens_out), 1);
    body.innerHTML = `<div class="panel" style="padding:8px 18px;overflow-x:auto"><table class="cost-table">
      <thead><tr><th>Model</th><th>Calls</th><th>Tokens in</th><th>Tokens out</th><th>Cost</th></tr></thead>
      <tbody>${rows.map(([label, s]) => `<tr><td><b>${esc(label)}</b> <span class="muted">${esc(s.model)}</span>
          <div class="bar"><i style="width:${(100 * (s.tokens_in + s.tokens_out)) / maxTok}%"></i></div></td>
        <td>${num(s.calls)}</td><td>${num(s.tokens_in)}</td><td>${num(s.tokens_out)}</td><td>${money(s.cost)}</td></tr>`).join("")}
      <tr><td><b>Total</b> <span class="muted">${num(t.cached_calls)} cached</span></td><td><b>${num(t.calls)}</b></td><td><b>${num(t.tokens_in)}</b></td><td><b>${num(t.tokens_out)}</b></td><td><b>${money(t.cost)}</b></td></tr>
      </tbody></table></div>
      ${t.cost_is_estimate ? `<p class="note">${num(t.offline_calls)} of ${num(t.calls)} calls ran offline. Nothing was spent; the figure is a forecast for the same run on API keys.</p>` : ""}
      <p class="muted" style="font-size:.88rem;margin-top:14px">On subscriptions the CLIs report no token usage, so these counts are estimated from the prompt and the answer. Treat them as a floor.</p>`;
  }

  function tabReport(body) {
    if (!data.files["report.html"]) {
      body.innerHTML = `<div class="empty"><h3>No report yet</h3><p>The report is written when the blueprint is assembled.</p>
        <button class="btn btn-primary" id="assemble">${icon("doc")}Assemble the blueprint</button></div>`;
      $("#assemble", body).addEventListener("click", () => start("build"));
      return;
    }
    body.innerHTML = `<iframe class="report-frame" title="Run report" src="/runs/${esc(slug)}/report.html?t=${Date.now()}" sandbox="allow-scripts allow-popups"></iframe>`;
  }

  // ---------------------------------------------------------- drawer ---

  async function openPhase(pid) {
    const scrim = el('<div class="drawer-scrim"></div>');
    const drawer = el(`<aside class="drawer" role="dialog" aria-modal="true" aria-label="Phase ${pid}"><div class="skel" style="height:300px"></div></aside>`);
    document.body.append(scrim, drawer);
    const opener = document.activeElement;
    requestAnimationFrame(() => { scrim.classList.add("open"); drawer.classList.add("open"); });
    const close = () => {
      drawer.classList.remove("open"); scrim.classList.remove("open");
      document.removeEventListener("keydown", onKey);
      setTimeout(() => { drawer.remove(); scrim.remove(); }, 500);
      opener?.focus?.();
    };
    const onKey = (e) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", onKey);
    scrim.addEventListener("click", close);
    activeDrawerClose = close;

    let p;
    try { p = await api.phase(slug, pid); } catch (err) {
      drawer.innerHTML = `<div class="empty">${esc(err.message)}</div>`;
      return;
    }
    const rounds = p.rounds.map((r) => `<article class="round">
      <div class="round-head"><span>Round ${esc(r.round)}</span><span class="grow muted" style="font-weight:400">
        <span class="who-claude">${r.author === "claude" ? "Claude" : ""}</span><span class="who-gpt">${r.author === "gpt" ? "GPT" : ""}</span> wrote,
        <span class="${r.critic === "gpt" ? "who-gpt" : "who-claude"}">${esc(vendorName(r.critic))}</span> attacked${r.escalation ? ", escalated tier" : ""}</span>
        <b>${score(r.score)}/100</b></div>
      ${r.blocking_gaps.length ? `<p class="muted" style="font-size:.88rem">Blocking: ${r.blocking_gaps.map(esc).join("; ")}</p>` : ""}
      <details><summary class="muted" style="cursor:pointer">Read the critique</summary><div class="prose">${r.critique_html}</div></details>
    </article>`).join("");
    drawer.innerHTML = `
      <div class="drawer-head"><div><span class="profile ${esc(p.profile)}">${esc(p.profile)}</span>
        <h2>${String(p.id).padStart(2, "0")} ${esc(p.title)}</h2><p class="goal">${esc(p.goal)}</p></div>
        <button class="icon-btn" id="close" aria-label="Close">${icon("x")}</button></div>
      <div class="drawer-score">${ringSVG("d-ring")}<div>
        <p style="margin:0 0 4px;font-weight:600">${p.status === "pending" ? "Not argued yet" : `${esc(p.status.replace("_", " "))}${p.author ? `: ${vendorName(p.author)} wrote, ${vendorName(p.critic)} judged` : ""}`}</p>
        <p class="muted" style="margin:0;font-size:.88rem">${p.seconds ? `Took ${seconds(p.seconds)}. ` : ""}Accept bar ${score(data.accept_score)}.</p>
        ${rubricHTML(p.scores)}</div></div>
      ${p.blocking_gaps.length ? `<div class="gaps"><h4>What the judge says is still missing</h4><ul>${p.blocking_gaps.map((g) => `<li>${esc(g)}</li>`).join("")}</ul></div>` : ""}
      ${rounds ? `<h3 style="font-family:var(--display)">The argument</h3>${rounds}` : ""}
      ${p.html ? `<h3 style="font-family:var(--display);margin-top:30px">The accepted section</h3><article class="prose">${p.html}</article>`
        : `<div class="empty"><h3>No section yet</h3><p>This phase has not been argued. Debate the run to fill it in.</p></div>`}`;
    setRing($("#d-ring", drawer), p.score, data.accept_score, p.status === "pending" ? "waiting" : p.status.replace("_", " "));
    $("#close", drawer).addEventListener("click", close);
    $("#close", drawer).focus();
  }
  let activeDrawerClose = null;

  // ------------------------------------------------------------ boot ---

  await refresh();
  if (data) renderTab();
  if (data && !data.active_job) {
    // A job started from the home page may still be attaching.
    setTimeout(() => { if (alive && !job) refresh(); }, 800);
  }

  return () => {
    alive = false;
    if (closeStream) closeStream();
    clearInterval(pollTimer);
    window.removeEventListener("resize", bendRail);
    if (activeDrawerClose) activeDrawerClose();
  };
}

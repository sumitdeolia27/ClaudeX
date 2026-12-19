// Setup: can this machine run a real debate, and if not, what to type.

import { api } from "../api.js";
import { $, el, esc, icon, copy, toast } from "../ui.js";

const CHEATS = [
  ["Check what is configured", "python -m claudex setup"],
  ["Start this web edition", "python -m claudex web"],
  ["One command, idea to product", 'python -m claudex create "your idea" --via cli --yes'],
  ["Debate the phases of a run", "python -m claudex run --run <slug> --via cli --yes"],
  ["Assemble blueprint and report", "python -m claudex build --run <slug>"],
  ["Build the product", "python -m claudex make --run <slug> --via cli --yes"],
  ["Free dry run, no keys", "python -m claudex run --run <slug> --offline"],
];

function check(ok, title, detail) {
  return `<div class="check"><span class="${ok ? "yes" : "no"}">${icon(ok ? "check" : "x")}</span>
    <div><b>${esc(title)}</b>${detail ? `<p>${esc(detail)}</p>` : ""}</div></div>`;
}

export async function mount(view) {
  view.append(el(`<div class="wrap">
    <header class="page-head"><h1>Setup</h1>
      <p>ClaudeX needs both vendors to do what it exists to do. With one it still runs, but the critique becomes self-critique. With none, it runs an offline mock that shows the whole flow for free.</p></header>
    <div id="setup-body"><div class="skel" style="height:120px"></div></div>
  </div>`));

  let setup, models;
  try {
    [setup, models] = await Promise.all([api.setup(), api.models()]);
  } catch (err) {
    $("#setup-body", view).innerHTML = `<div class="empty">${esc(err.message)}</div>`;
    return;
  }

  const vendorCards = Object.entries(setup.vendors).map(([key, v]) => `
    <section class="panel vendor ${esc(key)}">
      <h3>${key === "claude" ? "Claude" : key === "gpt" ? "GPT" : esc(key)}</h3>
      ${check(v.cli, `${v.cli_command || "CLI"} on PATH`, v.cli ? "Uses your subscription. Sign-in state is checked by Probe." : (v.install_hint || "Install the vendor CLI"))}
      ${check(v.api_key, `${v.api_key_env} set`, v.api_key ? "Paid API calls are available." : "Optional. Add it to .env for the faster, metered API transport.")}
      ${v.cli && v.login_hint ? `<p class="muted" style="font-size:.84rem;margin:10px 0 0">Signed out? Run <code>${esc(v.login_hint)}</code> in a terminal. Sign-in opens a browser, so it cannot be done from here.</p>` : ""}
      <p class="muted probe-out" data-vendor="${esc(key)}" style="font-size:.84rem;margin:8px 0 0"></p>
    </section>`).join("");

  const routingRows = Object.entries(models.routing).map(([role, table]) => `
    <tr><td><b>${esc(role)}</b></td>${["deep", "standard", "light"].map((p) => `<td><code>${esc(table[p] || "")}</code></td>`).join("")}</tr>`).join("");

  const modelRows = models.vendors.flatMap((v) => v.tiers.map((t) => `
    <tr><td>${esc(v.vendor)}</td><td>${esc(t.tier)}</td><td><code>${esc(t.model)}</code></td><td><code>${esc(t.cli_model)}</code></td>
      <td>$${Number(t.price_in).toFixed(2)} / $${Number(t.price_out).toFixed(2)}</td></tr>`)).join("");

  $("#setup-body", view).innerHTML = `
    <div class="panel verdict ${esc(setup.mode)}"><div class="orb"></div>
      <div style="flex:1"><h2>${esc(setup.verdict)}</h2>
        <p>${setup.mode === "cross" ? "Authorship alternates and the critic is always the other vendor." : setup.mode === "single" ? "Set up the second vendor for a real cross-vendor debate." : "Runs will use deterministic placeholder text. Good for trying the flow."}</p></div>
      <button class="btn btn-sm" id="probe">Probe the CLIs</button>
    </div>
    <div class="vendor-grid">${vendorCards}</div>

    <section class="section" style="padding-top:64px">
      <div class="section-head"><div><h2 class="h2">Models</h2><p>From <code>config/models.json</code>. Prices are per million tokens on the API transport; subscriptions cost nothing per call but are metered in windows.</p></div></div>
      <div class="panel" style="padding:8px 18px;overflow-x:auto"><table class="matrix">
        <thead><tr><th>Vendor</th><th>Tier</th><th>API model</th><th>CLI model</th><th>In / out</th></tr></thead><tbody>${modelRows}</tbody></table></div>
      <div class="panel" style="padding:8px 18px;margin-top:16px;overflow-x:auto"><table class="matrix">
        <thead><tr><th>Role</th><th>Deep phase</th><th>Standard phase</th><th>Light phase</th></tr></thead><tbody>${routingRows}</tbody></table></div>
    </section>

    <section class="section" style="padding-top:64px">
      <div class="section-head"><div><h2 class="h2">The CLI edition</h2><p>The same engine in your terminal. Runs started there appear here, and the other way round.</p></div></div>
      <div class="cheats">${CHEATS.map(([label, cmd]) => `
        <div><span class="field-label">${esc(label)}</span>
          <div class="cmd"><code>${esc(cmd)}</code><button class="icon-btn" data-copy="${esc(cmd)}" aria-label="Copy command">${icon("copy")}</button></div></div>`).join("")}</div>
    </section>`;

  view.addEventListener("click", (e) => {
    const b = e.target.closest("[data-copy]");
    if (b) copy(b.dataset.copy);
  });
  $("#probe", view).addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Probing";
    try {
      const { probe } = await api.probe();
      Object.entries(probe).forEach(([vendor, r]) => {
        const out = $(`.probe-out[data-vendor="${vendor}"]`, view);
        if (out) out.innerHTML = `${r.ok ? "Answered" : "Failed"}: <code>${esc(r.detail)}</code>`;
      });
    } catch (err) { toast(err.message, "error"); }
    btn.disabled = false; btn.textContent = "Probe the CLIs";
  });
}

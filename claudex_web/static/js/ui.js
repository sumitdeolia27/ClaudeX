// DOM helpers, formatting, icons and the few reusable controls.

export const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

export function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

// ---------------------------------------------------------------- format --

export const score = (v) => (v === null || v === undefined ? "--" : Math.round(v));
export const money = (v) => `$${(v || 0).toFixed(v >= 1 ? 2 : 4)}`;
export const num = (v) => (v || 0).toLocaleString();
export const vendorName = (v) => ({ claude: "Claude", gpt: "GPT" }[v] || v || "?");

export function ago(iso) {
  if (!iso) return "";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export function seconds(s) {
  if (s === null || s === undefined) return "";
  if (s < 60) return `${Math.round(s)}s`;
  return `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
}

export const STAGE_LABEL = {
  new: "Not started", debating: "Debating", blueprint: "Blueprint ready", built: "Built",
};

// ----------------------------------------------------------------- icons --

const P = {
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  play: '<path d="M7 5l12 7-12 7z"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/>',
  check: '<path d="M5 12l5 5 9-10"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
  down: '<path d="M12 4v12M6 11l6 6 6-6M5 20h14"/>',
  build: '<path d="M14 6l4 4-9 9H5v-4z"/><path d="M12 8l4 4"/>',
  pen: '<path d="M4 20l4-1 11-11-3-3L5 16z"/>',
  slash: '<path d="M5 19L19 5"/><circle cx="12" cy="12" r="8"/>',
  redo: '<path d="M4 12a8 8 0 0 1 14-5l2 2M20 4v5h-5"/><path d="M20 12a8 8 0 0 1-14 5"/>',
  gavel: '<path d="M14 4l6 6M11 7l6 6M12.5 5.5l-6 6M8 13l-5 5 2 2 5-5"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
  ext: '<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',
};

export function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] || ""}</svg>`;
}

// ---------------------------------------------------------------- toasts --

export function toast(message, kind = "info") {
  const host = document.getElementById("toasts");
  const text = String(message || "");
  const short = text.length > 160 ? `${text.slice(0, 157)}...` : text;
  const node = el(`<div class="toast ${kind === "error" ? "error" : ""}">${esc(short)}</div>`);
  host.append(node);
  setTimeout(() => {
    node.animate([{ opacity: 1 }, { opacity: 0, transform: "translateY(10px)" }],
      { duration: 300, easing: "ease-in" }).onfinish = () => node.remove();
  }, kind === "error" ? 6000 : 3200);
}

export async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied to clipboard");
  } catch {
    toast("Copy failed - select the text instead", "error");
  }
}

// ------------------------------------------------------ segmented control --

// <div class="seg" data-name="via"> with buttons carrying data-value.
export function seg(name, options, value, label) {
  const buttons = options.map(([v, text]) =>
    `<button type="button" data-value="${esc(v)}" aria-pressed="${v === value}">${esc(text)}</button>`).join("");
  return `<div class="seg" data-name="${esc(name)}" role="group" aria-label="${esc(label || name)}"><span class="seg-thumb"></span>${buttons}</div>`;
}

export function wireSegs(root, onChange) {
  $$(".seg", root).forEach((group) => {
    const thumb = $(".seg-thumb", group);
    const place = () => {
      const on = $('button[aria-pressed="true"]', group);
      if (!on || !thumb) return;
      thumb.style.width = `${on.offsetWidth}px`;
      thumb.style.transform = `translateX(${on.offsetLeft}px)`;
    };
    group.addEventListener("click", (e) => {
      const btn = e.target.closest("button");
      if (!btn) return;
      $$("button", group).forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      place();
      onChange && onChange(group.dataset.name, btn.dataset.value);
    });
    requestAnimationFrame(place);
    new ResizeObserver(place).observe(group);
  });
}

export function segValue(root, name) {
  return $(`.seg[data-name="${name}"] button[aria-pressed="true"]`, root)?.dataset.value;
}

// Sliding underlay for a tab list, same mechanics as the segmented control.
export function tabThumb(list) {
  let thumb = $(".seg-thumb", list);
  if (!thumb) { thumb = el('<span class="seg-thumb"></span>'); list.prepend(thumb); }
  const on = $('[aria-selected="true"]', list);
  if (on) {
    thumb.style.width = `${on.offsetWidth}px`;
    thumb.style.transform = `translateX(${on.offsetLeft - list.scrollLeft}px)`;
  }
}

// ------------------------------------------------------------- count up --

export function countUp(node, to, { decimals = 0, prefix = "", duration = 900 } = {}) {
  if (to === null || to === undefined || Number.isNaN(to)) { node.textContent = "--"; return; }
  const from = parseFloat(node.dataset.value || "0") || 0;
  node.dataset.value = String(to);
  if (reduceMotion() || from === to) { node.textContent = prefix + to.toFixed(decimals); return; }
  const start = performance.now();
  const tick = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 4);
    node.textContent = prefix + (from + (to - from) * eased).toFixed(decimals);
    if (t < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// ----------------------------------------------------------- score ring --

export function ringSVG(id = "") {
  return `<div class="ring" ${id ? `id="${id}"` : ""}>
    <svg viewBox="0 0 150 150" aria-hidden="true">
      <defs><linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f0a24c"/><stop offset=".55" stop-color="#c3a6f0"/><stop offset="1" stop-color="#7fd1c3"/>
      </linearGradient></defs>
      <circle class="track" cx="75" cy="75" r="62"/>
      <circle class="value" cx="75" cy="75" r="62"/>
      <circle class="accept" cx="75" cy="75" r="62"/>
    </svg>
    <div class="ring-label"><b>--</b><span>of 100</span></div>
  </div>`;
}

export function setRing(ring, value, accept = 80, caption) {
  if (!ring) return;
  const C = 2 * Math.PI * 62;
  const v = value === null || value === undefined ? 0 : Math.max(0, Math.min(100, value));
  $(".value", ring).style.strokeDashoffset = String(C * (1 - v / 100));
  $(".accept", ring).style.strokeDashoffset = String(-C * (accept / 100));
  countUp($(".ring-label b", ring), value === null || value === undefined ? null : Math.round(value));
  if (caption) $(".ring-label span", ring).textContent = caption;
}

export function rubricHTML(scores) {
  const keys = Object.keys(scores || {});
  if (!keys.length) return '<p class="muted">The judge has not scored this phase yet.</p>';
  return `<div class="rubric">${keys.map((k) => `
    <div class="rubric-row"><span>${esc(k.replace(/_/g, " "))}</span>
      <div class="bar"><i style="width:${Math.max(0, Math.min(100, scores[k] || 0))}%"></i></div>
      <b>${score(scores[k])}</b></div>`).join("")}</div>`;
}

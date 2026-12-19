// Generative cover art for a run, seeded by its slug so a run always looks
// the same. The drawing encodes the run: one tick per phase around a dial,
// amber/mint by who authored it, filled when accepted.

function hash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}

function rng(seed) {
  let s = seed || 1;
  return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 10000) / 10000; };
}

const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

export function coverSVG(run) {
  const seed = hash(run.slug || "x");
  const r = rng(seed);
  const id = `c${seed.toString(36)}`;
  const total = Math.max(1, run.phases_total || 1);
  const done = run.phases_done || 0;
  const cx = 300 + r() * 120, cy = 150 + r() * 40;
  const radius = 110 + r() * 30;
  const warmFirst = r() > 0.5;
  const a = warmFirst ? "#f0a24c" : "#7fd1c3";
  const b = warmFirst ? "#7fd1c3" : "#f0a24c";

  let ticks = "";
  for (let i = 0; i < total; i++) {
    const ang = (-90 + (360 / total) * i) * Math.PI / 180;
    const inner = radius - 14, outer = radius + (i < done ? 16 : 6);
    const color = i % 2 === 0 ? a : b;
    const x1 = cx + Math.cos(ang) * inner, y1 = cy + Math.sin(ang) * inner;
    const x2 = cx + Math.cos(ang) * outer, y2 = cy + Math.sin(ang) * outer;
    ticks += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${i < done ? color : "#3a3129"}" stroke-width="${i < done ? 4 : 2}" stroke-linecap="round"/>`;
  }

  // Draft lines: the blueprint's "text", struck through where it was argued.
  let lines = "";
  for (let i = 0; i < 4; i++) {
    const y = 210 + i * 16, w = 120 + r() * 140;
    lines += `<rect x="34" y="${y}" width="${w.toFixed(0)}" height="5" rx="2.5" fill="#3a3129"/>`;
    if (r() > 0.55) lines += `<rect x="30" y="${y + 1}" width="${(w * (0.4 + r() * 0.5)).toFixed(0)}" height="2.5" rx="1" fill="#ff6b6b" opacity=".8"/>`;
  }

  const score = run.avg_score ? Math.round(run.avg_score) : null;
  const name = (run.name || run.slug || "").slice(0, 26);
  return `<svg viewBox="0 0 480 300" preserveAspectRatio="xMidYMid slice" role="img" aria-label="${esc(name)} cover">
    <defs>
      <radialGradient id="${id}g1" cx="${(cx / 4.8).toFixed(0)}%" cy="${(cy / 3).toFixed(0)}%" r="60%">
        <stop offset="0" stop-color="${a}" stop-opacity=".32"/><stop offset="1" stop-color="${a}" stop-opacity="0"/>
      </radialGradient>
      <radialGradient id="${id}g2" cx="${(10 + r() * 30).toFixed(0)}%" cy="${(10 + r() * 40).toFixed(0)}%" r="55%">
        <stop offset="0" stop-color="${b}" stop-opacity=".22"/><stop offset="1" stop-color="${b}" stop-opacity="0"/>
      </radialGradient>
      <pattern id="${id}p" width="24" height="24" patternUnits="userSpaceOnUse">
        <path d="M24 0H0V24" fill="none" stroke="#26211c" stroke-width="1"/>
      </pattern>
    </defs>
    <rect width="480" height="300" fill="#141210"/>
    <rect width="480" height="300" fill="url(#${id}p)"/>
    <rect width="480" height="300" fill="url(#${id}g1)"/>
    <rect width="480" height="300" fill="url(#${id}g2)"/>
    <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(radius - 30).toFixed(1)}" fill="none" stroke="#3a3129" stroke-dasharray="3 6"/>
    ${ticks}
    <text x="${cx.toFixed(1)}" y="${(cy + 14).toFixed(1)}" text-anchor="middle" fill="#f4f1ec" font-family="Bahnschrift, 'Arial Narrow', sans-serif" font-size="44" font-weight="700">${score === null ? `${done}/${total}` : score}</text>
    ${lines}
    <text x="34" y="190" fill="#f4f1ec" font-family="Bahnschrift, 'Arial Narrow', sans-serif" font-size="26" font-weight="600">${esc(name)}</text>
  </svg>`;
}

/* The four lit inner panels of the "How it works" bento (Agentlab style). */
import type { CSSProperties } from 'react'

const NODES = [
  { x: 262, y: 52, cx: 320, label: 'PROPOSE', caption: 'claude drafts', capY: 40, amber: true },
  { x: 486, y: 183, cx: 544, label: 'CRITIQUE', caption: 'gpt attacks', capY: 240, amber: false },
  { x: 262, y: 314, cx: 320, label: 'REVISE', caption: 'claude rewrites', capY: 372, amber: true },
  { x: 38, y: 183, cx: 96, label: 'JUDGE', caption: 'gpt scores /100', capY: 240, amber: false },
]

export function DebateDiagram() {
  return (
    <div className="panel">
      <svg viewBox="0 0 640 400" fill="none" aria-hidden="true">
        <path className="draw" pathLength={1} d="M320 78 L540 200 L320 322 L100 200 Z" stroke="rgba(240,162,76,.55)" strokeWidth="1.2" />
        <path d="M320 78 L320 322 M100 200 L540 200" stroke="rgba(255,255,255,.08)" strokeWidth="1" strokeDasharray="3 5" />
        <g stroke="#fff" strokeWidth="1.6" strokeLinecap="round"><path d="M312 192l16 16M328 192l-16 16" /></g>
        {NODES.map((n) => (
          <g key={n.label}>
            <rect x={n.x} y={n.y} width="116" height="34" rx="8" fill="#15120f" stroke={n.amber ? 'rgba(240,162,76,.6)' : 'rgba(127,209,195,.55)'} />
            <text x={n.cx} y={n.y + 22} textAnchor="middle" className={n.amber ? 'am' : 'hi'}>{n.label}</text>
            <text x={n.cx} y={n.capY} textAnchor="middle">{n.caption}</text>
          </g>
        ))}
      </svg>
    </div>
  )
}

const RESULTS = [
  { phase: 'p13', score: 82, verdict: 'ACCEPT' },
  { phase: 'p14', score: 61, verdict: 'revise' },
  { phase: 'p14', score: 88, verdict: 'ACCEPT' },
  { phase: 'p15', score: 87, verdict: 'ACCEPT' },
]

export function JudgePanel() {
  return (
    <div className="panel">
      <div className="panel-ui">
        <div className="pick">runs/space-attack/phase-15 <span>▾</span></div>
        <div className="evalbar"><span>JUDGE</span><span>→</span></div>
        <div className="res">
          {RESULTS.map((r, i) => (
            <div key={i}>
              <span>{r.phase}</span>
              <i style={{ '--w': `${r.score}%` } as CSSProperties} />
              <b>{r.score}</b>
              <em className={r.verdict === 'revise' ? 'rv2' : undefined}>{r.verdict}</em>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

const CURVE: [number, number][] = [
  [40, 330], [70, 312], [95, 320], [120, 282], [150, 292], [175, 252], [200, 264], [230, 222],
  [255, 234], [280, 202], [310, 212], [335, 176], [360, 190], [390, 152], [415, 164], [440, 132],
  [470, 142], [495, 112], [520, 124], [550, 96], [575, 106], [604, 82],
]

export function ScoreChart() {
  const line = CURVE.map(([x, y], i) => `${i ? 'L' : 'M'}${x} ${y}`).join(' ')
  return (
    <div className="panel">
      <svg viewBox="0 0 640 400" fill="none" aria-hidden="true">
        <defs>
          <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
            <path d="M32 0H0V32" stroke="rgba(255,255,255,.05)" strokeWidth="1" />
          </pattern>
          <linearGradient id="fillg" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="rgba(240,162,76,.22)" />
            <stop offset="1" stopColor="rgba(240,162,76,0)" />
          </linearGradient>
        </defs>
        <rect width="640" height="400" fill="url(#grid)" />
        <text x="34" y="44" className="hi">Score</text>
        <text x="34" y="64">/100</text>
        <path d={`${line} L604 360 L40 360 Z`} fill="url(#fillg)" />
        <path className="draw" pathLength={1} d={line} stroke="#fff" strokeWidth="1.6" strokeLinejoin="round" />
        <circle cx="604" cy="82" r="4" fill="#f0a24c" />
        <circle cx="604" cy="82" r="10" stroke="rgba(240,162,76,.5)" />
        <text x="40" y="384">draft</text>
        <text x="230" y="384">critique</text>
        <text x="420" y="384">revise</text>
        <text x="560" y="384">accept</text>
      </svg>
    </div>
  )
}

const FILES: { state: '' | 'run' | 'wait'; name: string; note: string; end: string; tag?: boolean }[] = [
  { state: '', name: 'blueprint.md', note: '23 phases assembled', end: '--via cli', tag: true },
  { state: '', name: 'product/index.html', note: 'written', end: '✓' },
  { state: '', name: 'product/game.js', note: 'written', end: '✓' },
  { state: 'run', name: 'product/levels.js', note: 'building…', end: '3/5' },
  { state: 'wait', name: 'product/README.md', note: 'queued', end: '·' },
]

export function BuildPanel() {
  return (
    <div className="panel">
      <div className="panel-ui" style={{ justifyContent: 'center' }}>
        <div className="rows">
          {FILES.map((f) => (
            <div className="row" key={f.name}>
              <span className={f.state ? `st ${f.state}` : 'st'} />
              <span>{f.name} <small>{f.note}</small></span>
              {f.tag ? <span className="end tagx">{f.end}</span> : <small className="end">{f.end}</small>}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

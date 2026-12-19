import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { DROPS, GAME_EXTRA_PHASE, PHASES, TERMINAL_SCRIPT, type TermLine } from '../data'
import { useReducedMotion } from '../hooks/useReducedMotion'

const pad = (n: number) => String(n).padStart(2, '0')

function Line({ line, showCaret }: { line: TermLine; showCaret: boolean }) {
  return (
    <>
      {line.segs.map(([cls, text], i) => (cls ? <span key={i} className={cls}>{text}</span> : text))}
      {showCaret && <span className="caret" />}
    </>
  )
}

/** The tilted terminal in the hero: a scripted run that types itself out and loops. */
export default function HeroTerminal() {
  const reduced = useReducedMotion()
  const [shown, setShown] = useState(reduced ? TERMINAL_SCRIPT.length : 0)
  const termRef = useRef<HTMLDivElement>(null)

  // The game profile's phase plan; the side list shows a window of it.
  const sideRows = useMemo(() => {
    const plan = PHASES.map((t, i) => ({ n: i + 1, t })).filter((p) => !DROPS.game.includes(p.n))
    return [...plan, GAME_EXTRA_PHASE].slice(9, 19)
  }, [])

  useEffect(() => {
    if (reduced) {
      setShown(TERMINAL_SCRIPT.length)
      return
    }
    let n = 0
    let timer: ReturnType<typeof setTimeout>
    const tick = () => {
      n += 1
      setShown(n)
      if (n < TERMINAL_SCRIPT.length) {
        const blank = TERMINAL_SCRIPT[n - 1].segs.length === 0
        timer = setTimeout(tick, blank ? 500 : 260 + Math.random() * 220)
      } else {
        timer = setTimeout(() => { n = 0; tick() }, 5200)
      }
    }
    setShown(0)
    timer = setTimeout(tick, 1100)
    return () => clearTimeout(timer)
  }, [reduced])

  const current = TERMINAL_SCRIPT.slice(0, shown).reduce((s, l) => l.side ?? s, 15)

  const canTilt = !reduced && typeof window !== 'undefined' && window.matchMedia('(hover:hover) and (min-width:901px)').matches
  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    if (!canTilt || !termRef.current) return
    const r = e.currentTarget.getBoundingClientRect()
    const x = (e.clientX - r.left) / r.width - 0.5
    const y = (e.clientY - r.top) / r.height - 0.5
    termRef.current.style.transform = `rotateY(${-16 + x * 8}deg) rotateX(${7 - y * 6}deg) rotateZ(1deg)`
  }
  const onLeave = () => { if (termRef.current) termRef.current.style.transform = '' }

  return (
    <div className="stage" onPointerMove={onMove} onPointerLeave={onLeave}>
      <div className="term" ref={termRef}>
        <div className="term-bar"><i /><i /><i /><b>runs/space-attack — claudex</b></div>
        <div className="term-body">
          <aside className="term-side" aria-hidden="true">
            <h4>Phase plan</h4>
            <ul>
              {sideRows.map((p) => (
                <li key={p.n} className={p.n < current ? 'done' : p.n === current ? 'now' : undefined}>
                  <span className="n">{pad(p.n)}</span>{p.t}
                </li>
              ))}
            </ul>
          </aside>
          <div className="term-code" aria-label="Example ClaudeX run output">
            {TERMINAL_SCRIPT.slice(0, shown).map((line, i) => (
              <span key={i}>
                <Line line={line} showCaret={i === shown - 1 && !!line.caret} />
                {i < shown - 1 ? '\n' : null}
              </span>
            ))}
          </div>
        </div>
      </div>
      <div className="stage-glow" />
    </div>
  )
}

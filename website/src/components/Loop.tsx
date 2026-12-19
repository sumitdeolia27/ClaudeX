import type { ReactNode } from 'react'
import { REPO_URL } from '../data'
import { QuoteMark } from './Icons'
import Reveal from './Reveal'
import { BuildPanel, DebateDiagram, JudgePanel, ScoreChart } from './LoopPanels'

type Card = {
  title: ReactNode
  text: string
  points: string[]
  start: number
  panel: ReactNode
  layout?: 'wide' | 'wide flip'
  cta?: { href: string; label: string }
}

const CARDS: Card[] = [
  {
    title: <><i>Cross-vendor</i> loop</>,
    text: 'Every phase runs the same four steps, and the critic is always the other vendor.',
    points: ['Authorship alternates every phase.', 'A model never reviews its own draft.', 'A low score sends it to a stronger tier next round.'],
    start: 11,
    panel: <DebateDiagram />,
    layout: 'wide',
    cta: { href: '#start', label: 'Start a run →' },
  },
  {
    title: 'Judge',
    text: "Each revision is scored out of 100 against a rubric, by the vendor that didn't write it.",
    points: ['Blocking gaps listed for every round.', 'Below the bar, the phase goes another round.', 'Every score lands in the report.'],
    start: 21,
    panel: <JudgePanel />,
  },
  {
    title: <>Score <i>climbs</i></>,
    text: 'Every round has to answer the last critique, so weak spots get fixed, not ignored.',
    points: ['Finished phases are saved as you go.', 'Stop any time and resume where it left off.', 'A cost ledger tracks every model call.'],
    start: 31,
    panel: <ScoreChart />,
  },
  {
    title: <>Then it <i>builds</i></>,
    text: 'Once the blueprint passes, ClaudeX builds a runnable product from it.',
    points: ['One command: profile, debate, assemble, build.', 'Product task list and files in the web Studio.', 'Or stop at the blueprint and build it yourself.'],
    start: 41,
    panel: <BuildPanel />,
    layout: 'wide flip',
    cta: { href: '#editions', label: 'See the editions →' },
  },
]

export default function Loop() {
  return (
    <section className="sec" id="loop">
      <div className="wrap">
        <div className="lab-head">
          <Reveal as="span" className="eyebrow">The loop</Reveal>
          <Reveal as="h2" className="serif" delay={70}><i>Debate.</i> Every phase argued<br />until it holds up</Reveal>
          <Reveal className="lab-btns" delay={140}>
            <a className="mbtn light" href="#start">Run a debate →</a>
            <a className="mbtn dark" href={REPO_URL} target="_blank" rel="noopener">Read the source</a>
          </Reveal>
        </div>

        <div className="bento">
          {CARDS.map((c, i) => (
            <Reveal as="article" key={c.start} className={c.layout ? `bx ${c.layout}` : 'bx'} delay={i % 2 ? 90 : 0}>
              {c.panel}
              <div className="bx-copy">
                <h3>{c.title}</h3>
                <p>{c.text}</p>
                <ul className="pts">
                  {c.points.map((p, j) => <li key={p}><span>{c.start + j}.</span>{p}</li>)}
                </ul>
                {c.cta && <a className="mbtn dark" href={c.cta.href}>{c.cta.label}</a>}
              </div>
            </Reveal>
          ))}
        </div>

        <Reveal className="quote">
          <QuoteMark />
          <div>
            <p>A model reviewing its own output agrees with itself. So ClaudeX never lets it.</p>
            <small>With only one vendor available it still runs, and tells you plainly that the critique is now self-critique.</small>
          </div>
        </Reveal>
      </div>
    </section>
  )
}

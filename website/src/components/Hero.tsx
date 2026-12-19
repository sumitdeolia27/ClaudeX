import { useEffect, useState } from 'react'
import HeroTerminal from './HeroTerminal'
import { Arrow, Sparkle } from './Icons'

const FACTS = ['Python 3.10+', 'Zero dependencies', 'Windows · macOS · Linux', 'Runs offline on a mock']

export default function Hero() {
  const [entered, setEntered] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setEntered(true), 60)
    return () => clearTimeout(t)
  }, [])

  return (
    <section className={entered ? 'hero in' : 'hero'} id="hero">
      <div className="wrap hero-grid">
        <div>
          <span className="pill"><Sparkle />Claude ⇄ GPT · cross-vendor debate</span>
          <h1>
            <span className="line"><span>Two models argue.</span></span>
            <span className="line"><span><em>One blueprint</em> survives.</span></span>
          </h1>
          <p className="lede">
            You give ClaudeX one line. Claude drafts a phase, GPT attacks it, Claude revises, GPT scores it.
            Across up to 25 engineering phases, until the surviving text is one project blueprint. Then it builds it.
          </p>
          <div className="hero-actions">
            <a className="btn btn-glass" href="#download">Download for Windows <Arrow /></a>
            <a className="btn btn-ghost" href="#loop">See how it works</a>
          </div>
          <ul className="facts">
            {FACTS.map((f) => <li key={f}>{f}</li>)}
          </ul>
        </div>
        <HeroTerminal />
      </div>
    </section>
  )
}

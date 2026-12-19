import { HAND_LEFT, HAND_RIGHT, NAV_LINKS, REPO_URL } from '../data'
import { useInView } from '../hooks/useInView'
import CopyCommand from './CopyCommand'
import { Arrow, GitHubOutline, Logo, Sparkle } from './Icons'
import Reveal from './Reveal'

const DOCS = [
  { href: `${REPO_URL}#readme`, label: 'README' },
  { href: `${REPO_URL}#command-reference`, label: 'Commands' },
  { href: `${REPO_URL}#troubleshooting`, label: 'Troubleshooting' },
]
const PROJECT = [
  { href: REPO_URL, label: 'Source code' },
  { href: `${REPO_URL}/issues`, label: 'Issues' },
  { href: `${REPO_URL}#known-issues`, label: 'Known issues' },
]

function BlueprintPreview() {
  return (
    <div className="stage">
      <div className="term">
        <div className="term-bar"><i /><i /><i /><b>runs/space-attack/blueprint.md</b></div>
        <div className="term-body">
          <div className="term-code" aria-hidden="true">
            <span className="c-k"># Space Attack</span> <span className="c-d">— project blueprint</span>{'\n\n'}
            <span className="c-p">## 15. API Design</span>{'\n'}
            <span className="c-d">{'<!-- phase 15 | score 87/100 | ACCEPT -->'}</span>{'\n\n'}
            Game state is owned by a single <span className="c-s">World</span> object.{'\n'}
            Systems read it in a fixed order each tick:{'\n'}
            {'  '}<span className="c-t">input</span> → <span className="c-t">physics</span> → <span className="c-t">collisions</span> → <span className="c-t">render</span>{'\n\n'}
            <span className="c-p">## 16. DevOps &amp; Deployment</span>{'\n'}
            <span className="c-d">{'<!-- phase 16 | score 91/100 | ACCEPT -->'}</span>{'\n\n'}
            Static build, offline-capable, no paid services.
          </div>
        </div>
      </div>
    </div>
  )
}

function LinkCol({ title, links, external }: { title: string; links: { href: string; label: string }[]; external?: boolean }) {
  return (
    <div className="f-col">
      <h5>{title}</h5>
      <ul>
        {links.map((l) => (
          <li key={l.label}>
            <a href={l.href} {...(external ? { target: '_blank', rel: 'noopener' } : {})}>{l.label}</a>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function Footer() {
  const [bottomRef, handsIn] = useInView<HTMLDivElement>('0px 0px -10% 0px')

  return (
    <footer className={handsIn ? 'closing' : 'closing hands-off'}>
      <div className="wrap cta">
        <div>
          <Reveal as="span" className="pill"><Sparkle />Ship your idea</Reveal>
          <Reveal as="h2" delay={70}>Your next blueprint<br />starts with one line.</Reveal>
          <Reveal as="p" className="lede" delay={140}>
            Describe it. Let two vendors fight over every decision. Keep what survives, and walk away with a
            blueprint and a running product.
          </Reveal>
          <Reveal className="hero-actions" delay={210}>
            <a className="btn btn-glass" href="#download">Download ClaudeX Studio <Arrow /></a>
          </Reveal>
        </div>
        <Reveal delay={140}><BlueprintPreview /></Reveal>
      </div>

      <div className="wrap footer-grid">
        <div className="f-brand">
          <a href="#top" className="brand" aria-label="ClaudeX home"><Logo />claudex</a>
          <p>Two vendors argue every phase,<br />so your plan never agrees with itself.</p>
          <div className="socials">
            <a href={REPO_URL} target="_blank" rel="noopener" aria-label="ClaudeX on GitHub"><GitHubOutline /></a>
          </div>
        </div>
        <LinkCol title="Product" links={NAV_LINKS} />
        <LinkCol title="Docs" links={DOCS} external />
        <LinkCol title="Project" links={PROJECT} external />
        <div className="f-quick">
          <h5>Try it on the mock</h5>
          <CopyCommand cmd={'python -m claudex create "todo app" --offline'} />
          <small>No account, no network, no cost.</small>
        </div>
      </div>

      <div className="bottom" ref={bottomRef}>
        <p className="copyline">©2026<strong>ClaudeX</strong>Argue first. Build second.</p>
        <img className="hand l" src={HAND_LEFT} width={582} height={290} alt="" loading="lazy" />
        <img className="hand r" src={HAND_RIGHT} width={558} height={328} alt="" loading="lazy" />
        <span className="spark" aria-hidden="true" />
        <div className="wordmark" aria-hidden="true">ClaudeX</div>
      </div>
    </footer>
  )
}

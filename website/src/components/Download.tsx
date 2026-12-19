import { DOWNLOAD_URL, RELEASES_URL } from '../data'
import { Arrow } from './Icons'
import Reveal from './Reveal'
import SectionHead from './SectionHead'

const STEPS = [
  {
    title: 'Download and double-click',
    text: <>No installer and no Python needed. Windows may say it protected your PC, because the app isn't signed yet: click <b>More info</b>, then <b>Run anyway</b>.</>,
  },
  {
    title: 'Studio opens in your browser',
    text: <>It runs on your own PC at <code>localhost:8765</code>. Runs are saved in <code>ClaudeX</code> in your user folder. A small window stays open while Studio runs; close it to stop.</>,
  },
  {
    title: 'Connect your models',
    text: <>Sign in to the <code>claude</code> and <code>codex</code> CLIs, or put API keys in <code>ClaudeX\.env</code>. Or pick <b>Offline mock</b> to try the whole flow for free.</>,
  },
]

const Monitor = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="4" width="18" height="12" rx="2" />
    <path d="M8 20h8M12 16v4" />
  </svg>
)

export default function Download() {
  return (
    <section className="sec" id="download">
      <div className="wrap">
        <SectionHead eyebrow="Download" title={<>ClaudeX Studio<br />for Windows.</>}>
          The web edition as one file. Download it, double-click it, and Studio opens in your browser,
          running entirely on your own PC. The CLI edition stays separate, for scripts and CI.
        </SectionHead>

        <div className="dl">
          <Reveal className="dl-card">
            <div className="dl-icon"><Monitor /></div>
            <div className="dl-file">
              <strong>ClaudeX-Studio.exe</strong>
              <span>Windows 10 / 11 · 64-bit · about 9 MB</span>
            </div>
            <div className="dl-actions">
              <a className="btn btn-glass" href={DOWNLOAD_URL}>Download for Windows <Arrow /></a>
              <a className="dl-all" href={RELEASES_URL} target="_blank" rel="noopener">All releases</a>
            </div>
          </Reveal>

          <ol className="dl-steps">
            {STEPS.map((s, i) => (
              <Reveal as="li" key={s.title} delay={i * 90}>
                <span className="dl-n">{String(i + 1).padStart(2, '0')}</span>
                <h4>{s.title}</h4>
                <p>{s.text}</p>
              </Reveal>
            ))}
          </ol>
        </div>
      </div>
    </section>
  )
}

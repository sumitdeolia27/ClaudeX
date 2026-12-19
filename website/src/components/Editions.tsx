import CopyCommand from './CopyCommand'
import { Check } from './Icons'
import Reveal from './Reveal'
import SectionHead from './SectionHead'

const EDITIONS = [
  {
    cls: 'ed',
    tag: 'CLI edition',
    title: 'For scripts, CI and long runs.',
    text: 'Leave it running unattended. Stop with Ctrl+C and finished phases are kept; resume picks up where it stopped.',
    cmd: 'python -m claudex create "your idea" --via cli',
    points: ['One command from idea to built product, or step by step', 'Quota and cost estimates before anything is spent', 'An HTML report of every phase, score and critique'],
  },
  {
    cls: 'ed web',
    tag: 'Web edition · ClaudeX Studio',
    title: 'For watching the debate live.',
    text: 'A local studio on 127.0.0.1. Propose, critique, revise and judge light up as the engine works.',
    cmd: 'python -m claudex web',
    points: ['Debate theater with the live score and rubric', 'Blueprint reader, product files, activity log and cost ledger', 'Every action shows its CLI equivalent with a copy button'],
  },
]

const TRANSPORTS = [
  { flag: '--via cli', title: 'Your subscriptions', text: <>Drives the signed-in <code>claude</code> and <code>codex</code> CLIs. No API key needed.</> },
  { flag: '--via api', title: 'Paid API keys', text: <>Anthropic and OpenAI keys in <code>.env</code>, with per-tier models and prices.</> },
  { flag: '--offline', title: 'A mock, for free', text: <>Runs the whole pipeline with no network and no account. Good for trying it out.</> },
]

export default function Editions() {
  return (
    <section className="sec" id="editions">
      <div className="wrap">
        <SectionHead eyebrow="Two editions" title={<>One engine.<br />Two ways in.</>}>
          Both editions read and write the same <code className="inline">runs/</code> folder. Start a run in one and it
          shows up in the other. The web edition re-implements nothing: every button runs the CLI's own command.
        </SectionHead>

        <div className="editions">
          {EDITIONS.map((e, i) => (
            <Reveal as="article" key={e.tag} className={e.cls} delay={i * 90}>
              <span className="tag">{e.tag}</span>
              <h3>{e.title}</h3>
              <p>{e.text}</p>
              <CopyCommand cmd={e.cmd} />
              <ul>{e.points.map((p) => <li key={p}><Check />{p}</li>)}</ul>
            </Reveal>
          ))}
        </div>

        <div className="transports">
          {TRANSPORTS.map((t, i) => (
            <Reveal key={t.flag} className="tp" delay={i * 70}>
              <span className="flag">{t.flag}</span>
              <h4>{t.title}</h4>
              <p>{t.text}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}

import CopyCommand from './CopyCommand'
import Reveal from './Reveal'

const STEPS = [
  { title: 'Check your setup', cmd: 'python -m claudex setup', note: <>Prints which transports are ready and what's missing.</> },
  { title: 'Sign in to both CLIs', cmd: 'claude login && codex login', note: <>Or skip this and add <code>--offline</code> to try it on the mock.</> },
  { title: 'Debate, assemble and build', cmd: 'python -m claudex create "a browser-based 2D arcade space shooter" --via cli --yes', note: <>Profiles the idea, debates every phase, writes the blueprint, then builds it.</> },
]

export default function GetStarted() {
  return (
    <section className="sec" id="start">
      <div className="wrap start">
        <div>
          <Reveal as="span" className="eyebrow">Get started</Reveal>
          <Reveal as="h2" className="h2 start-title" delay={70}>Three commands<br />to your first run.</Reveal>
          <Reveal as="p" className="lede" delay={140}>
            No install step and no packages: clone it and run it with Python. Check what's ready first, so you know
            whether you'll get a real cross-vendor debate.
          </Reveal>
        </div>
        <ol className="steps">
          {STEPS.map((s, i) => (
            <Reveal as="li" key={s.title} delay={i * 90}>
              <div>
                <h4>{s.title}</h4>
                <CopyCommand cmd={s.cmd} />
                <p>{s.note}</p>
              </div>
            </Reveal>
          ))}
        </ol>
      </div>
    </section>
  )
}

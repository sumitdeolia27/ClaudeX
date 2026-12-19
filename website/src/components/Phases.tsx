import { useState } from 'react'
import { DROPS, GAME_EXTRA_PHASE, PHASES, PROFILES, type Profile } from '../data'
import Reveal from './Reveal'
import SectionHead from './SectionHead'

const pad = (n: number) => String(n).padStart(2, '0')

export default function Phases() {
  const [profile, setProfile] = useState<Profile>('all')
  const dropped = DROPS[profile]

  return (
    <section className="sec" id="phases">
      <div className="wrap">
        <SectionHead eyebrow="25 phases" title={<>Profiled to your idea.<br /><span className="muted">Not run blindly.</span></>}>
          ClaudeX reads your idea first and drops the phases that don't apply. A game has no recommender.
          A CLI has no frontend. Pick a profile to see the plan change.
        </SectionHead>

        <div className="phase-wrap">
          <Reveal className="chips" aria-live="polite">
            {PHASES.map((t, i) => (
              <span key={t} className={dropped.includes(i + 1) ? 'chip off' : 'chip'}>
                <b>{pad(i + 1)}</b>{t}
              </span>
            ))}
            {profile === 'game' && (
              <span className="chip add"><b>{GAME_EXTRA_PHASE.n}</b>{GAME_EXTRA_PHASE.t}</span>
            )}
          </Reveal>
          <Reveal delay={90}>
            <div className="profiles" role="group" aria-label="Project profile">
              {PROFILES.map((p) => (
                <button key={p.id} type="button" className="prof" aria-pressed={profile === p.id} onClick={() => setProfile(p.id)}>
                  <div><strong>{p.title}</strong><span>{p.hint}</span></div>
                  <div className="count">{p.count}<small>phases</small></div>
                </button>
              ))}
            </div>
            <p className="note">--reprofile redoes the decision any time.</p>
          </Reveal>
        </div>
      </div>
    </section>
  )
}

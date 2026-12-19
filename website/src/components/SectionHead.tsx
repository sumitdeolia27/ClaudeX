import type { ReactNode } from 'react'
import Reveal from './Reveal'

export default function SectionHead({ eyebrow, title, children }: { eyebrow: string; title: ReactNode; children: ReactNode }) {
  return (
    <div className="sec-head">
      <div>
        <Reveal as="span" className="eyebrow">{eyebrow}</Reveal>
        <Reveal as="h2" className="h2" delay={70}>{title}</Reveal>
      </div>
      <Reveal as="p" className="lede" delay={140}>{children}</Reveal>
    </div>
  )
}

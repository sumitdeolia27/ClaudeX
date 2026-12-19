import type { CSSProperties, ElementType, ReactNode } from 'react'
import { useInView } from '../hooks/useInView'

type RevealProps = {
  as?: ElementType
  className?: string
  /** Extra delay before the element fades in, in ms (for staggering siblings). */
  delay?: number
  style?: CSSProperties
  children?: ReactNode
  [key: string]: unknown
}

/** Fades and lifts its content in once, when it scrolls into view. */
export default function Reveal({ as: Tag = 'div', className, delay = 0, style, children, ...rest }: RevealProps) {
  const [ref, inView] = useInView<HTMLElement>()
  const cls = ['rv', inView && 'in', className].filter(Boolean).join(' ')
  return (
    <Tag ref={ref} className={cls} style={delay ? { transitionDelay: `${delay}ms`, ...style } : style} {...rest}>
      {children}
    </Tag>
  )
}

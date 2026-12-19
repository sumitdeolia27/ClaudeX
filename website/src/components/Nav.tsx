import { useEffect, useState } from 'react'
import { NAV_LINKS, REPO_URL } from '../data'
import { GitHubFilled, Logo } from './Icons'

export default function Nav() {
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    document.body.classList.toggle('menu-open', open)
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    const onResize = () => window.innerWidth > 1024 && setOpen(false)
    window.addEventListener('keydown', onKey)
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', onResize)
    }
  }, [open])

  return (
    <>
      <header className={scrolled ? 'nav scrolled' : 'nav'}>
        <div className="wrap nav-in">
          <a href="#top" className="brand" aria-label="ClaudeX home">
            <Logo />
            claudex
          </a>
          <ul className="nav-links">
            {NAV_LINKS.map((l) => (
              <li key={l.href}><a href={l.href}>{l.label}</a></li>
            ))}
          </ul>
          <div className="nav-cta">
            <a className="btn btn-glass" href={REPO_URL} target="_blank" rel="noopener">
              <GitHubFilled />
              GitHub
            </a>
          </div>
          <button
            type="button"
            className="burger"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            aria-controls="overlay"
            onClick={() => setOpen((o) => !o)}
          >
            <span /><span /><span />
          </button>
        </div>
      </header>

      <nav className={open ? 'overlay open' : 'overlay'} id="overlay" aria-label="Mobile" aria-hidden={!open}>
        {NAV_LINKS.map((l) => (
          <a key={l.href} className="big" href={l.href} onClick={() => setOpen(false)} tabIndex={open ? 0 : -1}>
            {l.label}
          </a>
        ))}
        <a className="btn btn-glass" href={REPO_URL} target="_blank" rel="noopener" tabIndex={open ? 0 : -1}>
          View on GitHub
        </a>
      </nav>
    </>
  )
}

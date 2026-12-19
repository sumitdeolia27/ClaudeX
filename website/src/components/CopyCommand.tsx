import { useEffect, useState } from 'react'
import { CopyIcon } from './Icons'

/** A one-line shell command with a copy button. */
export default function CopyCommand({ cmd }: { cmd: string }) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const t = setTimeout(() => setCopied(false), 1400)
    return () => clearTimeout(t)
  }, [copied])

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(cmd)
      setCopied(true)
    } catch {
      /* clipboard blocked: leave the button as it is */
    }
  }

  return (
    <div className="cmd">
      <code>{cmd}</code>
      <button type="button" className={copied ? 'copy ok' : 'copy'} onClick={copy} aria-label={`Copy: ${cmd}`}>
        {copied ? 'Copied' : <><CopyIcon />Copy</>}
      </button>
    </div>
  )
}

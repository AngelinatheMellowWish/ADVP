import type { ReactNode } from 'react'

type FooterNoteProps = {
  left: ReactNode
  right?: ReactNode
}

export function FooterNote({ left, right }: FooterNoteProps) {
  return (
    <div className="footer-note">
      <span>{left}</span>
      {right ? <span className="mono">{right}</span> : null}
    </div>
  )
}

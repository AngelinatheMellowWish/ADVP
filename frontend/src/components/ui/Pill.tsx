import type { ReactNode } from 'react'

export type PillTone = 'default' | 'cyan' | 'violet' | 'blue' | 'amber' | 'green' | 'red'

type PillProps = {
  children: ReactNode
  tone?: PillTone
}

export function Pill({ children, tone = 'default' }: PillProps) {
  return <span className={tone === 'default' ? 'pill' : `pill ${tone}`}>{children}</span>
}

type StatusDotProps = {
  tone?: Exclude<PillTone, 'default'>
}

export function StatusDot({ tone = 'green' }: StatusDotProps) {
  return <i className={`dot ${tone}`} data-testid="status-dot" />
}

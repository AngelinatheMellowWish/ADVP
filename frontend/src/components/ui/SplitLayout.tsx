import type { ReactNode } from 'react'

export type SplitVariant = '2-1' | '1-2' | '3' | '3b' | 'settings'

const CLASSES: Record<SplitVariant, string> = {
  '2-1': 'split-2-1',
  '1-2': 'split-1-2',
  '3': 'split-3',
  '3b': 'split-3b',
  settings: 'settings-grid',
}

type SplitLayoutProps = {
  variant: SplitVariant
  className?: string
  children: ReactNode
}

export function SplitLayout({ variant, className, children }: SplitLayoutProps) {
  return (
    <div className={className ? `grid ${CLASSES[variant]} ${className}` : `grid ${CLASSES[variant]}`}>
      {children}
    </div>
  )
}

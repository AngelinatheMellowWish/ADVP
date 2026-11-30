import type { ReactNode } from 'react'

export function AboutColumn({ children }: { children: ReactNode }) {
  return <aside className="settings-about">{children}</aside>
}

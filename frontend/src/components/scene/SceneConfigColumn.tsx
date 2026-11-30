import type { ReactNode } from 'react'

type SceneConfigColumnProps = {
  children: ReactNode
}

export function SceneConfigColumn({ children }: SceneConfigColumnProps) {
  return <div className="scene-config">{children}</div>
}

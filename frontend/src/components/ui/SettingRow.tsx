import type { ReactNode } from 'react'

type SettingRowProps = {
  title: ReactNode
  description?: ReactNode
  children: ReactNode
}

export function SettingRow({ title, description, children }: SettingRowProps) {
  return (
    <div className="setting-row">
      <div>
        <div className="t">{title}</div>
        {description ? <div className="s">{description}</div> : null}
      </div>
      <div className="ctl">{children}</div>
    </div>
  )
}

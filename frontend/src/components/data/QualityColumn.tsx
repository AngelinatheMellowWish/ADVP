import type { ReactNode } from 'react'

import type { DatasetDetail } from '../../api/projects'
import { QualityPanel } from '../QualityPanel'

type QualityColumnProps = {
  dataset: DatasetDetail
  onChanged: () => void
  children?: ReactNode
}

export function QualityColumn({ dataset, onChanged, children }: QualityColumnProps) {
  return (
    <aside className="data-side">
      <QualityPanel dataset={dataset} onChanged={onChanged} />
      {children}
    </aside>
  )
}

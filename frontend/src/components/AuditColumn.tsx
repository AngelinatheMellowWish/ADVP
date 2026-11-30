import { AuditPanel } from './AuditPanel'
import { RawLogViewer } from './RawLogViewer'

type AuditColumnProps = {
  projectId: string
}

export function AuditColumn({ projectId }: AuditColumnProps) {
  return (
    <aside className="trace-audit">
      <AuditPanel projectId={projectId} />
      <RawLogViewer />
    </aside>
  )
}

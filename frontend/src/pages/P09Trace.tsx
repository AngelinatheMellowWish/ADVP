import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { getPipelineRun, type PipelineRun } from '../api/pipelines'
import { errorMessage } from '../api/projects'
import { AuditColumn } from '../components/AuditColumn'
import { TracePanel } from '../components/TracePanel'
import { PageHeader } from '../components/ui/PageHeader'
import { Pill } from '../components/ui/Pill'
import { SplitLayout } from '../components/ui/SplitLayout'

export function P09Trace() {
  const { t } = useTranslation()
  const { projectId } = useParams<{ projectId?: string }>()
  const [params] = useSearchParams()
  const runId = params.get('run')
  const [run, setRun] = useState<PipelineRun | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!runId) {
      setRun(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    getPipelineRun(runId)
      .then((payload) => {
        if (!cancelled) setRun(payload)
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(errorMessage(caught))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [runId])

  return (
    <section className="page trace-page" data-testid="page-p09">
      <PageHeader
        eyebrow={t('tracePage.eyebrow')}
        title={t('tracePage.title')}
        description={runId ? `${t('tracePage.run')} ${runId}` : t('tracePage.hint')}
        actions={
          <>
            <Pill tone="cyan">{t('tracePage.fullTrace')}</Pill>
            {projectId ? (
              <Link className="btn" to={`/projects/${projectId}/pipeline`}>
                {t('tracePage.backToPipeline')}
              </Link>
            ) : null}
          </>
        }
      />
      {error ? <p className="error-text">{error}</p> : null}
      {loading ? <p className="muted">{t('tracePage.loading')}</p> : null}
      {!runId ? <p className="muted">{t('tracePage.missingRun')}</p> : null}
      {run ? (
        <SplitLayout variant="2-1" className="trace-page-layout">
          <div className="trace-main">
            <TracePanel run={run} onRunChanged={setRun} />
          </div>
          <AuditColumn projectId={run.project_id} />
        </SplitLayout>
      ) : null}
    </section>
  )
}

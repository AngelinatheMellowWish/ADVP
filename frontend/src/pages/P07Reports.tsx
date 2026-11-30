import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { createReportExport } from '../api/exportJobs'
import {
  DEFAULT_REPORT_OUTLINE,
  getPipelineRun,
  getReportManifest,
  regeneratePipelineReport,
  reportDownloadUrl,
  reportPackageUrl,
  type PipelineRun,
  type ReportCustomSection,
  type ReportManifest,
  type ReportRegenerateInput,
  type ReportSection,
} from '../api/pipelines'
import { errorMessage } from '../api/projects'
import { ExportQueue } from '../components/ExportQueue'
import { ReportCustomSections } from '../components/ReportCustomSections'
import { ReportOutline } from '../components/ReportOutline'
import { ReportPreview } from '../components/ReportPreview'
import { FooterNote } from '../components/ui/FooterNote'
import { PageHeader } from '../components/ui/PageHeader'
import { SplitLayout } from '../components/ui/SplitLayout'

function formatBytes(value: number): string {
  if (!value) return '0 B'
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB']
  let size = value
  let unit = 0
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024
    unit += 1
  }
  return unit === 0 ? `${Math.round(size)} B` : `${size.toFixed(1)} ${units[unit]}`
}

export function P07Reports() {
  const { t } = useTranslation()
  const { projectId } = useParams<{ projectId?: string }>()
  const [params] = useSearchParams()
  const runId = params.get('run')

  const [run, setRun] = useState<PipelineRun | null>(null)
  const [manifest, setManifest] = useState<ReportManifest | null>(null)
  const [outline, setOutline] = useState<ReportSection[]>(DEFAULT_REPORT_OUTLINE)
  const [language, setLanguage] = useState<'zh' | 'en'>('zh')
  const [template, setTemplate] = useState<'standard' | 'compact'>('standard')
  const [conclusion, setConclusion] = useState('')
  const [includeChart, setIncludeChart] = useState(true)
  const [includeDerived, setIncludeDerived] = useState(false)
  const [customSections, setCustomSections] = useState<ReportCustomSection[]>([])
  const [queueRefresh, setQueueRefresh] = useState(0)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!runId) {
      setRun(null)
      setManifest(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    getPipelineRun(runId)
      .then(async (detail) => {
        if (cancelled) return
        setRun(detail)
        const report = await getReportManifest(runId)
        if (cancelled) return
        setManifest(report)
        setOutline(report.outline?.length ? report.outline : DEFAULT_REPORT_OUTLINE)
        setLanguage(report.language ?? 'zh')
        setTemplate(report.template ?? 'standard')
        setCustomSections(report.custom_sections ?? [])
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

  const draft: ReportRegenerateInput = {
    language,
    template,
    conclusion: conclusion.trim() || null,
    include_chart: includeChart,
    outline,
    chart_selection_ids: manifest?.chart_selection_ids,
    custom_sections: customSections,
  }

  async function regenerate() {
    if (!runId) return
    setBusy(true)
    setError(null)
    try {
      const result = await regeneratePipelineReport(runId, draft)
      const report = result.report.manifest as ReportManifest
      setManifest(report)
      setCustomSections(report.custom_sections ?? customSections)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  async function queueExport(format: 'html' | 'pdf') {
    if (!runId) return
    setBusy(true)
    setError(null)
    try {
      await createReportExport(runId, format)
      setQueueRefresh((value) => value + 1)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  if (!runId) {
    return (
      <section className="page" data-testid="page-p07">
        <h1>{t('reportPage.title')}</h1>
        <p className="muted">{t('reportPage.missingRun')}</p>
        {projectId ? (
          <Link className="btn" to={`/projects/${projectId}/pipeline`}>
            {t('reportPage.openPipeline')}
          </Link>
        ) : null}
      </section>
    )
  }

  return (
    <section className="page report-page" data-testid="page-p07">
      <PageHeader
        eyebrow={t('reportPage.eyebrow')}
        title={manifest?.dataset_name ?? t('reportPage.title')}
        description={`${t('reportPage.runLabel')} ${runId} · ${run?.status ?? '—'}`}
        actions={
          <Link className="btn" to={`/projects/${projectId}/pipeline?run=${runId}`}>
            {t('reportPage.backToPipeline')}
          </Link>
        }
      />

      {error ? (
        <p className="error-text" role="alert">
          {error}
        </p>
      ) : null}
      {loading ? <p className="muted">{t('reportPage.loading')}</p> : null}

      <SplitLayout variant="3b" className="report-layout">
        <aside className="card report-outline-column" aria-label={t('reportPage.outline')}>
          <div className="panel-title">
            <div>
              <h2>{t('reportPage.outline')}</h2>
              <p className="muted">{t('reportPage.outlineHint')}</p>
            </div>
          </div>
          <ReportOutline value={outline} onChange={setOutline} disabled={busy} />
          <ReportCustomSections
            value={customSections}
            onChange={setCustomSections}
            disabled={busy}
          />
        </aside>

        <div className="report-main">
        <section className="card" aria-label={t('reportPage.preview')}>
          <div className="panel-title">
            <h2>{t('reportPage.preview')}</h2>
            <span className="badge">{template}</span>
          </div>
          <ReportPreview runId={runId} draft={draft} />
          {manifest ? (
            <details className="chart-dependent-details">
              <summary>{t('reportPage.manifest')}</summary>
              <pre className="report-preview">
                {JSON.stringify(manifest, null, 2)}
              </pre>
            </details>
          ) : null}
        </section>

        <section
          className="card"
          data-testid="report-chart-list"
          aria-label={t('reportPage.charts')}
        >
          <h2>{t('reportPage.charts')}</h2>
          {manifest?.chart_selection_ids?.length ? (
            <ol className="report-chart-list">
              {manifest.chart_selection_ids.map((selectionId, index) => {
                const lineage = manifest.chart_lineage?.find(
                  (item) => item.selection_id === selectionId,
                )
                const capture = manifest.charts?.find(
                  (item) => item.selection_id === selectionId,
                )
                const blocked = capture && !capture.captured
                return (
                  <li key={`${selectionId}-${index}`}>
                    <strong>{lineage?.chart_id ?? selectionId}</strong> · {selectionId}
                    {lineage?.dataset_name ?? lineage?.dataset_id ? (
                      <span className="muted">
                        {' '}
                        · {lineage?.dataset_name ?? lineage?.dataset_id}
                      </span>
                    ) : null}
                    {capture ? (
                      <span className={blocked ? 'badge' : 'badge'}>
                        {' '}
                        {t(
                          blocked
                            ? 'reportPage.chartNotEmbedded'
                            : 'reportPage.chartEmbedded',
                        )}
                      </span>
                    ) : null}
                    {capture?.note ? (
                      <span className="muted"> · {capture.note}</span>
                    ) : null}
                    {lineage?.parent_selection_id ? (
                      <span className="muted">
                        {' '}
                        · {t('reportPage.parentSelection')}: {lineage.parent_selection_id}
                      </span>
                    ) : null}
                    {blocked && projectId && lineage?.dataset_id ? (
                      <Link
                        className="btn small"
                        to={`/projects/${projectId}/data?dataset=${lineage.dataset_id}`}
                      >
                        {t('reportPage.fixSensitive')}
                      </Link>
                    ) : null}
                  </li>
                )
              })}
            </ol>
          ) : (
            <p className="muted">{t('reportPage.emptyCharts')}</p>
          )}
        </section>

        <section
          className="card"
          data-testid="report-data-sources"
          aria-label={t('reportPage.dataSources')}
        >
          <h2>{t('reportPage.dataSources')}</h2>
          {manifest?.data_sources?.length ? (
            <div className="table-wrap">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>{t('reportPage.dataSourceRole')}</th>
                    <th>{t('reportPage.dataSourceKind')}</th>
                    <th>{t('reportPage.dataSourceLocation')}</th>
                    <th>SHA-256</th>
                    <th>{t('reportPage.dataSourceSize')}</th>
                  </tr>
                </thead>
                <tbody>
                  {manifest.data_sources.map((source) => (
                    <tr key={source.dataset_id}>
                      <td>
                        {source.role === 'chart'
                          ? t('reportPage.dataSourceChart')
                          : t('reportPage.dataSourceWorking')}
                        <span className="muted"> · {source.name}</span>
                      </td>
                      <td>{source.source_kind}</td>
                      <td>{source.location ?? source.source_path}</td>
                      <td title={source.sha256}>{source.sha256.slice(0, 12)}…</td>
                      <td>{formatBytes(source.size_bytes)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted">{t('reportPage.dataSourceEmpty')}</p>
          )}
        </section>

        </div>

        <div className="report-side">
        <section className="card" aria-label={t('reportPage.settings')}>
          <h2>{t('reportPage.settings')}</h2>
          <div className="stack-form">
            <label>
              {t('reportPage.language')}
              <select
                className="input"
                value={language}
                onChange={(event) => setLanguage(event.target.value as 'zh' | 'en')}
              >
                <option value="zh">中文</option>
                <option value="en">English</option>
              </select>
            </label>
            <label>
              {t('reportPage.template')}
              <select
                className="input"
                value={template}
                onChange={(event) =>
                  setTemplate(event.target.value as 'standard' | 'compact')
                }
              >
                <option value="standard">{t('reportPage.templates.standard')}</option>
                <option value="compact">{t('reportPage.templates.compact')}</option>
              </select>
            </label>
            <label>
              {t('reportPage.conclusion')}
              <textarea
                rows={3}
                value={conclusion}
                placeholder={t('reportPage.conclusionPlaceholder')}
                onChange={(event) => setConclusion(event.target.value)}
              />
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={includeChart}
                onChange={(event) => setIncludeChart(event.target.checked)}
              />
              {t('reportPage.includeChart')}
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={includeDerived}
                onChange={(event) => setIncludeDerived(event.target.checked)}
              />
              {t('reportPage.includeDerived')}
            </label>
            <button
              type="button"
              className="btn home-primary"
              onClick={() => void regenerate()}
              disabled={busy}
            >
              {busy ? t('reportPage.regenerating') : t('reportPage.regenerate')}
            </button>
          </div>

          <div className="inline-form">
            <button
              className="btn"
              type="button"
              onClick={() => void queueExport('html')}
              disabled={busy}
            >
              {t('reportPage.queue.queueHtml')}
            </button>
            <button
              className="btn"
              type="button"
              onClick={() => void queueExport('pdf')}
              disabled={busy}
            >
              {t('reportPage.queue.queuePdf')}
            </button>
          </div>
          <div className="inline-form">
            <a className="btn" href={reportDownloadUrl(runId, 'md')}>
              {t('reportPage.downloadMd')}
            </a>
            <a className="btn" href={reportDownloadUrl(runId, 'html')}>
              {t('reportPage.downloadHtml')}
            </a>
        <a className="btn" href={reportDownloadUrl(runId, 'pdf')}>
          {t('reportPage.downloadPdf')}
        </a>
        <a className="btn" href={reportDownloadUrl(runId, 'docx')}>
          {t('reportPage.downloadDocx')}
        </a>
          </div>
          <div className="inline-form">
            <a
              className="btn"
              href={reportPackageUrl(runId, includeDerived)}
              download
            >
              {t('reportPage.package')}
            </a>
          </div>
          <p className="muted">{t('reportPage.packageHint')}</p>
        </section>

          <ExportQueue projectId={projectId} runId={runId} refreshKey={queueRefresh} />
        </div>
      </SplitLayout>

      <FooterNote
        left={`ADVP · ${t('reportPage.title')}`}
        right={runId}
      />
    </section>
  )
}


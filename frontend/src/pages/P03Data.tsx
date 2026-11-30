import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'

import { computeDatasetAnalysis, type DatasetAnalysis } from '../api/analysis'
import {
  errorMessage,
  exportSampleCsv,
  exportSampleParquet,
  getDataset,
  getPreview,
  reprofileDataset,
  updateProfileOverrides,
  type DatasetDetail,
} from '../api/projects'
import { listProviders, type Provider } from '../api/providers'
import { AnalysisCharts } from '../components/AnalysisCharts'
import { AiContextPreview } from '../components/AiContextPreview'
import { FieldListCard } from '../components/data/FieldListCard'
import { MissingnessHeatmap } from '../components/data/MissingnessHeatmap'
import { PreviewTableCard } from '../components/data/PreviewTableCard'
import { QualityColumn } from '../components/data/QualityColumn'
import { Card, CardBody, CardHeader } from '../components/ui/Card'
import { FooterNote } from '../components/ui/FooterNote'
import { PageHeader } from '../components/ui/PageHeader'
import { Pill } from '../components/ui/Pill'
import { SplitLayout } from '../components/ui/SplitLayout'

const PAGE_SIZE = 10
const TYPE_OVERRIDE_TYPES = ['int', 'float', 'string', 'bool', 'date', 'datetime'] as const

export function P03Data() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const datasetId = params.get('dataset')
  const [dataset, setDataset] = useState<DatasetDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [analysis, setAnalysis] = useState<DatasetAnalysis | null>(null)
  const [computing, setComputing] = useState(false)
  const [providers, setProviders] = useState<Provider[]>([])
  const [showContext, setShowContext] = useState(false)
  const [page, setPage] = useState(0)
  const [pagedRows, setPagedRows] = useState<Record<string, unknown>[] | null>(null)
  const [paging, setPaging] = useState(false)
  const [sensitiveColumns, setSensitiveColumns] = useState<string[]>([])
  const [typeOverrides, setTypeOverrides] = useState<Record<string, string>>({})
  const [savingOverrides, setSavingOverrides] = useState(false)
  const [reprofiling, setReprofiling] = useState(false)
  const [overrideNotice, setOverrideNotice] = useState<string | null>(null)
  const [exportRows, setExportRows] = useState<'1000' | '10000' | '100000' | 'full'>('1000')
  const [exportConfirm, setExportConfirm] = useState(false)
  const [pendingFormat, setPendingFormat] = useState<'csv' | 'parquet'>('csv')
  const [exporting, setExporting] = useState(false)

  const load = useCallback(() => {
    if (!datasetId) {
      setDataset(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    getDataset(datasetId)
      .then((data) => {
        if (!cancelled) setDataset(data)
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(`${t('dataPage.loadFailed')} ${errorMessage(caught)}`)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, t])

  useEffect(() => load(), [load])

  useEffect(() => {
    let cancelled = false
    listProviders()
      .then((data) => {
        if (!cancelled) setProviders(data)
      })
      .catch(() => {
        if (!cancelled) setProviders([])
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    setPage(0)
    setPagedRows(null)
  }, [datasetId])

  useEffect(() => {
    if (!dataset) return
    setSensitiveColumns(
      dataset.profile.columns.filter((column) => column.sensitive).map((column) => column.name),
    )
    const raw = dataset.options.profile_overrides
    const stored =
      raw && typeof raw === 'object'
        ? (raw as Record<string, unknown>).type_overrides
        : undefined
    setTypeOverrides(
      stored && typeof stored === 'object'
        ? Object.fromEntries(
            Object.entries(stored).map(([column, value]) => [column, String(value)]),
          )
        : {},
    )
  }, [dataset])

  async function changePage(next: number) {
    if (!dataset) return
    const total = Math.max(
      1,
      Math.ceil(Math.max(dataset.row_count, dataset.preview.length) / PAGE_SIZE),
    )
    if (next < 0 || next >= total) return
    setPaging(true)
    setError(null)
    try {
      if (next === 0) {
        setPagedRows(null)
      } else {
        const response = await getPreview(dataset.id, PAGE_SIZE, next * PAGE_SIZE)
        setPagedRows(response.rows)
      }
      setPage(next)
    } catch (caught) {
      setError(`${t('dataPage.previewFailed')} ${errorMessage(caught)}`)
    } finally {
      setPaging(false)
    }
  }

  function toggleSensitive(column: string, checked: boolean) {
    setSensitiveColumns((current) =>
      checked
        ? [...current.filter((item) => item !== column), column]
        : current.filter((item) => item !== column),
    )
  }

  function changeTypeOverride(column: string, value: string) {
    setTypeOverrides((current) => {
      const next = { ...current }
      if (value) {
        next[column] = value
      } else {
        delete next[column]
      }
      return next
    })
  }

  async function saveOverrides() {
    if (!dataset) return
    setSavingOverrides(true)
    setError(null)
    setOverrideNotice(null)
    try {
      await updateProfileOverrides(dataset.id, {
        sensitive_columns: sensitiveColumns,
        type_overrides: typeOverrides,
      })
      setOverrideNotice(t('dataPage.overridesSaved'))
      load()
    } catch (caught) {
      setError(`${t('dataPage.overridesFailed')} ${errorMessage(caught)}`)
    } finally {
      setSavingOverrides(false)
    }
  }

  async function recomputeStatistics() {
    if (!dataset) return
    setReprofiling(true)
    setError(null)
    setOverrideNotice(null)
    try {
      await reprofileDataset(dataset.id)
      setOverrideNotice(t('dataPage.reprofileDone'))
      load()
    } catch (caught) {
      setError(`${t('dataPage.reprofileFailed')} ${errorMessage(caught)}`)
    } finally {
      setReprofiling(false)
    }
  }

  function downloadBlob(blob: Blob, name: string) {
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = name
    link.click()
    URL.revokeObjectURL(url)
  }

  async function exportSample(rows: number | 'full', parquet = false) {
    if (!dataset) return
    if (rows === 'full' && !exportConfirm) {
      setPendingFormat(parquet ? 'parquet' : 'csv')
      setExportConfirm(true)
      return
    }
    setExporting(true)
    setError(null)
    try {
      const blob = parquet
        ? await exportSampleParquet(dataset.id, rows)
        : await exportSampleCsv(dataset.id, rows)
      const extension = parquet ? 'parquet' : 'csv'
      downloadBlob(
        blob,
        `${dataset.name.replace(/[^\w.-]+/g, '-') || 'sample'}-sample.${extension}`,
      )
      setExportConfirm(false)
    } catch (caught) {
      setError(`${t('dataPage.exportFailed')} ${errorMessage(caught)}`)
    } finally {
      setExporting(false)
    }
  }

  async function computeAnalysis() {
    if (!dataset) return
    setComputing(true)
    setError(null)
    try {
      setAnalysis((await computeDatasetAnalysis(dataset.id)).analysis)
    } catch (caught) {
      setError(`${t('dataPage.analysisFailed')} ${errorMessage(caught)}`)
    } finally {
      setComputing(false)
    }
  }

  const totalPages = dataset
    ? Math.max(
        1,
        Math.ceil(Math.max(dataset.row_count, dataset.preview.length) / PAGE_SIZE),
      )
    : 1
  const previewRows = dataset
    ? page === 0 || !pagedRows
      ? dataset.preview.slice(0, PAGE_SIZE)
      : pagedRows
    : []

  if (!datasetId) {
    return (
      <section className="page" data-testid="page-p03">
        <h1>{t('dataPage.title')}</h1>
        <p className="muted">{t('dataPage.missing')}</p>
      </section>
    )
  }

  return (
    <section className="page data-page" data-testid="page-p03">
      <PageHeader
        eyebrow={t('dataPage.eyebrow')}
        title={dataset?.name ?? t('dataPage.title')}
        description={
          dataset
            ? `${t('dataPage.rows', { count: dataset.row_count })} · ${t('dataPage.columns', {
                count: dataset.column_count,
              })}${dataset.sampled ? ` · ${t('dataPage.sampled')}` : ''}`
            : undefined
        }
        actions={
          dataset ? (
            <>
              <Pill tone="green">{t('dataPage.score', { score: dataset.quality_score })}</Pill>
              <Link className="btn" to={`/projects/${dataset.project_id}/import`}>
                {t('dataPage.changeData')}
              </Link>
              <Link
                className="btn home-primary"
                to={`/projects/${dataset.project_id}/pipeline?dataset=${dataset.id}`}
              >
                {t('dataPage.startAnalysis')}
              </Link>
            </>
          ) : undefined
        }
      />

      {loading ? <p className="muted">{t('dataPage.loading')}</p> : null}
      {error ? (
        <p className="error-text" role="alert">
          {error}
        </p>
      ) : null}

      {dataset ? (
        <SplitLayout variant="3" className="data-layout">
          <div className="data-fields">
            <FieldListCard dataset={dataset} />

            <Card data-testid="profile-overrides">
              <CardHeader title={t('dataPage.overridesTitle')} />
              <CardBody>
                <p className="muted">{t('dataPage.overridesHint')}</p>
                <h4>{t('dataPage.sensitiveTitle')}</h4>
                <div className="override-columns">
                  {dataset.schema_definition.columns.map((column) => (
                    <label key={column.name} className="override-option">
                      <input
                        type="checkbox"
                        aria-label={t('dataPage.sensitiveColumn', { column: column.name })}
                        checked={sensitiveColumns.includes(column.name)}
                        onChange={(event) =>
                          toggleSensitive(column.name, event.target.checked)
                        }
                      />
                      <span>{column.name}</span>
                    </label>
                  ))}
                </div>
                <h4>{t('dataPage.typeOverridesTitle')}</h4>
                <div className="override-columns">
                  {dataset.schema_definition.columns.map((column) => (
                    <label key={column.name} className="override-option">
                      <span>{column.name}</span>
                      <select
                        aria-label={t('dataPage.typeOverrideFor', { column: column.name })}
                        value={typeOverrides[column.name] ?? ''}
                        onChange={(event) =>
                          changeTypeOverride(column.name, event.target.value)
                        }
                      >
                        <option value="">{t('dataPage.typeAuto')}</option>
                        {TYPE_OVERRIDE_TYPES.map((typeName) => (
                          <option key={typeName} value={typeName}>
                            {t(`dataPage.types.${typeName}`)}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
                <div className="import-actions">
                  <button
                    className="btn"
                    type="button"
                    onClick={saveOverrides}
                    disabled={savingOverrides}
                  >
                    {savingOverrides
                      ? t('dataPage.savingOverrides')
                      : t('dataPage.saveOverrides')}
                  </button>
                  <button
                    className="btn"
                    type="button"
                    onClick={recomputeStatistics}
                    disabled={reprofiling}
                  >
                    {reprofiling ? t('dataPage.reprofiling') : t('dataPage.reprofile')}
                  </button>
                </div>
                {overrideNotice ? (
                  <p className="muted" role="status">
                    {overrideNotice}
                  </p>
                ) : null}
              </CardBody>
            </Card>
          </div>

          <div className="data-main">
            <PreviewTableCard
              dataset={dataset}
              rows={previewRows}
              page={page}
              totalPages={totalPages}
              paging={paging}
              onPage={changePage}
            />
            <MissingnessHeatmap profile={dataset.profile} />
            <AnalysisCharts dataset={dataset} analysis={analysis} />
          </div>

          <QualityColumn dataset={dataset} onChanged={() => load()}>
            <Card>
              <CardHeader
                title={t('dataPage.analysisTitle')}
                subtitle={
                  analysis
                    ? t('dataPage.analysisSummary', { size: analysis.sample_size })
                    : undefined
                }
              />
              <CardBody>
                <div className="import-actions">
                  <button
                    className="btn"
                    type="button"
                    onClick={computeAnalysis}
                    disabled={computing}
                  >
                    {computing ? t('dataPage.computing') : t('dataPage.computeAnalysis')}
                  </button>
                  <button
                    className="btn"
                    type="button"
                    onClick={() => setShowContext(true)}
                  >
                    {t('dataPage.aiContext')}
                  </button>
                </div>
              </CardBody>
            </Card>

            <Card>
              <CardHeader title={t('dataPage.exportTitle')} />
              <CardBody>
                <p className="muted">{t('dataPage.exportHint')}</p>
                <label htmlFor="export-rows">{t('dataPage.exportRows')}</label>
                <select
                  id="export-rows"
                  className="input"
                  value={exportRows}
                  onChange={(event) =>
                    setExportRows(
                      event.target.value as '1000' | '10000' | '100000' | 'full',
                    )
                  }
                >
                  <option value="1000">{t('dataPage.exportRowOptions.1000')}</option>
                  <option value="10000">{t('dataPage.exportRowOptions.10000')}</option>
                  <option value="100000">{t('dataPage.exportRowOptions.100000')}</option>
                  <option value="full">{t('dataPage.exportRowOptions.full')}</option>
                </select>
                <div className="import-actions">
                  <button
                    className="btn"
                    type="button"
                    onClick={() =>
                      void exportSample(exportRows === 'full' ? 'full' : Number(exportRows))
                    }
                    disabled={exporting}
                  >
                    {exporting ? t('dataPage.exporting') : t('dataPage.exportCsv')}
                  </button>
                  <button
                    className="btn"
                    type="button"
                    onClick={() =>
                      void exportSample(
                        exportRows === 'full' ? 'full' : Number(exportRows),
                        true,
                      )
                    }
                    disabled={exporting}
                  >
                    {exporting ? t('dataPage.exporting') : t('dataPage.exportParquet')}
                  </button>
                </div>
                <p className="muted">{t('dataPage.exportMaskingNote')}</p>
              </CardBody>
            </Card>
          </QualityColumn>
        </SplitLayout>
      ) : null}

      {dataset ? (
        <FooterNote
          left={`${t('dataPage.sourceFile')}: ${dataset.source_path}`}
          right={dataset.source_sha256 ? `SHA-256 ${dataset.source_sha256.slice(0, 12)}…` : undefined}
        />
      ) : null}

      {dataset && showContext ? (
        <AiContextPreview
          dataset={dataset}
          providers={providers}
          onClose={() => setShowContext(false)}
        />
      ) : null}

      {exportConfirm ? (
        <div className="modal-backdrop">
          <div className="modal" role="dialog" aria-modal="true">
            <h2>{t('dataPage.exportFullTitle')}</h2>
            <p className="muted">{t('dataPage.exportFullHint')}</p>
            <div className="modal-actions">
              <button className="btn" type="button" onClick={() => setExportConfirm(false)}>
                {t('common.cancel')}
              </button>
              <button
                className="btn home-primary"
                type="button"
                onClick={() => void exportSample('full', pendingFormat === 'parquet')}
                disabled={exporting}
              >
                {t('dataPage.exportFullConfirm')}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  )
}

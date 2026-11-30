import { useTranslation } from 'react-i18next'

import type { ColumnProfile, DatasetDetail } from '../../api/projects'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { Pill } from '../ui/Pill'

type PreviewTableCardProps = {
  dataset: DatasetDetail
  rows: Record<string, unknown>[]
  page: number
  totalPages: number
  paging: boolean
  onPage: (next: number) => void
}

function statText(value: unknown): string {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return Number.isInteger(value) ? String(value) : String(Math.round(value * 100) / 100)
  }
  return '—'
}

function headerStats(
  profile: ColumnProfile | undefined,
  t: (key: string, options?: Record<string, unknown>) => string,
): string | null {
  if (!profile) return null
  const stats = profile.stats
  if (['integer', 'number', 'geo_coordinate'].includes(profile.semantic_type)) {
    if (stats.mean !== undefined || stats.min !== undefined || stats.max !== undefined) {
      return t('dataPage.headerStatNumeric', {
        mean: statText(stats.mean),
        min: statText(stats.min),
        max: statText(stats.max),
      })
    }
  }
  if (['date', 'datetime', 'time'].includes(profile.semantic_type)) {
    if (stats.min !== undefined || stats.max !== undefined) {
      return t('dataPage.headerStatRange', {
        min: statText(stats.min),
        max: statText(stats.max),
      })
    }
  }
  if (stats.min_length !== undefined || stats.max_length !== undefined) {
    return t('dataPage.headerStatText', {
      min: statText(stats.min_length),
      max: statText(stats.max_length),
      avg: statText(stats.avg_length),
    })
  }
  return null
}

export function PreviewTableCard({
  dataset,
  rows,
  page,
  totalPages,
  paging,
  onPage,
}: PreviewTableCardProps) {
  const { t } = useTranslation()

  return (
    <Card className="data-preview-card">
      <CardHeader
        title={t('dataPage.previewTitle')}
        subtitle={t('dataPage.rows', { count: dataset.row_count })}
        actions={dataset.sampled ? <Pill tone="cyan">{t('dataPage.sampledBadge')}</Pill> : null}
      />
      <CardBody className="data-preview-body">
        <div className="table-wrap">
          <table className="preview-table">
            <thead>
              <tr>
                {dataset.schema_definition.columns.map((column) => {
                  const profile = dataset.profile.columns.find(
                    (item) => item.name === column.name,
                  )
                  const stats = headerStats(profile, t)
                  return (
                    <th key={column.name} title={stats ?? undefined}>
                      <div>{column.name}</div>
                      {stats ? (
                        <small
                          className="muted th-stats"
                          data-testid={`header-stats-${column.name}`}
                        >
                          {stats}
                        </small>
                      ) : null}
                    </th>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <tr key={`${page}-${index}`}>
                  {dataset.schema_definition.columns.map((column) => (
                    <td key={column.name}>{String(row[column.name] ?? '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="pagination import-actions">
          <button
            className="btn"
            type="button"
            aria-label={t('dataPage.previousPage')}
            onClick={() => onPage(page - 1)}
            disabled={page === 0 || paging}
          >
            {t('dataPage.previousPage')}
          </button>
          <span className="muted" data-testid="preview-page">
            {t('dataPage.pageInfo', { page: page + 1, total: totalPages })}
          </span>
          <button
            className="btn"
            type="button"
            aria-label={t('dataPage.nextPage')}
            onClick={() => onPage(page + 1)}
            disabled={page + 1 >= totalPages || paging}
          >
            {t('dataPage.nextPage')}
          </button>
        </div>
      </CardBody>
    </Card>
  )
}

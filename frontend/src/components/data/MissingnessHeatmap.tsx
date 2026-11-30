import { useTranslation } from 'react-i18next'

import type { Profile } from '../../api/projects'
import { Card, CardBody, CardHeader } from '../ui/Card'

type MissingnessHeatmapProps = {
  profile: Profile
}

export function MissingnessHeatmap({ profile }: MissingnessHeatmapProps) {
  const { t } = useTranslation()
  const pattern = profile.missingness
  if (!pattern || !pattern.periods?.length || !pattern.fields?.length) {
    return null
  }
  const lookup = new Map(
    pattern.cells.map((cell) => [`${cell.period}|${cell.field}`, cell]),
  )
  return (
    <Card
      data-testid="missingness-heatmap"
      aria-label={t('dataPage.missingnessTitle')}
    >
      <CardHeader
        title={t('dataPage.missingnessTitle')}
        subtitle={t('dataPage.missingnessHint', {
          column: pattern.time_column ?? '—',
        })}
      />
      <CardBody>
        <div className="missingness-scroll">
          <table className="missingness-grid">
            <thead>
              <tr>
                <th scope="col">{pattern.time_column ?? '—'}</th>
                {pattern.fields.map((field) => (
                  <th key={field} scope="col">
                    {field}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pattern.periods.map((period) => (
                <tr key={period}>
                  <th scope="row">{period}</th>
                  {pattern.fields.map((field) => {
                    const cell = lookup.get(`${period}|${field}`)
                    const rate = cell?.rate ?? 0
                    return (
                      <td
                        key={field}
                        data-testid={`missingness-${period}-${field}`}
                        data-rate={rate}
                        title={`${field} · ${period}: ${cell?.missing ?? 0}/${
                          cell?.total ?? 0
                        } (${(rate * 100).toFixed(1)}%)`}
                        style={{
                          background: `rgba(248, 113, 113, ${Math.min(
                            0.85,
                            0.06 + rate * 0.8,
                          )})`,
                        }}
                      >
                        {cell?.total ? `${Math.round(rate * 100)}%` : '—'}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {pattern.truncated ? (
          <p className="muted">{t('dataPage.missingnessTruncated')}</p>
        ) : null}
        {pattern.overall ? (
          <p className="muted">
            {t('dataPage.missingnessOverall', {
              missing: pattern.overall.missing_cells,
              total: pattern.overall.total_cells,
              rate: (pattern.overall.rate * 100).toFixed(1),
            })}
          </p>
        ) : null}
      </CardBody>
    </Card>
  )
}

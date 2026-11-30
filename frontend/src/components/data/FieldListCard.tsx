import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import type { DatasetDetail } from '../../api/projects'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { Pill } from '../ui/Pill'

type FieldListCardProps = {
  dataset: DatasetDetail
}

export function FieldListCard({ dataset }: FieldListCardProps) {
  const { t } = useTranslation()
  const [query, setQuery] = useState('')
  const columns = dataset.schema_definition.columns
  const profiles = new Map(dataset.profile.columns.map((column) => [column.name, column]))
  const needle = query.trim().toLowerCase()
  const visible = needle
    ? columns.filter((column) => column.name.toLowerCase().includes(needle))
    : columns

  return (
    <Card className="data-fields-card">
      <CardHeader title={t('dataPage.fieldsTitle')} subtitle={columns.length} />
      <CardBody className="data-fields-body">
        <input
          className="input"
          type="search"
          aria-label={t('dataPage.fieldSearch')}
          placeholder={t('dataPage.fieldSearch')}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {visible.length === 0 ? (
          <p className="muted field-list-count">{t('dataPage.fieldListEmpty')}</p>
        ) : (
          <ul className="field-list" data-testid="field-list">
            {visible.map((column) => {
              const profile = profiles.get(column.name)
              const missing = profile
                ? `${Math.round(profile.null_rate * 1000) / 10}%`
                : '—'
              const unique = profile ? profile.n_unique : column.cardinality
              return (
                <li
                  key={column.name}
                  className="field-item"
                  data-testid={`field-item-${column.name}`}
                >
                  <div className="field-item-main">
                    <div className="t">{column.name}</div>
                    <div className="s">
                      {t('dataPage.fieldMeta', {
                        type: column.semantic_type,
                        missing,
                        unique,
                      })}
                    </div>
                  </div>
                  {profile?.sensitive ? (
                    <Pill tone="amber">{t('dataPage.fieldSensitive')}</Pill>
                  ) : null}
                  {profile && profile.null_rate > 0 ? (
                    <Pill tone="amber">{t('dataPage.fieldMissing')}</Pill>
                  ) : null}
                </li>
              )
            })}
          </ul>
        )}
        <p className="muted field-list-count">
          {t('dataPage.fieldsCount', { shown: visible.length, total: columns.length })}
        </p>
      </CardBody>
    </Card>
  )
}

import type { DragEvent } from 'react'
import { useTranslation } from 'react-i18next'

import type { Provider } from '../../api/providers'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { Pill, StatusDot } from '../ui/Pill'

type ProviderListCardProps = {
  providers: Provider[]
  selectedId: string | null
  busy: boolean
  onSelect: (provider: Provider) => void
  onCreate: () => void
  onDragStart: (id: string) => void
  onDragEnd: () => void
  onDragOver: (event: DragEvent<HTMLButtonElement>) => void
  onDrop: (id: string) => void
}

function initials(name: string): string {
  const trimmed = name.trim()
  if (!trimmed) return 'AI'
  return trimmed.slice(0, 2).toUpperCase()
}

export function ProviderListCard({
  providers,
  selectedId,
  busy,
  onSelect,
  onCreate,
  onDragStart,
  onDragEnd,
  onDragOver,
  onDrop,
}: ProviderListCardProps) {
  const { t } = useTranslation()

  return (
    <Card className="provider-list-card">
      <CardHeader
        title={t('providersPage.list.title')}
        subtitle={t('providersPage.list.count', { count: providers.length })}
        actions={
          <button className="btn" type="button" onClick={onCreate} disabled={busy}>
            {t('providersPage.list.add')}
          </button>
        }
      />
      <CardBody>
        <ul className="provider-list">
          {providers.map((provider) => (
            <li key={provider.id}>
              <button
                type="button"
                className={`provider-item ${provider.id === selectedId ? 'on' : ''}`}
                data-testid={`provider-item-${provider.id}`}
                draggable={!busy}
                onClick={() => onSelect(provider)}
                onDragStart={() => onDragStart(provider.id)}
                onDragEnd={onDragEnd}
                onDragOver={onDragOver}
                onDrop={(event) => {
                  event.preventDefault()
                  onDrop(provider.id)
                }}
                disabled={busy}
              >
                <span className="provider-logo">{initials(provider.name)}</span>
                <span className="provider-item-main">
                  <span className="t">
                    {provider.name}
                    {provider.is_default ? ` · ${t('providersPage.list.default')}` : ''}
                  </span>
                  <span className="s">
                    {provider.kind} · {provider.model} ·{' '}
                    {provider.has_key
                      ? `****${provider.key_last4 ?? ''}`
                      : t('providersPage.controls.missingKey')}
                  </span>
                </span>
                <span
                  className={`pill ${provider.has_key ? 'green' : 'amber'} st`}
                  data-testid={`provider-status-${provider.id}`}
                >
                  <StatusDot tone={provider.has_key ? 'green' : 'amber'} />
                  {provider.has_key
                    ? t('providersPage.controls.configured')
                    : t('providersPage.controls.missingKey')}
                </span>
              </button>
            </li>
          ))}
          {providers.length === 0 ? (
            <li className="muted">{t('providersPage.list.empty')}</li>
          ) : null}
        </ul>
        <div className="provider-fallback">
          <div className="tiny muted">{t('providersPage.list.fallback')}</div>
          <div className="chips">
            {providers.map((provider, index) => (
              <Pill key={provider.id} tone={index === 0 ? 'cyan' : 'violet'}>
                {index + 1} · {provider.name}
              </Pill>
            ))}
            <Pill>{t('providersPage.list.ruleFallback')}</Pill>
          </div>
        </div>
      </CardBody>
    </Card>
  )
}

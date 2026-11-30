import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import type { Provider } from '../../api/providers'
import { Card, CardBody, CardHeader } from '../ui/Card'

type ProviderConfigCardProps = {
  selected: Provider | null
  busy: boolean
  onRemove: () => void
  children: ReactNode
}

export function ProviderConfigCard({
  selected,
  busy,
  onRemove,
  children,
}: ProviderConfigCardProps) {
  const { t } = useTranslation()

  return (
    <Card className="provider-config-card">
      <CardHeader
        title={
          selected
            ? t('providersPage.config.edit', { name: selected.name })
            : t('providersPage.config.create')
        }
        actions={
          <button className="btn" type="button" onClick={onRemove} disabled={!selected || busy}>
            {t('providersPage.config.remove')}
          </button>
        }
      />
      <CardBody className="provider-form">{children}</CardBody>
    </Card>
  )
}

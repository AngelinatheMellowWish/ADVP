import { useTranslation } from 'react-i18next'

import { ProviderPanel } from '../components/ProviderPanel'
import { PageHeader } from '../components/ui/PageHeader'
import { Pill, StatusDot } from '../components/ui/Pill'

export function P08Providers() {
  const { t } = useTranslation()

  return (
    <section className="page" data-testid="page-p08">
      <PageHeader
        eyebrow="PROVIDERS / CREDENTIALS"
        title={t('providersPage.title')}
        description={t('providersPage.hint')}
        actions={
          <Pill tone="green">
            <StatusDot tone="green" />
            {t('providersPage.health')}
          </Pill>
        }
      />
      <section
        className="provider-page-layout provider-panel"
        data-testid="provider-panel"
        aria-label={t('providersPage.title')}
      >
        <ProviderPanel />
      </section>
    </section>
  )
}

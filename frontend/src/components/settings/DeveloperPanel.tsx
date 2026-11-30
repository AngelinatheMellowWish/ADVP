import { useTranslation } from 'react-i18next'

import { CleanupPanel } from '../CleanupPanel'
import { SettingsSection } from '../SettingsSection'

type DeveloperPanelProps = {
  busy: boolean
  resetConfirm: boolean
  onRequestReset: () => void
  onCancelReset: () => void
  onConfirmReset: () => void
}

export function DeveloperPanel({
  busy,
  resetConfirm,
  onRequestReset,
  onCancelReset,
  onConfirmReset,
}: DeveloperPanelProps) {
  const { t } = useTranslation()

  return (
    <SettingsSection
      title={t('settingsPage.sections.developer')}
      description={t('settingsPage.sectionHints.developer')}
    >
      <p className="muted">{t('settingsPage.developerHint')}</p>
      <div className="button-row">
        <button
          className="btn"
          type="button"
          onClick={onRequestReset}
          disabled={busy}
          data-testid="settings-reset"
        >
          {t('settingsPage.reset')}
        </button>
        <a className="btn" href="/api/diagnostics/bundle" download>
          {t('settingsPage.diagnostics')}
        </a>
      </div>
      {resetConfirm ? (
        <div className="card" data-testid="settings-reset-confirm">
          <p className="error-text">{t('settingsPage.resetWarning')}</p>
          <div className="button-row">
            <button
              className="btn home-primary"
              type="button"
              onClick={onConfirmReset}
              disabled={busy}
              data-testid="settings-reset-confirm-button"
            >
              {t('settingsPage.resetConfirm')}
            </button>
            <button className="btn" type="button" onClick={onCancelReset}>
              {t('common.cancel')}
            </button>
          </div>
        </div>
      ) : null}
      <CleanupPanel />
    </SettingsSection>
  )
}

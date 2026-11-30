import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import {
  getProviderSecurityStatus,
  type ProviderSecurityStatus,
} from '../../api/providers'
import { BudgetSettings } from '../BudgetSettings'
import { Card, CardBody, CardHeader } from '../ui/Card'

type BudgetSecurityColumnProps = {
  busy: boolean
  onClearProviderKeys: () => void
  onClearDatabaseCredentials: () => void
}

export function BudgetSecurityColumn({
  busy,
  onClearProviderKeys,
  onClearDatabaseCredentials,
}: BudgetSecurityColumnProps) {
  const { t } = useTranslation()
  const [status, setStatus] = useState<ProviderSecurityStatus | null>(null)

  useEffect(() => {
    let cancelled = false
    getProviderSecurityStatus()
      .then((value) => {
        if (!cancelled) setStatus(value)
      })
      .catch(() => {
        if (!cancelled) setStatus(null)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const storage = status?.credential_storage ?? t('providersPage.security.storageValue')
  const redaction = status?.log_redaction === false
    ? t('providersPage.securityDetails.redactionDisabled')
    : t('providersPage.security.redactionValue')
  const egress = t('providersPage.security.egressValue')
  const scan = status?.key_scan
    ? status.key_scan === 'unavailable'
      ? t('providersPage.securityDetails.scanUnavailable')
      : status.key_scan
    : t('providersPage.security.scanValue')

  return (
    <div className="provider-budget-security">
      <BudgetSettings />
      <Card className="provider-security-card" data-testid="provider-security-card">
        <CardHeader title={t('providersPage.security.title')} subtitle="SECURITY" />
        <CardBody>
          <div className="status-row">
            <span className="lbl">{t('providersPage.security.storage')}</span>
            <span className="val">{storage}</span>
          </div>
          <div className="status-row">
            <span className="lbl">{t('providersPage.security.redaction')}</span>
            <span className="val">{redaction}</span>
          </div>
          <div className="status-row">
            <span className="lbl">{t('providersPage.security.egress')}</span>
            <span className="val">{egress}</span>
          </div>
          <div className="status-row">
            <span className="lbl">{t('providersPage.security.scan')}</span>
            <span className="val">{scan}</span>
          </div>
          {status?.providers_with_key != null && status?.providers_without_key != null ? (
            <div className="status-row">
              <span className="lbl">{t('providersPage.securityDetails.providerKeys')}</span>
              <span className="val">
                {t('providersPage.securityDetails.providerKeysValue', {
                  withKey: status.providers_with_key,
                  withoutKey: status.providers_without_key,
                })}
              </span>
            </div>
          ) : null}
          <div className="provider-security-actions">
            <button className="btn" type="button" onClick={onClearProviderKeys} disabled={busy}>
              {t('providersPage.controls.clearProviderKeys')}
            </button>
            <button
              className="btn"
              type="button"
              onClick={onClearDatabaseCredentials}
              disabled={busy}
            >
              {t('providersPage.controls.clearDatabaseCredentials')}
            </button>
          </div>
        </CardBody>
      </Card>
    </div>
  )
}

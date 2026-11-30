import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { errorMessage } from '../../api/projects'
import { getRepository, type RepositoryInfo } from '../../api/system'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { Pill } from '../ui/Pill'

export function RepositoryPanel() {
  const { t } = useTranslation()
  const [info, setInfo] = useState<RepositoryInfo | null>(null)
  const [revealed, setRevealed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getRepository(false)
      .then((payload) => {
        if (!cancelled) setInfo(payload)
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(errorMessage(caught))
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function reveal() {
    setBusy(true)
    setError(null)
    try {
      setInfo(await getRepository(true))
      setRevealed(true)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  const rows: [string, string][] = info
    ? [
        [t('settingsPage.repositoryInfo.publicRepo'), info.public_repo],
        [t('settingsPage.repositoryInfo.privateRepo'), info.private_repo],
        [t('settingsPage.repositoryInfo.branchProtection'), info.branch_protection],
        [t('settingsPage.repositoryInfo.ci'), info.ci],
        [t('settingsPage.repositoryInfo.security'), info.security],
        [t('settingsPage.repositoryInfo.commitConvention'), info.commit_convention],
      ]
    : []

  return (
    <Card data-testid="repo-info">
      <CardHeader
        title={t('settingsPage.repositoryInfo.title')}
        subtitle={
          info?.redacted
            ? t('settingsPage.repositoryInfo.redacted')
            : t('settingsPage.repositoryInfo.revealed')
        }
        actions={
          <Pill tone={info?.redacted ? 'violet' : 'green'}>
            {info?.redacted
              ? t('settingsPage.repositoryInfo.redacted')
              : t('settingsPage.repositoryInfo.revealed')}
          </Pill>
        }
      />
      <CardBody>
        <p className="muted">{t('settingsPage.repositoryInfo.hint')}</p>
        {error ? (
          <p className="error-text" role="alert">
            {error}
          </p>
        ) : null}
        {rows.map(([label, value]) => (
          <div className="status-row" key={label}>
            <span className="lbl">{label}</span>
            <span className="val">{value}</span>
          </div>
        ))}
        {!revealed ? (
          <button className="btn" type="button" onClick={() => void reveal()} disabled={busy}>
            {t('settingsPage.repositoryInfo.reveal')}
          </button>
        ) : null}
        <p className="muted">{t('settingsPage.repositoryInfo.exportNote')}</p>
      </CardBody>
    </Card>
  )
}


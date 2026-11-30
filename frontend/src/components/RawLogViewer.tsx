import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { getRawLogs, type RawLogEntry } from '../api/logs'
import { errorMessage } from '../api/projects'
import { Card, CardBody, CardHeader } from './ui/Card'
import { Pill } from './ui/Pill'

export function RawLogViewer() {
  const { t } = useTranslation()
  const [entries, setEntries] = useState<RawLogEntry[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const payload = await getRawLogs(200)
      setEntries(payload.entries)
    } catch (caught) {
      setError(errorMessage(caught))
      setEntries(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card className="raw-log-viewer" data-testid="raw-log-viewer">
      <CardHeader
        title={t('tracePage.rawLogs.title')}
        subtitle={t('tracePage.rawLogs.subtitle')}
        actions={<Pill tone="green">{t('tracePage.rawLogs.redacted')}</Pill>}
      />
      <CardBody>
        <p className="muted">{t('tracePage.rawLogs.hint')}</p>
        {entries === null ? (
          <button className="btn" type="button" onClick={() => void load()} disabled={loading}>
            {loading ? t('tracePage.rawLogs.loading') : t('tracePage.rawLogs.enable')}
          </button>
        ) : (
          <button className="btn" type="button" onClick={() => void load()} disabled={loading}>
            {loading ? t('tracePage.rawLogs.loading') : t('tracePage.rawLogs.refresh')}
          </button>
        )}

        {error ? (
          <p className="error-text" role="alert">
            {error}
          </p>
        ) : null}

        {entries ? (
          entries.length === 0 ? (
            <p className="muted">{t('tracePage.rawLogs.empty')}</p>
          ) : (
            <ul className="raw-log-list" data-testid="raw-log-list">
              {entries.map((entry, index) => (
                <li key={`${entry.ts ?? index}-${index}`}>
                  <span className="mono muted">{entry.ts ?? '—'}</span>
                  <span className="badge">{entry.level ?? '—'}</span>
                  <span className="raw-log-message">{entry.message ?? ''}</span>
                </li>
              ))}
            </ul>
          )
        ) : null}
      </CardBody>
    </Card>
  )
}

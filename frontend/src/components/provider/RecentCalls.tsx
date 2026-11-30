import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { errorMessage } from '../../api/projects'
import { getProviderRecentUsage, type ProviderUsage } from '../../api/providers'

type RecentCallsProps = {
  providerId: string | null
}

export function RecentCalls({ providerId }: RecentCallsProps) {
  const { t } = useTranslation()
  const [rows, setRows] = useState<ProviderUsage[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!providerId) {
      setRows([])
      return
    }
    setBusy(true)
    setError(null)
    try {
      setRows(await getProviderRecentUsage(providerId))
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }, [providerId])

  useEffect(() => {
    void load()
  }, [load])

  const items = Array.isArray(rows) ? rows : []
  return (
    <section className="provider-recent-calls" data-testid="provider-recent-calls">
      <div className="provider-subhead">
        <h4>{t('providersPage.recentCalls.title')}</h4>
        <button
          className="btn"
          type="button"
          onClick={() => void load()}
          disabled={!providerId || busy}
        >
          {t('providersPage.recentCalls.refresh')}
        </button>
      </div>
      {items.length === 0 ? (
        <p className="muted">{t('providersPage.recentCalls.empty')}</p>
      ) : (
        <div className="table-wrap">
          <table className="preview-table">
            <thead>
              <tr>
                <th>{t('providersPage.recentCalls.model')}</th>
                <th>{t('providersPage.recentCalls.tokens')}</th>
                <th>{t('providersPage.recentCalls.cost')}</th>
                <th>{t('providersPage.recentCalls.time')}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{item.model}</td>
                  <td>
                    {item.input_tokens}/{item.output_tokens}
                  </td>
                  <td>
                    {item.estimated_cost.toFixed(6)} {item.currency}
                  </td>
                  <td>{new Date(item.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {error ? <p className="error-text">{error}</p> : null}
    </section>
  )
}

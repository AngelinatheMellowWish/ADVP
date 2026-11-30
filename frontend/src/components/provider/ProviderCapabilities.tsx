import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { errorMessage } from '../../api/projects'
import {
  getProviderCapabilities,
  probeProviderCapabilities,
  type ProviderCapabilities as Capabilities,
} from '../../api/providers'
import { Pill } from '../ui/Pill'

const CAPABILITY_KEYS = ['streaming', 'json', 'tool_use'] as const

type ProviderCapabilitiesProps = {
  providerId: string | null
}

export function ProviderCapabilities({ providerId }: ProviderCapabilitiesProps) {
  const { t } = useTranslation()
  const [data, setData] = useState<Capabilities | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!providerId) {
      setData(null)
      return
    }
    let cancelled = false
    getProviderCapabilities(providerId)
      .then((value) => {
        if (!cancelled) setData(value)
      })
      .catch(() => {
        if (!cancelled) setData(null)
      })
    return () => {
      cancelled = true
    }
  }, [providerId])

  async function probe() {
    if (!providerId) return
    setBusy(true)
    setError(null)
    try {
      setData(await probeProviderCapabilities(providerId))
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  const capabilities = data?.capabilities
  return (
    <section className="provider-capabilities" data-testid="provider-capabilities">
      <div className="provider-subhead">
        <h4>{t('providersPage.capabilities.title')}</h4>
        <button
          className="btn"
          type="button"
          onClick={() => void probe()}
          disabled={!providerId || busy}
        >
          {busy
            ? t('providersPage.capabilities.probing')
            : t('providersPage.capabilities.probe')}
        </button>
      </div>
      <div className="provider-capability-pills">
        {CAPABILITY_KEYS.map((key) => {
          const status = capabilities?.[key] ?? 'unknown'
          return (
            <span className="provider-capability-row" key={key}>
              <span className="muted">
                {t(
                  `providersPage.capabilities.${
                    key === 'tool_use' ? 'toolUse' : key
                  }`,
                )}
              </span>
              <Pill tone={status === 'supported' ? 'green' : status === 'unsupported' ? 'red' : 'amber'}>
                {t(`providersPage.capabilities.${status}`)}
              </Pill>
            </span>
          )
        })}
      </div>
      {data?.source === 'probe' && data.latency_ms != null ? (
        <p className="muted" data-testid="provider-probe-result">
          {t('providersPage.capabilities.probeResult', {
            latency: Math.round(data.latency_ms),
            models: data.models_supported
              ? t('providersPage.capabilities.modelsSupported')
              : t('providersPage.capabilities.modelsUnsupported'),
          })}
        </p>
      ) : null}
      {error ? <p className="error-text">{error}</p> : null}
    </section>
  )
}

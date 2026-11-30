import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { errorMessage } from '../api/projects'
import {
  cancelRenderJob,
  createRender,
  getRenderJob,
  probeRenderer,
  renderDownloadUrl,
  type RenderJob,
  type RendererProbe,
} from '../api/render3d'

export function RenderPanel({
  sceneId,
  mode,
  isovalue,
  animation,
  animationToken = 0,
}: {
  sceneId: string
  mode?: string
  isovalue?: number
  animation?: Record<string, unknown>
  animationToken?: number
}) {
  const { t } = useTranslation()
  const [probe, setProbe] = useState<RendererProbe | null>(null)
  const [job, setJob] = useState<RenderJob | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const lastAnimation = useRef(0)

  useEffect(() => {
    let cancelled = false
    probeRenderer()
      .then((result) => {
        if (!cancelled) setProbe(result)
      })
      .catch(() => {
        if (!cancelled) setProbe(null)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!job || (job.status !== 'pending' && job.status !== 'running')) return
    const timer = window.setInterval(() => {
      getRenderJob(job.id)
        .then(setJob)
        .catch((err: unknown) => setError(errorMessage(err)))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [job])

  const start = useCallback(async () => {
    setBusy(true)
    setError(null)
    try {
      setJob(
        await createRender(sceneId, {
          width: 1280,
          height: 720,
          mode,
          isovalue,
          animation,
        }),
      )
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }, [sceneId, mode, isovalue, animation])

  useEffect(() => {
    if (!animationToken || animationToken === lastAnimation.current) return
    lastAnimation.current = animationToken
    void start()
  }, [animationToken, start])

  async function cancel() {
    if (!job) return
    setBusy(true)
    try {
      setJob(await cancelRenderJob(job.id))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="render-panel">
      <div className="inline-form">
        <button className="button" onClick={start} disabled={busy}>
          {busy ? t('renderPanel.submitting') : t('renderPanel.renderPng')}
        </button>
        {job && (job.status === 'pending' || job.status === 'running') ? (
          <button className="button" onClick={cancel} disabled={busy}>
            {t('renderPanel.cancel')}
          </button>
        ) : null}
        {job?.status === 'succeeded' ? (
          <a className="button" href={renderDownloadUrl(job.id)}>
            {t('renderPanel.download')}
          </a>
        ) : null}
      </div>
      {probe ? (
        <p className="muted">
          {probe.runtime?.bundled ? t('renderPanel.bundled') : t('renderPanel.runtime')}: VTK{' '}
          {probe.vtk} · Mayavi {probe.mayavi} ·{' '}
          {probe.software_rendering ? t('renderPanel.software') : probe.gl_renderer ?? t('renderPanel.gpu')}
          {probe.trame ? ` · ${t('renderPanel.trame')}` : ''}
        </p>
      ) : (
        <p className="muted">{t('renderPanel.missing')}</p>
      )}
      {job ? (
        <p className={job.status === 'failed' ? 'error' : 'muted'}>
          {t('renderPanel.job', {
            id: job.id.slice(0, 8),
            status: job.status,
            progress: job.progress,
          })}
          {job.error ? ` · ${job.error}` : ''}
        </p>
      ) : null}
      {error ? <p className="error">{error}</p> : null}
    </div>
  )
}

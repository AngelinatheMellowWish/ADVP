import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import {
  getLifecycle,
  shutdownService,
  type LifecycleState,
} from '../api/lifecycle'
import { errorMessage } from '../api/projects'

type Modal = 'confirm' | 'warning' | null

export function ShutdownControl() {
  const { t } = useTranslation()
  const [lifecycle, setLifecycle] = useState<LifecycleState | null>(null)
  const [modal, setModal] = useState<Modal>(null)
  const [busy, setBusy] = useState(false)
  const [closed, setClosed] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getLifecycle()
      .then((state) => {
        if (!cancelled) setLifecycle(state)
      })
      .catch(() => {
        if (!cancelled) setLifecycle(null)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!lifecycle?.shutdown_enabled || closed) return
    const handler = (event: BeforeUnloadEvent) => {
      const message = t('lifecycle.beforeUnload', {
        defaultValue: '关闭页面不会停止 ADVP 本地服务；如需释放资源，请先点击“关闭本地服务”。',
      })
      event.preventDefault()
      event.returnValue = message
      return message
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [lifecycle, closed, t])

  async function open() {
    setError(null)
    try {
      const state = await getLifecycle()
      setLifecycle(state)
      if (!state.shutdown_enabled) return
      setModal(state.active_tasks.total > 0 ? 'warning' : 'confirm')
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  async function confirm(force: boolean) {
    setBusy(true)
    setError(null)
    try {
      await shutdownService(force)
      setModal(null)
      setClosed(true)
    } catch (caught) {
      setError(errorMessage(caught))
      try {
        const state = await getLifecycle()
        setLifecycle(state)
        setModal(state.active_tasks.total > 0 ? 'warning' : 'confirm')
      } catch {
        setModal(null)
      }
    } finally {
      setBusy(false)
    }
  }

  if (closed) {
    return (
      <div className="shutdown-overlay" role="status">
        <div className="shutdown-modal">
          <h2>{t('lifecycle.closedTitle', { defaultValue: '服务已关闭' })}</h2>
          <p>
            {t('lifecycle.closedBody', {
              defaultValue: 'ADVP 本地后端已停止，可关闭此页面。',
            })}
          </p>
          <p className="muted">
            {t('lifecycle.closedHint', {
              defaultValue: '工程与数据仍保存在 %USERPROFILE%\\.advp。',
            })}
          </p>
        </div>
      </div>
    )
  }

  if (!lifecycle?.shutdown_enabled) return null

  const tasks = lifecycle.active_tasks

  return (
    <>
      <div className="app-lifecycle">
        <button className="btn danger" type="button" onClick={() => void open()}>
          {t('lifecycle.button', { defaultValue: '关闭本地服务' })}
        </button>
      </div>
      {error ? (
        <p className="error app-lifecycle-error" role="alert">
          {error}
        </p>
      ) : null}
      {modal ? (
        <div className="shutdown-backdrop">
          <div className="shutdown-modal" role="dialog" aria-modal="true">
            {modal === 'warning' ? (
              <>
                <h2>
                  {t('lifecycle.warningTitle', {
                    count: tasks.total,
                    defaultValue: '仍有 {{count}} 个任务在运行',
                  })}
                </h2>
                <p>
                  {t('lifecycle.warningBody', {
                    defaultValue: '关闭会中断以下任务，未落盘的状态可能丢失：',
                  })}
                </p>
                <ul className="shutdown-counts">
                  <li>
                    {t('lifecycle.pipelines', {
                      count: tasks.pipelines,
                      defaultValue: '管线：{{count}}',
                    })}
                  </li>
                  <li>
                    {t('lifecycle.exports', {
                      count: tasks.exports,
                      defaultValue: '导出：{{count}}',
                    })}
                  </li>
                  <li>
                    {t('lifecycle.renderJobs', {
                      count: tasks.render_jobs,
                      defaultValue: '3D 渲染：{{count}}',
                    })}
                  </li>
                  <li>
                    {t('lifecycle.liveStreams', {
                      count: tasks.live_streams,
                      defaultValue: '实时流：{{count}}',
                    })}
                  </li>
                </ul>
                <div className="shutdown-actions">
                  <button
                    className="btn"
                    type="button"
                    disabled={busy}
                    onClick={() => setModal(null)}
                  >
                    {t('lifecycle.cancel', { defaultValue: '取消' })}
                  </button>
                  <button
                    className="btn danger"
                    type="button"
                    disabled={busy}
                    onClick={() => void confirm(true)}
                  >
                    {t('lifecycle.force', { defaultValue: '仍然关闭' })}
                  </button>
                </div>
              </>
            ) : (
              <>
                <h2>
                  {t('lifecycle.confirmTitle', {
                    defaultValue: '关闭 ADVP 本地服务？',
                  })}
                </h2>
                <p>
                  {t('lifecycle.confirmBody', {
                    defaultValue: '关闭后将停止后端进程；工程与已有数据会保留。',
                  })}
                </p>
                <p className="muted">
                  {t('lifecycle.confirmHint', {
                    defaultValue: '关闭浏览器页面不会停止服务，此操作才会释放本地资源。',
                  })}
                </p>
                <div className="shutdown-actions">
                  <button
                    className="btn"
                    type="button"
                    disabled={busy}
                    onClick={() => setModal(null)}
                  >
                    {t('lifecycle.cancel', { defaultValue: '取消' })}
                  </button>
                  <button
                    className="btn danger"
                    type="button"
                    disabled={busy}
                    onClick={() => void confirm(false)}
                  >
                    {t('lifecycle.confirm', { defaultValue: '关闭服务' })}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      ) : null}
    </>
  )
}

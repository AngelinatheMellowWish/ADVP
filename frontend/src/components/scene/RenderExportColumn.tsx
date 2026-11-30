import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import type { SceneRecord, SceneTransferFunction } from '../../api/scenes'
import { RenderPanel } from '../RenderPanel'
import { SciViewPanel } from '../SciViewPanel'
import { TransferFunctionEditor } from '../TransferFunctionEditor'
import { Card, CardBody, CardHeader } from '../ui/Card'

type RenderExportColumnProps = {
  scene: SceneRecord | null
  mode: string
  isovalue: number
  transferFunction: SceneTransferFunction
  onTransferFunctionChange: (value: SceneTransferFunction) => void
  histogram: number[]
  animation: { frames: number; fps: number; startFrame: number }
  animationToken: number
  children?: ReactNode
}

export function RenderExportColumn({
  scene,
  mode,
  isovalue,
  transferFunction,
  onTransferFunctionChange,
  histogram,
  animation,
  animationToken,
  children,
}: RenderExportColumnProps) {
  const { t } = useTranslation()

  return (
    <aside className="scene-render">
      <TransferFunctionEditor
        value={transferFunction}
        onChange={onTransferFunctionChange}
        histogram={histogram}
      />

      <Card>
        <CardHeader title={t('scenePage.exports')} />
        <CardBody>
          {scene ? (
            <div className="inline-form scene-exports">
              <a className="btn" href={`/api/scenes/${scene.id}/export/python`}>
                {t('scenePage.exportPython')}
              </a>
              <a className="btn" href={`/api/scenes/${scene.id}/export/json`}>
                {t('scenePage.exportJson')}
              </a>
            </div>
          ) : (
            <p className="muted">{t('scenePage.saveToExport')}</p>
          )}
        </CardBody>
      </Card>

      {scene ? (
        <Card>
          <CardHeader title={t('scenePage.serverRender')} />
          <CardBody>
            <RenderPanel
              sceneId={scene.id}
              mode={mode}
              isovalue={isovalue}
              animation={animation}
              animationToken={animationToken}
            />
            <SciViewPanel sceneId={scene.id} />
          </CardBody>
        </Card>
      ) : null}

      {children}
    </aside>
  )
}

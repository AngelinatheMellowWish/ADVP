import { useTranslation } from 'react-i18next'

import type { GeometryPayload, SceneTransferFunction } from '../../api/scenes'
import { VtkScene } from '../VtkScene'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { Pill } from '../ui/Pill'

type SceneCanvasProps = {
  geometry: GeometryPayload | null
  colormap: string
  isovalue: number
  clipping: boolean
  transferFunction: SceneTransferFunction
  screenshot: string | null
  screenshotToken: number
  resetToken: number
  saved: boolean
  onScreenshot: (value: string | null) => void
}

export function SceneCanvas({
  geometry,
  colormap,
  isovalue,
  clipping,
  transferFunction,
  screenshot,
  screenshotToken,
  resetToken,
  saved,
  onScreenshot,
}: SceneCanvasProps) {
  const { t } = useTranslation()

  return (
    <div className="scene-canvas">
      <Card>
        <CardHeader
          title={t('scenePage.canvas')}
          actions={
            geometry?.sampled ? (
              <Pill tone="amber">{t('scenePage.lod', { lod: geometry.lod ?? 1 })}</Pill>
            ) : null
          }
        />
        <CardBody>
          {screenshot ? (
            <div className="inline-form">
              <a className="btn" href={screenshot} download="advp-scene.png">
                {t('scenePage.downloadScreenshot')}
              </a>
              <button className="btn" type="button" onClick={() => onScreenshot(null)}>
                {t('common.close')}
              </button>
            </div>
          ) : null}
          {geometry ? (
            <VtkScene
              geometry={geometry}
              colormap={colormap}
              isovalue={isovalue}
              clipping={clipping}
              transferFunction={transferFunction}
              onScreenshot={onScreenshot}
              screenshotToken={screenshotToken}
              resetToken={resetToken}
            />
          ) : (
            <p className="muted">{t('scenePage.canvasEmpty')}</p>
          )}
          {saved ? <p className="notice">{t('scenePage.saved')}</p> : null}
        </CardBody>
      </Card>
    </div>
  )
}

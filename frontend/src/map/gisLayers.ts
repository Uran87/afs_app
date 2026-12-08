import ImageLayer from 'ol/layer/Image'
import ImageArcGISRest from 'ol/source/ImageArcGISRest'

export type GisOverlayKey = 'ate' | 'restrictions'

export interface GisOverlayConfig {
  key: GisOverlayKey
  label: string
  shortLabel: string
  url: string
  layers: string
  attribution: string
  zIndex: number
}

export const GIS_OVERLAYS: GisOverlayConfig[] = [
  {
    key: 'ate',
    label: 'Административно-территориальные единицы',
    shortLabel: 'АТЕ',
    url: 'https://nipd.by/elitegis/rest/services/ec_NCA_ONPD/ATE/MapServer',
    layers: 'show:0',
    attribution: '© НИПД / НКА',
    zIndex: 0.5,
  },
  {
    key: 'restrictions',
    label: 'Ограничения использования воздушного пространства',
    shortLabel: 'Ограничения',
    url: 'https://nipd.by/elitegis/rest/services/ec_Minoborony/MOD/MapServer',
    layers: 'show:0,1,2,3,4,5',
    attribution: '© НИПД / Минобороны',
    zIndex: 0.7,
  },
]

export function createGisLayer(
  key: GisOverlayKey,
): ImageLayer<ImageArcGISRest> {
  const config = GIS_OVERLAYS.find((item) => item.key === key) || GIS_OVERLAYS[0]
  return new ImageLayer({
    source: new ImageArcGISRest({
      url: config.url,
      params: {
        LAYERS: config.layers,
        FORMAT: 'png32',
        TRANSPARENT: true,
      },
      ratio: 1.5,
      attributions: config.attribution,
    }),
    opacity: 0.85,
    zIndex: config.zIndex,
  })
}

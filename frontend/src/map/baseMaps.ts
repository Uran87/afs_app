import TileLayer from 'ol/layer/Tile'
import XYZ from 'ol/source/XYZ'

export type BaseMapKey = 'multiscale' | 'navigation' | 'ortho'

interface BaseMapConfig {
  key: BaseMapKey
  label: string
  shortLabel: string
  url: string
  attribution: string
  minZoom: number
  maxZoom: number
}

const MAPS_BY_API_KEY =
  (import.meta.env.VITE_MAPS_BY_API_KEY as string | undefined) || ''

export const BASE_MAPS: BaseMapConfig[] = [
  {
    key: 'multiscale',
    label: 'Мультимасштабная',
    shortLabel: 'Мультимасштаб',
    url: 'https://nipd.by/elitegis/rest/services/ec_Belgeodesy/mmm/MapServer/tile/{z}/{y}/{x}',
    attribution: '© НИПД / Белгеодезия',
    minZoom: 4,
    maxZoom: 18,
  },
  {
    key: 'navigation',
    label: 'Навигационная',
    shortLabel: 'Навигация',
    url: `https://api.maps.by/api/wmts/noLabel/QGIS/{z}/{y}/{x}?apiKey=${MAPS_BY_API_KEY}`,
    attribution: '© maps.by',
    minZoom: 4,
    maxZoom: 18,
  },
  {
    key: 'ortho',
    label: 'Аэрофото',
    shortLabel: 'Аэрофото',
    url: 'https://nipd.by/elitegis/rest/services/Base_maps/dzz_mp/MapServer/tile/{z}/{y}/{x}',
    attribution: '© НИПД / Белгеодезия',
    minZoom: 12,
    maxZoom: 18,
  },
]

export function baseMapAvailable(key: BaseMapKey): boolean {
  if (key === 'navigation') return Boolean(MAPS_BY_API_KEY)
  return true
}

export function baseMapPreview(key: BaseMapKey): string {
  const config = BASE_MAPS.find((item) => item.key === key) || BASE_MAPS[0]
  return config.url
    .replace('{z}', '12')
    .replace('{y}', '1316')
    .replace('{x}', '2361')
}

export function createBaseLayer(key: BaseMapKey): TileLayer<XYZ> {
  const config = BASE_MAPS.find((item) => item.key === key) || BASE_MAPS[0]
  return new TileLayer({
    source: new XYZ({
      url: config.url,
      attributions: config.attribution,
      minZoom: config.minZoom,
      maxZoom: config.maxZoom,
      tileSize: 256,
    }),
    minZoom: config.minZoom,
    zIndex: 0,
  })
}

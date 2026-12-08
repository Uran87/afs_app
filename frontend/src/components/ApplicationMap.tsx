import { useEffect, useRef, useState } from 'react'
import Map from 'ol/Map'
import View from 'ol/View'
import Feature from 'ol/Feature'
import GeoJSON from 'ol/format/GeoJSON'
import MVT from 'ol/format/MVT'
import VectorLayer from 'ol/layer/Vector'
import VectorTileLayer from 'ol/layer/VectorTile'
import VectorSource from 'ol/source/Vector'
import VectorTileSource from 'ol/source/VectorTile'
import { Fill, Stroke, Style } from 'ol/style'
import { fromLonLat } from 'ol/proj'
import 'ol/ol.css'
import { useAuth } from '../auth'
import {
  BASE_MAPS,
  baseMapAvailable,
  baseMapPreview,
  createBaseLayer,
  type BaseMapKey,
} from '../map/baseMaps'
import {
  GIS_OVERLAYS,
  createGisLayer,
  type GisOverlayKey,
} from '../map/gisLayers'
import type { GeoJSONGeometry } from '../types'

interface Props {
  geometry: GeoJSONGeometry | null
}

const CENTER = fromLonLat([28.0, 53.7])

function tileUrl(layer: string): string {
  return `/api/map/tiles/{z}/{x}/{y}.mvt?layer=${layer}`
}

const applicationsStyle = new Style({
  fill: new Fill({ color: 'rgba(31, 94, 255, 0.10)' }),
  stroke: new Stroke({ color: '#1f5eff', width: 1.5 }),
})

const currentStyle = new Style({
  fill: new Fill({ color: 'rgba(31, 94, 255, 0.20)' }),
  stroke: new Stroke({ color: '#1747c7', width: 3 }),
})

export function ApplicationMap({ geometry }: Props) {
  const { user } = useAuth()
  const maxZoom = user?.role === 'applicant' ? 12 : 15
  const [baseMapKey, setBaseMapKey] = useState<BaseMapKey>('multiscale')
  const [overlayKeys, setOverlayKeys] = useState<Record<GisOverlayKey, boolean>>({
    ate: true,
    restrictions: true,
  })
  const targetRef = useRef<HTMLDivElement | null>(null)
  const currentSourceRef = useRef(new VectorSource())
  const mapRef = useRef<Map | null>(null)
  const baseLayerRef = useRef<ReturnType<typeof createBaseLayer> | null>(null)
  const gisLayersRef = useRef<
    Partial<Record<GisOverlayKey, ReturnType<typeof createGisLayer>>>
  >({})

  useEffect(() => {
    if (!targetRef.current) return
    const baseLayer = createBaseLayer(baseMapKey)
    baseLayerRef.current = baseLayer
    const gisLayers = GIS_OVERLAYS.map((config) => {
      const layer = createGisLayer(config.key)
      layer.setVisible(overlayKeys[config.key])
      gisLayersRef.current[config.key] = layer
      return layer
    })
    const map = new Map({
      target: targetRef.current,
      layers: [
        baseLayer,
        ...gisLayers,
        new VectorTileLayer({
          source: new VectorTileSource({
            format: new MVT(),
            url: tileUrl('applications'),
            maxZoom: 15,
          }),
          style: applicationsStyle,
          zIndex: 2,
        }),
        new VectorLayer({
          source: currentSourceRef.current,
          style: currentStyle,
          zIndex: 4,
        }),
      ],
      view: new View({
        center: CENTER,
        zoom: 6.4,
        minZoom: 4,
        maxZoom,
      }),
    })
    mapRef.current = map
    return () => {
      mapRef.current = null
      baseLayerRef.current = null
      gisLayersRef.current = {}
      map.setTarget(undefined)
    }
  }, [maxZoom])

  useEffect(() => {
    GIS_OVERLAYS.forEach((config) => {
      gisLayersRef.current[config.key]?.setVisible(overlayKeys[config.key])
    })
  }, [overlayKeys])

  useEffect(() => {
    const map = mapRef.current
    const oldLayer = baseLayerRef.current
    if (!map || !oldLayer) return
    const nextLayer = createBaseLayer(baseMapKey)
    map.getLayers().insertAt(0, nextLayer)
    map.removeLayer(oldLayer)
    baseLayerRef.current = nextLayer
    const config = BASE_MAPS.find((item) => item.key === baseMapKey)
    const zoom = map.getView().getZoom()
    if (config && zoom !== undefined && zoom < config.minZoom) {
      map.getView().setZoom(config.minZoom + 0.1)
    }
    map.renderSync()
  }, [baseMapKey])

  useEffect(() => {
    const source = currentSourceRef.current
    source.clear()
    if (!geometry) return
    const olGeometry = new GeoJSON().readGeometry(geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    })
    if (!olGeometry) return
    const feature = new Feature(olGeometry)
    source.addFeature(feature)
    const map = mapRef.current
    if (map && feature.getGeometry()) {
      map.getView().fit(feature.getGeometry()!.getExtent(), {
        padding: [40, 40, 40, 40],
        maxZoom: maxZoom,
        duration: 300,
      })
    }
  }, [geometry, maxZoom])

  return (
    <div className="map-wrap">
      <div ref={targetRef} className="map application-map" />
      <div className="map-toolbar">
        <div className="map-toolbar-left">
          <div className="map-overlay-toggles">
            {GIS_OVERLAYS.map((config) => (
              <label
                key={config.key}
                className="map-toggle"
                title={config.label}
              >
                <input
                  type="checkbox"
                  checked={overlayKeys[config.key]}
                  onChange={() =>
                    setOverlayKeys((prev) => ({
                      ...prev,
                      [config.key]: !prev[config.key],
                    }))
                  }
                />
                <span>{config.shortLabel}</span>
              </label>
            ))}
          </div>
        </div>
      </div>
      <div className="base-map-switcher" role="group" aria-label="Базовая карта">
        {BASE_MAPS.map((item) => (
          <button
            key={item.key}
            type="button"
            className={`base-map-tile${baseMapKey === item.key ? ' active' : ''}`}
            onClick={() => setBaseMapKey(item.key)}
            disabled={!baseMapAvailable(item.key)}
            aria-pressed={baseMapKey === item.key}
            title={item.label}
          >
            <img src={baseMapPreview(item.key)} alt="" loading="lazy" />
            <span>{item.shortLabel}</span>
          </button>
        ))}
      </div>
    </div>
  )
}


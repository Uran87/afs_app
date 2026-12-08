import { useEffect, useRef, useState } from 'react'
import Map from 'ol/Map'
import View from 'ol/View'
import Feature from 'ol/Feature'
import Polygon from 'ol/geom/Polygon'
import Draw from 'ol/interaction/Draw'
import Modify from 'ol/interaction/Modify'
import VectorLayer from 'ol/layer/Vector'
import VectorTileLayer from 'ol/layer/VectorTile'
import VectorSource from 'ol/source/Vector'
import VectorTileSource from 'ol/source/VectorTile'
import MVT from 'ol/format/MVT'
import GeoJSON from 'ol/format/GeoJSON'
import { Fill, Stroke, Style } from 'ol/style'
import { getArea } from 'ol/sphere'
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
import type {
  ApplicationSummary,
  GeoJSONGeometry,
} from '../types'

interface MapDrawProps {
  onChange: (geometry: GeoJSONGeometry | null, areaHa: number) => void
  showOverlays?: boolean
  initialGeometry?: GeoJSONGeometry | null
  applications?: ApplicationSummary[]
  showApplicationsTile?: boolean
  onSelectApplication?: (id: number) => void
  drawOnDemand?: boolean
  onUploadArea?: () => void
  highlightedApplicationId?: number | null
}

const CENTER = fromLonLat([28.0, 53.7])

function tileUrl(layer: string): string {
  return `/api/map/tiles/{z}/{x}/{y}.mvt?layer=${layer}`
}

const applicationsStyle = new Style({
  fill: new Fill({ color: 'rgba(31, 94, 255, 0.14)' }),
  stroke: new Stroke({ color: '#1f5eff', width: 2 }),
})

const filteredApplicationsStyle = new Style({
  fill: new Fill({ color: 'rgba(47, 90, 122, 0.18)' }),
  stroke: new Stroke({ color: '#2f5a7a', width: 2 }),
})

const highlightedApplicationsStyle = new Style({
  fill: new Fill({ color: 'rgba(245, 158, 11, 0.45)' }),
  stroke: new Stroke({ color: '#d97706', width: 3 }),
})

export function MapDraw({
  onChange,
  showOverlays = true,
  initialGeometry = null,
  applications = [],
  showApplicationsTile = true,
  onSelectApplication,
  drawOnDemand = false,
  onUploadArea,
  highlightedApplicationId = null,
}: MapDrawProps) {
  const { user } = useAuth()
  const maxZoom = user?.role === 'applicant' ? 12 : 15
  const [baseMapKey, setBaseMapKey] = useState<BaseMapKey>('multiscale')
  const [hasDrawing, setHasDrawing] = useState(false)
  const [drawing, setDrawing] = useState(false)
  const [overlayKeys, setOverlayKeys] = useState<Record<GisOverlayKey, boolean>>({
    ate: true,
    restrictions: true,
  })
  const targetRef = useRef<HTMLDivElement | null>(null)
  const polygonSourceRef = useRef(new VectorSource())
  const applicationsSourceRef = useRef(new VectorSource())
  const applicationsLayerRef = useRef<VectorLayer | null>(null)
  const drawRef = useRef<Draw | null>(null)
  const mapRef = useRef<Map | null>(null)
  const baseLayerRef = useRef<ReturnType<typeof createBaseLayer> | null>(null)
  const gisLayersRef = useRef<
    Partial<Record<GisOverlayKey, ReturnType<typeof createGisLayer>>>
  >({})
  const onChangeRef = useRef(onChange)
  const onSelectApplicationRef = useRef(onSelectApplication)
  const applicationsSignatureRef = useRef('')
  const highlightedApplicationIdRef = useRef<number | null>(null)

  useEffect(() => {
    onChangeRef.current = onChange
  }, [onChange])

  useEffect(() => {
    onSelectApplicationRef.current = onSelectApplication
  }, [onSelectApplication])

  useEffect(() => {
    highlightedApplicationIdRef.current = highlightedApplicationId
    applicationsLayerRef.current?.changed()
  }, [highlightedApplicationId])

  useEffect(() => {
    if (!targetRef.current) return
    const polygonSource = polygonSourceRef.current

    const baseLayer = createBaseLayer(baseMapKey)
    baseLayerRef.current = baseLayer

    const applicationsLayer =
      showOverlays && showApplicationsTile
        ? new VectorTileLayer({
            source: new VectorTileSource({
              format: new MVT(),
              url: tileUrl('applications'),
              maxZoom: 15,
            }),
            style: applicationsStyle,
            zIndex: 2,
          })
        : null

    const gisLayers = GIS_OVERLAYS.map((config) => {
      const layer = createGisLayer(config.key)
      layer.setVisible(overlayKeys[config.key])
      gisLayersRef.current[config.key] = layer
      return layer
    })

    const polygonLayer = new VectorLayer({
      source: polygonSource,
      style: new Style({
        fill: new Fill({ color: 'rgba(31, 94, 255, 0.15)' }),
        stroke: new Stroke({ color: '#1f5eff', width: 2 }),
      }),
      zIndex: 4,
    })

    const filteredApplicationsLayer = new VectorLayer({
      source: applicationsSourceRef.current,
      style: (feature) =>
        Number(feature.get('applicationId')) ===
        highlightedApplicationIdRef.current
          ? highlightedApplicationsStyle
          : filteredApplicationsStyle,
      zIndex: 3,
    })
    applicationsLayerRef.current = filteredApplicationsLayer

    const map = new Map({
      target: targetRef.current,
      layers: [
        baseLayer,
        ...gisLayers,
        ...(applicationsLayer ? [applicationsLayer] : []),
        filteredApplicationsLayer,
        polygonLayer,
      ],
      view: new View({
        center: CENTER,
        zoom: 6.4,
        minZoom: 4,
        maxZoom,
      }),
    })
    mapRef.current = map

    map.on('singleclick', (event) => {
      if (!onSelectApplicationRef.current) return
      map.forEachFeatureAtPixel(
        event.pixel,
        (feature, layer) => {
          if (layer !== applicationsLayerRef.current) return false
          const id = Number(feature.getId())
          if (Number.isFinite(id)) onSelectApplicationRef.current?.(id)
          return true
        },
        { hitTolerance: 4 },
      )
    })

    map.on('pointermove', (event) => {
      if (event.dragging || !onSelectApplicationRef.current) return
      const hit = map.hasFeatureAtPixel(event.pixel, {
        hitTolerance: 4,
        layerFilter: (layer) => layer === applicationsLayerRef.current,
      })
      const target = map.getTargetElement()
      if (target) target.style.cursor = hit ? 'pointer' : ''
    })

    const draw = new Draw({
      source: polygonSource,
      type: 'Polygon',
    })
    draw.setActive(!drawOnDemand)
    drawRef.current = draw
    draw.on('drawend', (event) => {
      const feature = event.feature
      const geometry = feature.getGeometry() as Polygon
      polygonSource.clear()
      polygonSource.addFeature(feature)
      const areaHa = getArea(geometry) / 10000
      const geojson = new GeoJSON().writeGeometryObject(
        geometry.clone().transform('EPSG:3857', 'EPSG:4326'),
      ) as GeoJSONGeometry
      onChangeRef.current(geojson, Math.round(areaHa * 100) / 100)
      setHasDrawing(true)
      setDrawing(false)
      map.getView().fit(geometry.getExtent(), {
        padding: [40, 40, 40, 40],
        maxZoom: 14,
        duration: 300,
      })
    })
    map.addInteraction(draw)

    const modify = new Modify({ source: polygonSource })
    modify.on('modifyend', () => {
      const feature = polygonSource.getFeatures()[0]
      if (!feature) return
      const geometry = feature.getGeometry() as Polygon
      const areaHa = getArea(geometry) / 10000
      const geojson = new GeoJSON().writeGeometryObject(
        geometry.clone().transform('EPSG:3857', 'EPSG:4326'),
      ) as GeoJSONGeometry
      onChangeRef.current(geojson, Math.round(areaHa * 100) / 100)
    })
    map.addInteraction(modify)

    return () => {
      mapRef.current = null
      baseLayerRef.current = null
      applicationsLayerRef.current = null
      drawRef.current = null
      gisLayersRef.current = {}
      map.setTarget(undefined)
    }
  }, [])

  useEffect(() => {
    GIS_OVERLAYS.forEach((config) => {
      gisLayersRef.current[config.key]?.setVisible(overlayKeys[config.key])
    })
  }, [overlayKeys])

  useEffect(() => {
    drawRef.current?.setActive(drawOnDemand ? drawing : true)
    const target = mapRef.current?.getTargetElement()
    if (target) {
      target.style.cursor = drawOnDemand && drawing ? 'crosshair' : ''
    }
  }, [drawing, drawOnDemand])

  useEffect(() => {
    if (!initialGeometry) return
    const map = mapRef.current
    if (!map) return
    const geometry = new GeoJSON().readGeometry(initialGeometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    })
    if (!geometry) return
    const source = polygonSourceRef.current
    source.clear()
    source.addFeature(new Feature(geometry))
    setHasDrawing(true)
    map.getView().fit(geometry.getExtent(), {
      padding: [40, 40, 40, 40],
      maxZoom: 16,
      duration: 300,
    })
  }, [initialGeometry])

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
    const source = applicationsSourceRef.current
    const map = mapRef.current
    source.clear()
    const features: Feature<Polygon>[] = []
    applications.forEach((application) => {
      if (!application.area_geojson) return
      try {
        const geometry = new GeoJSON().readGeometry(
          application.area_geojson,
          {
            dataProjection: 'EPSG:4326',
            featureProjection: 'EPSG:3857',
          },
        ) as Polygon
        if (!geometry) return
        const feature = new Feature(geometry)
        feature.setId(application.id)
        feature.set('applicationId', application.id)
        feature.set('status', application.status)
        features.push(feature)
      } catch {
        // Пропускаем некорректную геометрию.
      }
    })
    source.addFeatures(features)
    if (!map) return
    const signature = applications.map((item) => item.id).join(',')
    if (signature === applicationsSignatureRef.current) return
    applicationsSignatureRef.current = signature
    const extent = source.getExtent()
    if (features.length > 0 && extent) {
      map.getView().fit(extent, {
        padding: [30, 30, 30, 30],
        maxZoom: 12,
        duration: 300,
      })
    }
  }, [applications])

  const clear = () => {
    polygonSourceRef.current.clear()
    setHasDrawing(false)
    setDrawing(false)
    onChange(null, 0)
  }

  return (
    <div className="map-wrap">
      <div ref={targetRef} className="map" />
      <div className="map-toolbar">
        <div className="map-toolbar-left">
          {drawOnDemand && (
            <button
              type="button"
              className={`map-icon-button${drawing ? ' active' : ''}`}
              onClick={() => setDrawing((value) => !value)}
              aria-label={drawing ? 'Отменить выбор области' : 'Выбрать область'}
              title={drawing ? 'Отменить выбор области' : 'Выбрать область'}
              aria-pressed={drawing}
            >
              {drawing ? (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M6 6l12 12M18 6 6 18" />
                </svg>
              ) : (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round">
                  <path d="M5 6l6-2 8 3-2 11-8 1-4-7z" strokeDasharray="3 2" />
                  <circle cx="5" cy="6" r="1.5" fill="currentColor" stroke="none" />
                  <circle cx="11" cy="4" r="1.5" fill="currentColor" stroke="none" />
                  <circle cx="19" cy="7" r="1.5" fill="currentColor" stroke="none" />
                  <circle cx="17" cy="18" r="1.5" fill="currentColor" stroke="none" />
                  <circle cx="9" cy="19" r="1.5" fill="currentColor" stroke="none" />
                </svg>
              )}
            </button>
          )}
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
          {drawOnDemand && hasDrawing && (
            <button
              type="button"
              className="map-icon-button"
              onClick={clear}
              aria-label="Очистить область"
              title="Очистить область"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M4 7h16M10 11v6M14 11v6M6 7l1 14h10l1-14M9 7V4h6v3" />
              </svg>
            </button>
          )}
        </div>
        <div className="map-actions">
          {onUploadArea && (
            <button
              type="button"
              className="btn btn-ghost btn-small"
              onClick={onUploadArea}
            >
              Загрузить файл
            </button>
          )}
          {!drawOnDemand && hasDrawing && (
            <button type="button" className="btn btn-ghost btn-small" onClick={clear}>
              Очистить
            </button>
          )}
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


import GeoJSON from 'ol/format/GeoJSON'
import { getArea } from 'ol/sphere'
import type { GeoJSONGeometry } from '../types'

type Position = number[]
type Ring = Position[]
type PolygonCoordinates = Ring[]

interface GeoJSONLike {
  type?: string
  coordinates?: unknown
  geometry?: GeoJSONLike
  features?: GeoJSONLike[]
  geometries?: GeoJSONLike[]
}

function closeRing(ring: Ring): Ring {
  if (ring.length < 3) return ring
  const first = ring[0]
  const last = ring[ring.length - 1]
  if (first[0] === last[0] && first[1] === last[1]) return ring
  return [...ring, [...first]]
}

function collectPolygons(geometry: GeoJSONLike | null, target: PolygonCoordinates[]) {
  if (!geometry || typeof geometry.type !== 'string') return
  if (geometry.type === 'Feature' && geometry.geometry) {
    collectPolygons(geometry.geometry, target)
    return
  }
  if (geometry.type === 'FeatureCollection' && geometry.features) {
    geometry.features.forEach((feature) => collectPolygons(feature, target))
    return
  }
  if (geometry.type === 'GeometryCollection' && geometry.geometries) {
    geometry.geometries.forEach((item) => collectPolygons(item, target))
    return
  }
  if (geometry.type === 'Polygon' && Array.isArray(geometry.coordinates)) {
    const rings = (geometry.coordinates as Ring[]).map((ring) =>
      closeRing(ring),
    )
    target.push(rings)
    return
  }
  if (
    geometry.type === 'MultiPolygon' &&
    Array.isArray(geometry.coordinates)
  ) {
    ;(geometry.coordinates as PolygonCoordinates[]).forEach((polygon) => {
      target.push(polygon.map((ring) => closeRing(ring)))
    })
  }
}

function toGeometry(polygons: PolygonCoordinates[]): GeoJSONGeometry {
  if (polygons.length === 0) {
    throw new Error('В файле не найдено ни одного полигона.')
  }
  if (polygons.length === 1) {
    return { type: 'Polygon', coordinates: polygons[0] }
  }
  return { type: 'MultiPolygon', coordinates: polygons }
}

function parseJsonValues(text: string): unknown[] {
  const cleaned = text.replace(/^\uFEFF/, '').trim()
  try {
    return [JSON.parse(cleaned)]
  } catch (error) {
    const values: unknown[] = []
    let start = -1
    let depth = 0
    let inString = false
    let escaped = false
    for (let index = 0; index < cleaned.length; index += 1) {
      const char = cleaned[index]
      if (inString) {
        if (escaped) {
          escaped = false
        } else if (char === '\\') {
          escaped = true
        } else if (char === '"') {
          inString = false
        }
        continue
      }
      if (char === '"') {
        inString = true
        continue
      }
      if (char === '{' || char === '[') {
        if (depth === 0) start = index
        depth += 1
        continue
      }
      if (char === '}' || char === ']') {
        depth -= 1
        if (depth === 0 && start >= 0) {
          const chunk = cleaned.slice(start, index + 1)
          try {
            values.push(JSON.parse(chunk))
          } catch {
            // Пропускаем повреждённый фрагмент.
          }
          start = -1
        }
      }
    }
    if (values.length === 0) {
      throw new Error(
        'Не удалось прочитать GeoJSON. Проверьте формат файла.',
      )
    }
    return values
  }
}

function collectFromValue(value: unknown, polygons: PolygonCoordinates[]) {
  if (Array.isArray(value)) {
    value.forEach((item) => collectFromValue(item, polygons))
    return
  }
  collectPolygons(value as GeoJSONLike, polygons)
}

function fromGeoJSON(text: string): GeoJSONGeometry {
  const polygons: PolygonCoordinates[] = []
  parseJsonValues(text).forEach((value) =>
    collectFromValue(value, polygons),
  )
  return toGeometry(polygons)
}

function parseKml(text: string): GeoJSONGeometry {
  const xml = new DOMParser().parseFromString(text, 'text/xml')
  const polygons: PolygonCoordinates[] = []
  Array.from(xml.getElementsByTagNameNS('*', 'Polygon')).forEach((node) => {
    const ringNode =
      node.getElementsByTagNameNS('*', 'outerBoundaryIs')[0] ||
      node.getElementsByTagNameNS('*', 'LinearRing')[0]
    const coordinatesNode = ringNode?.getElementsByTagNameNS(
      '*',
      'coordinates',
    )[0]
    if (!coordinatesNode?.textContent) return
    const ring: Ring = coordinatesNode.textContent
      .trim()
      .split(/\s+/)
      .map((tuple) => {
        const [lon, lat] = tuple.split(',')
        return [Number(lon), Number(lat)]
      })
      .filter(
        (pair) =>
          pair.length === 2 &&
          Number.isFinite(pair[0]) &&
          Number.isFinite(pair[1]),
      )
    if (ring.length >= 3) {
      polygons.push([closeRing(ring)])
    }
  })
  return toGeometry(polygons)
}

async function parseShapefile(files: File[]): Promise<GeoJSONGeometry> {
  const module = await import('shpjs')
  const getShapefile = module.default
  const shpFile = files.find((file) =>
    file.name.toLowerCase().endsWith('.shp'),
  )
  const zipFile = files.find((file) =>
    file.name.toLowerCase().endsWith('.zip'),
  )

  let result: unknown
  if (zipFile) {
    result = await getShapefile(await zipFile.arrayBuffer())
  } else {
    if (!shpFile) {
      throw new Error('Не найден файл .shp.')
    }
    const dbfFile = files.find((file) =>
      file.name.toLowerCase().endsWith('.dbf'),
    )
    const prjFile = files.find((file) =>
      file.name.toLowerCase().endsWith('.prj'),
    )
    const cpgFile = files.find((file) =>
      file.name.toLowerCase().endsWith('.cpg'),
    )
    result = await getShapefile({
      shp: await shpFile.arrayBuffer(),
      dbf: dbfFile ? await dbfFile.arrayBuffer() : undefined,
      prj: prjFile ? await prjFile.text() : undefined,
      cpg: cpgFile ? await cpgFile.text() : undefined,
    })
  }

  const collections = Array.isArray(result) ? result : [result]
  const polygons: PolygonCoordinates[] = []
  collections.forEach((collection) =>
    collectPolygons(collection as GeoJSONLike, polygons),
  )
  return toGeometry(polygons)
}

function measureArea(geometry: GeoJSONGeometry): number {
  const olGeometry = new GeoJSON().readGeometry(geometry, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  })
  if (!olGeometry) {
    throw new Error('Не удалось прочитать геометрию области.')
  }
  return Math.round((getArea(olGeometry) / 10000) * 100) / 100
}

export async function parseAreaFiles(
  files: File[],
): Promise<{ geometry: GeoJSONGeometry; areaHa: number }> {
  if (files.length === 0) {
    throw new Error('Выберите файл.')
  }
  const lowerNames = files.map((file) => file.name.toLowerCase())
  let geometry: GeoJSONGeometry

  if (lowerNames.some((name) => name.endsWith('.zip'))) {
    geometry = await parseShapefile(files)
  } else if (lowerNames.some((name) => name.endsWith('.shp'))) {
    geometry = await parseShapefile(files)
  } else if (lowerNames.some((name) => name.endsWith('.kml'))) {
    const file = files[lowerNames.findIndex((name) => name.endsWith('.kml'))]
    geometry = parseKml(await file.text())
  } else if (
    lowerNames.some(
      (name) =>
        name.endsWith('.geojson') ||
        name.endsWith('.json'),
    )
  ) {
    const index = lowerNames.findIndex(
      (name) => name.endsWith('.geojson') || name.endsWith('.json'),
    )
    const file = files[index]
    geometry = fromGeoJSON(await file.text())
  } else {
    throw new Error('Поддерживаются KML, Shapefile (.zip/.shp) и GeoJSON.')
  }

  const areaHa = measureArea(geometry)
  if (!Number.isFinite(areaHa) || areaHa <= 0) {
    throw new Error('Не удалось определить площадь области.')
  }
  return { geometry, areaHa }
}

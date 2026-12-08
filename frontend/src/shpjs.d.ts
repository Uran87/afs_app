declare module 'shpjs' {
  export interface ShapefileParts {
    shp: ArrayBuffer
    dbf?: ArrayBuffer
    prj?: string
    cpg?: string
  }

  export function parseShp(buffer: ArrayBuffer, prj?: string): unknown
  export function parseZip(buffer: ArrayBuffer): Promise<unknown>

  export default function getShapefile(
    input: ArrayBuffer | ShapefileParts,
  ): Promise<unknown>
}

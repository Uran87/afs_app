export function formatRegistryNumber(
  registryNumber: string | null,
  id: number,
): string {
  if (!registryNumber) return `#${id}`
  const match = registryNumber.match(/(\d{4})[-/](\d+)$/)
  if (!match) return registryNumber
  return `${match[1]}/${String(Number(match[2])).padStart(4, '0')}`
}

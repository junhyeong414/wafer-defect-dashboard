import type { Die, Wafer } from './types'

// Inputs are unique wafers and integer coordinates validated by /api/analyze.
// Percentages are unrounded. null means there were no tests.
type Sample = Pick<Wafer, 'wafer_id' | 'dies' | 'lot_id'>
type Point = Pick<Die, 'x' | 'y'>
type Counts = { pass: number; fail: number }
export type Quadrant = 'Q1' | 'Q2' | 'Q3' | 'Q4'

function count(row: Counts, status: Die['status']) {
  if (status === 'FAIL') row.fail++
  if (status === 'PASS') row.pass++
}

function rates<T extends Counts>(row: T) {
  const tested = row.pass + row.fail
  return { ...row, tested, failRate: tested ? row.fail / tested * 100 : null }
}

export function lotScope(wafers: readonly Pick<Wafer, 'lot_id'>[]) {
  const groups = new Map<string | null, number>()
  for (const wafer of wafers) {
    const lot = wafer.lot_id || null
    groups.set(lot, (groups.get(lot) ?? 0) + 1)
  }
  const lots = Array.from(groups, ([lot_id, count]) => ({ lot_id, count }))
  return { lots, mixedLots: lots.filter(lot => lot.lot_id !== null).length > 1, unknownLotCount: groups.get(null) ?? 0 }
}

export function stackedWafer(wafers: readonly Sample[]) {
  const points = new Map<string, Point & Counts>()
  let layoutMismatch = false
  for (const { dies } of wafers) {
    if (dies.length !== wafers[0].dies.length) layoutMismatch = true
    for (const { x, y, status } of dies) {
      const key = x + ',' + y
      let row = points.get(key)
      if (!row) {
        row = { x, y, pass: 0, fail: 0 }
        points.set(key, row)
      }
      count(row, status)
    }
  }
  // A different set of positions expands the union, even for equal-sized grids.
  if (points.size > (wafers[0]?.dies.length ?? 0)) layoutMismatch = true
  const cells = Array.from(points.values(), rates)
  const repeated = cells.filter(p => p.fail >= 2)
    .sort((a, b) => b.fail - a.fail || a.x - b.x || a.y - b.y)
  return { layoutMismatch, cells, repeated, ...lotScope(wafers) }
}

export function binPareto(wafers: readonly Sample[]) {
  const groups = new Map<Die['bin'], number>()
  let failures = 0
  for (const { dies } of wafers) {
    for (const { status, bin } of dies) {
      if (status !== 'FAIL') continue
      groups.set(bin, (groups.get(bin) ?? 0) + 1)
      failures++
    }
  }
  let cumulative = 0
  const rows = Array.from(groups, ([bin, fail]) => ({ bin, fail }))
    .sort((a, b) => b.fail - a.fail || (a.bin ?? Infinity) - (b.bin ?? Infinity))
    .map(row => {
      cumulative += row.fail
      return { ...row, cumulativePct: cumulative / failures * 100 }
    })
  return { failures, unassigned: groups.get(null) ?? 0, rows }
}

export function quadrantOf({ x, y }: Point, center: Point): Quadrant {
  if (y >= center.y) return x >= center.x ? 'Q1' : 'Q2'
  return x >= center.x ? 'Q4' : 'Q3'
}

export function quadrantAnalysis(wafer: Sample) {
  // Use the active population centroid, matching the radial analysis.
  let x = 0, y = 0, tested = 0
  for (const die of wafer.dies) {
    if (die.status === 'INACTIVE') continue
    x += die.x
    y += die.y
    tested++
  }
  const center = tested ? { x: x / tested, y: y / tested } : null
  const ids: Quadrant[] = ['Q1', 'Q2', 'Q3', 'Q4']
  const groups = ids.map(id => ({ id, pass: 0, fail: 0 }))
  if (center) {
    for (const die of wafer.dies) count(groups[ids.indexOf(quadrantOf(die, center))], die.status)
  }
  return { center, rows: groups.map(rates) }
}

export function yieldComparison(wafers: readonly Sample[], order: 'asc' | 'desc' = 'asc') {
  return wafers.map(({ wafer_id, dies }) => {
    const counts = { pass: 0, fail: 0 }
    for (const die of dies) count(counts, die.status)
    const tested = counts.pass + counts.fail
    return { wafer_id, ...counts, tested, yieldPct: tested ? counts.pass / tested * 100 : null }
  }).sort((a, b) => {
    if (a.yieldPct === null) return b.yieldPct === null ? 0 : 1
    if (b.yieldPct === null) return -1
    return order === 'asc' ? a.yieldPct - b.yieldPct : b.yieldPct - a.yieldPct
  })
}

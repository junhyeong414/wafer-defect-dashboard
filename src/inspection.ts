import type { Die, DieStatus, Wafer } from './types'

export const statusColors = { PASS: '#70bf98', FAIL: '#e04c4c', INACTIVE: '#94a3b8' }
export const statuses = Object.keys(statusColors) as DieStatus[]
export type Bin = Die['bin']
export type BinNames = Record<number, string>
export type Filters = { statuses: DieStatus[]; bin: Bin | 'all' }
export const allDies: Filters = { statuses, bin: 'all' }

export function binLabel(bin: Bin, names: BinNames) {
  if (bin === null) return 'Unassigned'
  return names[bin]?.trim() ? `Bin ${bin} · ${names[bin].trim()}` : `Bin ${bin}`
}

export function binSummary(dies: Die[]) {
  const bins = new Map<Bin, { bin: Bin; count: number; fails: number }>()
  for (const { bin, status } of dies) {
    let group = bins.get(bin)
    if (!group) {
      group = { bin, count: 0, fails: 0 }
      bins.set(bin, group)
    }
    group.count++
    if (status === 'FAIL') group.fails++
  }
  return Array.from(bins.values())
    .sort((a, b) => (a.bin ?? Infinity) - (b.bin ?? Infinity))
    .map(row => ({ ...row, share: 100 * row.count / dies.length }))
}

// One palette across the lot, even when a wafer is missing some codes.
export function lotColors(wafers: Wafer[]) {
  const palette = ['#64748b', '#2563eb', '#e27925', '#8b5cf6', '#08978c', '#d53777', '#9c7416', '#415296']
  const codes = new Set<number>()
  for (const wafer of wafers) {
    for (const { bin } of wafer.dies) if (bin !== null) codes.add(bin)
  }
  const colors = new Map<Bin, string>([[null, '#cbd5e1']])
  Array.from(codes).sort((a, b) => a - b).forEach((bin, i) => {
    colors.set(bin, palette[i] ?? `hsl(${(137.508 * i) % 360}, 64%, 42%)`)
  })
  return colors
}

export function visibleDies(dies: Die[], filters: Filters) {
  return dies.filter(die => filters.statuses.includes(die.status)
    && (filters.bin === 'all' || filters.bin === die.bin))
}

// Compute extents from the full wafer, not the filtered subset.
export function mapBounds(dies: Die[]) {
  let left = Infinity, right = -Infinity, bottom = Infinity, top = -Infinity
  for (const { x, y } of dies) {
    left = Math.min(left, x)
    right = Math.max(right, x)
    bottom = Math.min(bottom, y)
    top = Math.max(top, y)
  }
  const pad = Math.max(1, Math.max(right - left, top - bottom) * 0.045)
  return {
    x: [left - pad, right + pad],
    y: [bottom - pad, top + pad],
  }
}

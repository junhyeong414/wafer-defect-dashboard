import test from 'node:test'
import assert from 'node:assert/strict'
import { allDies, binLabel, binSummary, lotColors, mapBounds, visibleDies } from '../src/inspection.ts'

const dies = [
  { x: 101, y: -60, status: 'PASS', bin: 0 },
  { x: 104, y: -62, status: 'FAIL', bin: 4 },
  { x: 111, y: -60, status: 'FAIL', bin: 0 },
  { x: 190, y: -81, status: 'INACTIVE', bin: null },
]

test('bin counts, all-die denominator, mixed outcomes and unassigned dies', () => {
  assert.deepEqual(binSummary(dies), [
    { bin: 0, count: 2, fails: 1, share: 50 },
    { bin: 4, count: 1, fails: 1, share: 25 },
    { bin: null, count: 1, fails: 0, share: 25 },
  ])
  assert.equal(binLabel(0, { 0: 'Continuity' }), 'Bin 0 · Continuity')
  assert.equal(binLabel(null, { 0: 'Continuity' }), 'Unassigned')
})

test('colors depend on lot codes and are independent of wafer order', () => {
  const wafers = [{ dies: dies.slice(0, 2) }, { dies: dies.slice(2) }]
  const colors = lotColors(wafers)
  assert.equal(new Set(colors.values()).size, 3)
  assert.deepEqual(lotColors(wafers.reverse()), colors)
})

test('combine status and exact bin filters without modifying analysis', () => {
  assert.deepEqual(visibleDies(dies, { statuses: ['FAIL'], bin: 0 }), [dies[2]])
  assert.deepEqual(visibleDies(dies, { ...allDies, bin: null }), [dies[3]])
  assert.equal(visibleDies(dies, { statuses: [], bin: 'all' }).length, 0)
  assert.equal(visibleDies(dies, allDies).length, 4)
})

test('extent follows offset, negative, single-die and large wafer data', () => {
  for (const data of [dies, [dies[1]], Array(200000).fill(dies[0])]) {
    const { x, y } = mapBounds(data)
    assert.ok(data.every(d => x[0] < d.x && d.x < x[1] && y[0] < d.y && d.y < y[1]))
    assert.ok(x[0] > 90 && y[1] < -50)
  }
})

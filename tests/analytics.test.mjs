import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { binPareto, quadrantAnalysis, quadrantOf, stackedWafer, yieldComparison } from '../src/analytics.ts'
import { binSummary } from '../src/inspection.ts'

const die = (x, y, status, bin = null) => ({ x, y, status, bin })
const wafer = (wafer_id, dies) => ({ wafer_id, dies })
const empty = wafer('empty', [die(8, -1, 'INACTIVE', 0)])
const a = wafer('A', [die(5, 1, 'FAIL', 0), die(1, 5, 'PASS', 0)])
const b = wafer('B', [die(1, 5, 'INACTIVE'), die(5, 1, 'FAIL', 7)])
const c = wafer('C', [die(5, 1, 'PASS'), die(5, 2, 'FAIL')])

test('lot metadata is independent from grid, unknowns are not a lot', () => {
  const x = { ...a, lot_id: '001' }
  const y = { ...b, lot_id: '001' }
  const z = { ...c, lot_id: '001' }
  assert.equal(stackedWafer([x, y]).layoutMismatch, false)
  assert.equal(stackedWafer([x, z]).layoutMismatch, true)
  assert.equal(stackedWafer([x, z]).mixedLots, false)
  const stack = stackedWafer([x, { ...y, lot_id: '1' }, empty])
  assert.equal(stack.mixedLots, true)
  assert.equal(stack.unknownLotCount, 1)
  assert.deepEqual(stack.lots.map(l => l.lot_id), ['001', '1', null])
  assert.equal(stackedWafer([a, b]).mixedLots, false)
  assert.equal(stackedWafer([a, b]).unknownLotCount, 2)
})

test('identical grids in different row order, inactive and repeated failures', () => {
  const result = stackedWafer([a, b])
  assert.equal(result.layoutMismatch, false)
  assert.deepEqual(result.repeated, [{ x: 5, y: 1, pass: 0, fail: 2, tested: 2, failRate: 100 }])
  assert.equal(result.cells[1].tested, 1)
  assert.equal(result.cells[1].failRate, 0)
})

test('equal-size partial overlap and changed selection use coordinate-specific denominators', () => {
  const result = stackedWafer([a, b, c])
  assert.equal(result.layoutMismatch, true)
  assert.equal(result.cells.length, 3)
  assert.equal(result.repeated[0].failRate, 2 / 3 * 100)
  assert.equal(result.cells[2].tested, 1)
  assert.equal(stackedWafer([a, c]).repeated.length, 0)
  assert.equal(stackedWafer([a]).cells.length, 2)
  assert.equal(stackedWafer([a, wafer('short', a.dies.slice(0, 1))]).layoutMismatch, true)
})

test('only failed dies contribute to Pareto, including missing bin and 0', () => {
  const result = binPareto([a, b, c, wafer('D', [die(0, 0, 'FAIL', 7)])])
  assert.equal(result.unassigned, 1)
  assert.deepEqual(result.rows, [
    { bin: 7, fail: 2, cumulativePct: 50 },
    { bin: 0, fail: 1, cumulativePct: 75 },
    { bin: null, fail: 1, cumulativePct: 100 },
  ])
  assert.equal(binPareto([a]).failures, 1)
  assert.deepEqual(binPareto([wafer('good', [die(0, 0, 'PASS')])]).rows, [])
})

test('centroid excludes inactive dies, axes go right and up exactly once', () => {
  const data = wafer('offset', [
    die(10, -4, 'FAIL'), die(11, -4, 'PASS'), die(9, -4, 'FAIL'),
    die(10, -3, 'PASS'), die(10, -5, 'FAIL'), die(-100, -500, 'INACTIVE'),
  ])
  const { center, rows } = quadrantAnalysis(data)
  assert.deepEqual(center, { x: 10, y: -4 })
  assert.equal(quadrantOf({ x: 9, y: -5 }, center), 'Q3')
  assert.deepEqual(rows.map(r => [r.id, r.tested, r.pass, r.fail, r.failRate]), [
    ['Q1', 3, 2, 1, 1 / 3 * 100], ['Q2', 1, 0, 1, 100],
    ['Q3', 0, 0, 0, null], ['Q4', 1, 0, 1, 100],
  ])
})

test('sort yield both ways and distinguish zero yield from no tests', () => {
  assert.deepEqual(yieldComparison([empty, a, b]).map(r => r.yieldPct), [0, 50, null])
  assert.deepEqual(yieldComparison([empty, a, b], 'desc').map(r => r.yieldPct), [50, 0, null])
  assert.equal(yieldComparison([b])[0].tested, 1)
})

test('empty selection, inactive-only and single-die input', () => {
  assert.deepEqual(stackedWafer([]).cells, [])
  assert.equal(stackedWafer([empty]).cells[0].failRate, null)
  assert.equal(quadrantAnalysis(empty).center, null)
  assert.equal(binPareto([empty]).failures, 0)
  assert.deepEqual(yieldComparison([]), [])
  assert.equal(quadrantAnalysis(wafer('one', [die(0, 0, 'PASS')])).rows[0].tested, 1)
})

// These fixed fixtures contain no quoted fields. Read the original CSV independently of the API.
for (const file of ['wafer_overlap', 'wafer_bins', 'wafer_demo']) {
  test(file + ': raw CSV counts agree with all four analyses and Bin distribution', () => {
    const lines = readFileSync(new URL('../sample_data/' + file + '.csv', import.meta.url), 'utf8')
      .trim().split(/\r?\n/).slice(1)
    const groups = new Map()
    const raw = lines.map(line => {
      const [id, x, y, status, bin] = line.split(',')
      if (!groups.has(id)) groups.set(id, wafer(id, []))
      const row = die(+x, +y, status, bin ? +bin : null)
      groups.get(id).dies.push(row)
      return row
    })
    const wafers = [...groups.values()]
    const stack = stackedWafer(wafers)
    const pareto = binPareto(wafers)
    if (file === 'wafer_overlap') {
      assert.deepEqual(stack.repeated.map(p => [p.x, p.y, p.tested, p.fail]),
        [[0, 0, 4, 3], [-1, 0, 2, 2], [0, -1, 3, 2], [0, 1, 2, 2]])
      assert.deepEqual(pareto.rows.map(r => [r.bin, r.fail, r.cumulativePct.toFixed(1)]),
        [[7, 4, '36.4'], [8, 3, '63.6'], [0, 2, '81.8'], [null, 2, '100.0']])
      assert.deepEqual(yieldComparison(wafers).map(r => [r.wafer_id, r.yieldPct.toFixed(1)]),
        [['D', '0.0'], ['A', '55.6'], ['B', '62.5'], ['C', '71.4']])
      assert.deepEqual(quadrantAnalysis(wafers[0]).rows.map(r => [r.tested, r.fail]),
        [[4, 2], [2, 1], [1, 0], [2, 1]])
    }
    assert.equal(stack.cells.length, new Set(raw.map(d => [d.x, d.y].join(','))).size)
    for (const p of stack.cells) {
      const tested = raw.filter(d => d.x === p.x && d.y === p.y && d.status !== 'INACTIVE')
      assert.equal(p.tested, tested.length)
      assert.equal(p.fail, tested.filter(d => d.status === 'FAIL').length)
    }
    assert.equal(pareto.failures, raw.filter(d => d.status === 'FAIL').length)
    assert.equal(pareto.rows.at(-1).cumulativePct, 100)
    for (const row of binSummary(raw)) {
      assert.equal(pareto.rows.find(r => r.bin === row.bin)?.fail ?? 0, row.fails)
    }
    for (const row of yieldComparison(wafers)) {
      const w = groups.get(row.wafer_id)
      const pass = w.dies.filter(d => d.status === 'PASS').length
      const fail = w.dies.filter(d => d.status === 'FAIL').length
      assert.equal(row.yieldPct, pass / (pass + fail) * 100)
      const quadrants = quadrantAnalysis(w).rows
      assert.equal(quadrants.reduce((sum, q) => sum + q.fail, 0), fail)
      assert.equal(quadrants.reduce((sum, q) => sum + q.pass, 0), pass)
    }
  })
}

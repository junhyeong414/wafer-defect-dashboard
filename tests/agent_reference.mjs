import { readFileSync } from 'node:fs'
import { yieldComparison, quadrantAnalysis, binPareto, stackedWafer } from '../src/analytics.ts'

const wafers = JSON.parse(readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify({
  yields: yieldComparison(wafers),
  bins: wafers.map(w => binPareto([w])),
  quadrants: wafers.map(quadrantAnalysis),
  stacked: stackedWafer(wafers),
}))

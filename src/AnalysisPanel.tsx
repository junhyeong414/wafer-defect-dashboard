import { useMemo, useState } from 'react'
import { ArrowDown, X } from 'lucide-react'
import { ParetoChart, QuadrantChart, YieldChart } from './AnalysisCharts'
import { StackedMap } from './StackedMap'
import type { Bin, BinNames } from './inspection'
import type { Quadrant } from './analytics'
import type { Wafer } from './types'

const titles = {
  stacked: 'Stacked Wafer Map',
  pareto: 'Bin Pareto',
  quadrants: 'Quadrant analysis',
  yields: 'Yield comparison',
}
export type AnalysisView = keyof typeof titles
export function isAnalysis(id: string): id is AnalysisView {
  return Object.prototype.hasOwnProperty.call(titles, id)
}

type Props = {
  view: string
  wafer: Wafer
  wafers: Wafer[]
  names: BinNames
  onWafer: (w: Wafer) => void
  onBin: (bin: Bin, w: Wafer) => void
  onRegion: (region: Quadrant) => void
  close: () => void
}

export function AnalysisPanel({ view, wafer, wafers, names, onWafer, onBin, onRegion, close }: Props) {
  const [ids, setIds] = useState(() => new Set(wafers.map(w => w.wafer_id)))
  const selected = useMemo(() => wafers.filter(w => ids.has(w.wafer_id)), [wafers, ids])
  const [currentOnly, setCurrentOnly] = useState(true)
  const single = useMemo(() => [wafer], [wafer])
  if (!isAnalysis(view)) return null
  const multi = view !== 'quadrants' && (view !== 'pareto' || !currentOnly)
  return <section id="analytics" className="panel min-w-0 p-5 text-xs leading-5 text-slate-600 md:p-6">
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <div className="eyebrow">{multi ? 'Multi-wafer analysis' : 'Wafer · ' + wafer.wafer_id}</div>
        <h2 className="mt-2 text-lg font-semibold text-slate-900">{titles[view]}</h2>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {view === 'pareto' && <div className="switcher">
          <button aria-pressed={currentOnly} onClick={() => setCurrentOnly(true)}>Current wafer</button>
          <button aria-pressed={!currentOnly} onClick={() => setCurrentOnly(false)}>Selected wafers</button>
        </div>}
        <button className="button-secondary" onClick={close}><ArrowDown size={14} />Wafer map</button>
      </div>
    </div>
    {multi && <div className="mb-4 rounded-xl border border-line bg-slate-50 p-3">
      <div className="flex flex-wrap items-center gap-3">
        <strong className="text-slate-800">분석 대상 · {selected.length} / {wafers.length}장</strong>
        <button className="text-signal" onClick={() => setIds(new Set(wafers.map(w => w.wafer_id)))}>Select all</button>
        <button className="flex items-center gap-1 text-slate-600" onClick={() => setIds(new Set())}><X size={12} />Clear</button>
        <span className="text-[11px] text-slate-500">중첩 · 선택 Pareto · 수율 비교에 공통 적용</span>
      </div>
      <div className="mt-2 flex max-h-28 flex-wrap gap-2 overflow-auto">
        {wafers.map(({ wafer_id: id }) => <label key={id}
          className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1 font-mono ${ids.has(id) ? 'border-blue-200 bg-blue-50 text-blue-800' : 'border-line bg-white'}`}>
          <input type="checkbox" className="accent-blue-600" checked={ids.has(id)}
            onChange={event => {
              const next = new Set(ids)
              if (event.target.checked) next.add(id)
              else next.delete(id)
              setIds(next)
            }} />{id}
        </label>)}
      </div>
    </div>}
    {multi && !selected.length ? <p role="status">분석할 웨이퍼를 선택하세요.</p> : <>
      {view === 'stacked' && <StackedMap wafers={selected} />}
      {view === 'pareto' && <ParetoChart wafers={multi ? selected : single} names={names} onBin={onBin} />}
      {view === 'quadrants' && <QuadrantChart wafer={wafer} onRegion={onRegion} />}
      {view === 'yields' && <YieldChart wafers={selected} onWafer={onWafer} />}
    </>}
  </section>
}

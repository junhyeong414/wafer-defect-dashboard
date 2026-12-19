import { useEffect, useMemo, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Layers3, RotateCcw, ScanSearch } from 'lucide-react'
import { DieMap, dieColor } from './DieMap'
import type { MapOptions } from './DieMap'
import { allDies, binLabel, binSummary, lotColors, mapBounds, statuses, statusColors, visibleDies } from './inspection'
import type { BinNames, Filters } from './inspection'
import type { Wafer } from './types'
import { AnalysisPanel } from './AnalysisPanel'
import type { Quadrant } from './analytics'
import type { WaferSelection } from './LotScope'

type Props = {
  view: string
  selection: WaferSelection
  wafer: Wafer
  compare: boolean
  navigate: (view: 'map' | 'compare') => void
  select: (wafer: Wafer) => void
}

export function InspectionPanel({ view, selection, wafer, compare, navigate, select }: Props) {
  const { wafers } = selection
  const [region, setRegion] = useState<Quadrant | null>(null)
  useEffect(() => setRegion(null), [wafer, compare])
  const [filters, setFilters] = useState<Filters>(allDies)
  const [byBin, setByBin] = useState(false)
  const [names, setNames] = useState<BinNames>({})
  const colors = useMemo(() => lotColors(wafers), [wafers])
  const bins = useMemo(() => binSummary(wafer.dies), [wafer])
  const options = useMemo(() => ({ colors, byBin, filters }), [colors, byBin, filters])
  const hasBins = colors.size > 1
  const codes = useMemo(() => Array.from(colors.keys()).filter(code =>
    code !== null || wafers.some(w => w.dies.some(d => d.bin === null))), [colors, wafers])

  return <div className="min-w-0 space-y-5">
    <AnalysisPanel view={view} selection={selection} wafer={wafer} names={names}
      onOpenMap={quadrant => {
        setRegion(quadrant ?? null)
        navigate('map')
      }}
      onWafer={w => {
        setFilters(allDies)
        setRegion(null)
        select(w)
      }}
      onBin={(bin, w) => {
        setFilters({ statuses: ['FAIL'], bin })
        setRegion(null)
        setByBin(hasBins)
        select(w)
      }}
    />
    <section id="map" tabIndex={-1} aria-labelledby="map-title" className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
        <div>
          <div className="eyebrow">Spatial signature</div>
          <h2 id="map-title" className="mt-1 text-lg font-semibold">{compare ? 'Compare wafers' : 'Wafer map'}
            {!compare && <span className="font-mono text-sm font-normal text-slate-500"> / {wafer.wafer_id}</span>}
          </h2>
        </div>
        <button className="button-secondary" onClick={() => navigate(compare ? 'map' : 'compare')}>
          {compare ? <><ScanSearch size={15} />Single wafer</> : <><Layers3 size={15} />Compare ({wafers.length})</>}
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-3 border-y border-line bg-slate-50/60 px-5 py-3 text-xs">
        <div className="switcher" role="group" aria-label="Color by">
          <button aria-pressed={!byBin} onClick={() => setByBin(false)}>Status</button>
          <button aria-pressed={byBin} disabled={!hasBins} onClick={() => setByBin(true)}>Bin</button>
        </div>
        {statuses.map(status => {
          const active = filters.statuses.includes(status)
          return <button key={status} aria-pressed={active} className="status-chip"
            onClick={() => setFilters({ ...filters, statuses: active
              ? filters.statuses.filter(s => s !== status) : [...filters.statuses, status] })}>
            <span className="swatch" style={{ background: statusColors[status] }} />{status}
          </button>
        })}
        {hasBins && <select aria-label="Filter by bin" value={String(filters.bin)} className="field max-w-44"
          onChange={event => {
            const value = event.target.value
            setFilters({ ...filters, bin: value === 'all' ? 'all' : value === 'null' ? null : Number(value) })
          }}>
          <option value="all">All bins</option>
          {codes.map(bin => <option key={String(bin)} value={String(bin)}>{binLabel(bin, names)}</option>)}
        </select>}
        <button className="flex items-center gap-1 text-signal" onClick={() => { setFilters(allDies); setRegion(null) }}><RotateCcw size={12} />Reset filters</button>
        {region && <button className="button-secondary" onClick={() => setRegion(null)}>{region} 강조 해제 ×</button>}
      </div>
      {byBin && <div className="flex max-h-24 flex-wrap gap-3 overflow-auto border-b border-line px-5 py-3 text-xs">
        {codes.map(bin => <span className="flex items-center gap-1.5" key={String(bin)}>
          <span className="swatch" style={{ background: colors.get(bin) }} />{binLabel(bin, names)}
        </span>)}
      </div>}
      {compare ? <Comparison wafers={wafers} current={wafer} options={options} select={select} />
        : <DieMap key={wafer.wafer_id} wafer={wafer} options={options} names={names} region={region} />}
    </section>

    <section className="panel p-5" id="bins">
      <div className="eyebrow">Bin breakdown</div>
      <h2 className="mt-1 text-lg font-semibold">Bin distribution <span className="font-mono text-sm font-normal text-slate-500">/ {wafer.wafer_id}</span></h2>
      <p className="my-2 text-xs leading-5 text-slate-500">비율은 필터와 관계없이 선택한 웨이퍼의 전체 Die 기준입니다. 비활성 Die도 포함합니다.</p>
      {hasBins ? <p className="mb-3 text-xs text-slate-500">검사 유형명은 현재 파일의 모든 웨이퍼에 적용되며 새 파일을 열면 초기화됩니다.</p>
        : <p className="mb-3 text-xs text-slate-500">Bin 정보가 없습니다. CSV에 bin 열을 추가하면 Bin별 분류를 사용할 수 있습니다.</p>}
      <div className="max-h-72 overflow-auto">
        <table className="w-full min-w-[420px] text-left text-xs">
          <thead className="sticky top-0 bg-white text-slate-500"><tr>
            <th>Bin</th><th>Die</th><th>Share</th><th>Fail die</th><th>Test type</th>
          </tr></thead>
          <tbody>{bins.map(({ bin, count, share, fails }) => <tr key={String(bin)} className="border-t border-line">
            <td><span className="inline-flex items-center gap-2"><span className="swatch" style={{ background: colors.get(bin) }} />{bin ?? 'Unassigned'}</span></td>
            <td>{count.toLocaleString()}</td><td>{share.toFixed(1)}%</td><td>{fails.toLocaleString()}</td>
            <td>{bin === null ? '—' : <input className="field w-full min-w-28" aria-label={`Test type for Bin ${bin}`} placeholder="검사 유형명" maxLength={60}
              value={names[bin] ?? ''} onChange={e => setNames({ ...names, [bin]: e.target.value })} />}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>
  </div>
}

// Small multiples use canvas to avoid allocating a WebGL context per wafer.
function Thumbnail({ wafer, options }: { wafer: Wafer; options: MapOptions }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const dies = useMemo(() => visibleDies(wafer.dies, options.filters), [wafer, options.filters])
  const { x, y } = useMemo(() => mapBounds(wafer.dies), [wafer])
  useEffect(() => {
    const ctx = canvas.current?.getContext('2d')
    if (!ctx) return
    const extent = ctx.canvas.width
    const scale = extent / Math.max(x[1] - x[0], y[1] - y[0])
    const side = Math.max(1, Math.min(30, scale * 0.85))
    ctx.clearRect(0, 0, extent, extent)
    const cx = (x[0] + x[1]) / 2
    const cy = (y[0] + y[1]) / 2
    for (const die of dies) {
      ctx.fillStyle = dieColor(die, options)
      ctx.fillRect((extent - side) / 2 + (die.x - cx) * scale,
        (extent - side) / 2 - (die.y - cy) * scale, side, side)
    }
  }, [dies, x, y, options])
  return <div className="relative mx-auto w-full max-w-[235px]">
    <canvas ref={canvas} width={600} height={600} className="w-full" aria-label={`${wafer.wafer_id} · ${dies.length} visible dies`} />
    {!dies.length && <span className="absolute inset-0 grid place-items-center text-xs text-slate-500">No matching dies</span>}
  </div>
}

function Comparison({ wafers, current, options, select }: {
  wafers: Wafer[]; current: Wafer; options: MapOptions; select: Props['select']
}) {
  const [limit, setLimit] = useState(4)
  const [page, setPage] = useState(() => Math.floor(wafers.indexOf(current) / limit))
  const start = page * limit
  return <div className="p-4">
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
      <span>웨이퍼를 클릭해 상세 보기 · 수율과 불량 개수는 필터 적용 전 기준</span>
      <div className="flex items-center gap-2">
        {wafers.length > 4 && <select aria-label="Maps per page" className="field" value={limit}
          onChange={e => { setLimit(Number(e.target.value)); setPage(0) }}>
          <option value="4">4 maps</option><option value="8">8 maps</option>
        </select>}
        <button className="button-icon" aria-label="Previous wafers" disabled={!page} onClick={() => setPage(page - 1)}><ChevronLeft size={14} /></button>
        {start + 1}–{Math.min(start + limit, wafers.length)} / {wafers.length}
        <button className="button-icon" aria-label="Next wafers" disabled={start + limit >= wafers.length} onClick={() => setPage(page + 1)}><ChevronRight size={14} /></button>
      </div>
    </div>
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
      {wafers.slice(start, start + limit).map(w => <button key={w.wafer_id}
        className={`min-w-0 rounded-xl border p-2 hover:border-signal sm:p-3 ${w === current ? 'border-signal bg-blue-50/40' : 'border-line'}`}
        onClick={() => select(w)}>
        <span className="block font-mono text-xs font-semibold">{w.wafer_id}</span>
        <Thumbnail wafer={w} options={options} />
        <span className="flex flex-wrap justify-center gap-x-3 gap-y-1 text-xs">
          <span className="text-emerald-700">Yield {w.kpis.total_die && w.kpis.yield != null ? w.kpis.yield.toFixed(1) + '%' : '—'}</span>
          <span className="text-red-600">Fail {w.kpis.fail_die}</span>
        </span>
      </button>)}
    </div>
  </div>
}

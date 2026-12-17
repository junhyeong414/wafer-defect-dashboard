import { useMemo, useState } from 'react'
import Plot from 'react-plotly.js'
import { binPareto, quadrantAnalysis, yieldComparison } from './analytics'
import type { Quadrant } from './analytics'
import { binLabel } from './inspection'
import type { Bin, BinNames } from './inspection'
import type { Wafer } from './types'

const format = (pct: number | null) => pct === null ? '—' : pct.toFixed(1) + '%'

export function ParetoChart({ wafers, names, onBin }: {
  wafers: Wafer[]
  names: BinNames
  onBin: (bin: Bin, wafer: Wafer) => void
}) {
  const { failures, rows, unassigned } = useMemo(() => binPareto(wafers), [wafers])
  if (!failures) return <p className="py-5">선택한 범위에 FAIL Die가 없습니다.</p>
  const labels = rows.map(r => binLabel(r.bin, names))
  const x = rows.map((_, i) => i)
  function choose(index: number) {
    const bin = rows[index].bin
    const match = wafers.find(w => w.dies.some(d => d.status === 'FAIL' && d.bin === bin))
    if (match) onBin(bin, match)
  }
  return <>
    <p>FAIL {failures.toLocaleString()}개 기준 · 막대나 Bin을 클릭하면 해당 불량이 있는 첫 웨이퍼에 FAIL과 Bin 필터를 적용합니다.</p>
    {unassigned > 0 && <p className="mt-2 text-amber-800">Bin이 없는 FAIL {unassigned}개는 Unassigned로 집계했습니다.</p>}
    <div className="overflow-x-auto">
      <div style={{ minWidth: Math.max(380, 120 + rows.length * 90) }}>
        <Plot data={[
          { type: 'bar', x, y: rows.map(r => r.fail), name: 'Fail die', marker: { color: '#3975e8' },
            text: rows.map(r => String(r.fail)), textposition: 'inside',
            hovertemplate: '%{y} FAIL<extra></extra>' },
          { type: 'scatter', x, y: rows.map(r => r.cumulativePct), yaxis: 'y2',
            mode: 'lines+markers', name: 'Cumulative %', line: { color: '#dc7620', width: 2.5 },
            marker: { size: 8 }, hovertemplate: '%{y:.1f}%<extra></extra>' },
        ]}
          layout={{
            autosize: true, bargap: 0.45, margin: { l: 55, r: 60, t: 48, b: 83 },
            font: { size: 11, color: '#475569' }, legend: { orientation: 'h', y: 1.22 },
            xaxis: { title: { text: 'Bin / Test type' }, tickvals: x,
              ticktext: labels.map(s => (s.length > 16 ? s.slice(0, 15) + '…' : s).replace(/</g, '&lt;')),
              tickangle: -20, fixedrange: true, range: [-0.6, rows.length - 0.4] },
            yaxis: { title: { text: 'FAIL (Die)' }, rangemode: 'tozero', fixedrange: true,
              gridcolor: '#e2e8f0', dtick: rows[0].fail < 8 ? 1 : undefined },
            yaxis2: { title: { text: 'Cumulative (%)' }, overlaying: 'y', side: 'right',
              tickmode: 'array', tickvals: [0, 25, 50, 75, 100],
              range: [0, 105], fixedrange: true, showgrid: false },
          }}
          style={{ width: '100%', height: 335 }} useResizeHandler config={{ displayModeBar: false }}
          onClick={({ points }) => { if (points[0]) choose(points[0].pointNumber) }} />
      </div>
    </div>
    <div className="max-h-40 overflow-auto">
      <table className="analysis-table">
        <thead><tr><th>Bin / Test type</th><th>FAIL (Die)</th><th>누적 비율</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={String(r.bin)}>
          <td><button className="text-left font-medium text-signal underline" onClick={() => choose(i)}>{labels[i]}</button></td>
          <td>{r.fail}</td><td>{format(r.cumulativePct)}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </>
}

export function QuadrantChart({ wafer, onRegion }: {
  wafer: Wafer
  onRegion: (id: Quadrant) => void
}) {
  const { center, rows } = useMemo(() => quadrantAnalysis(wafer), [wafer])
  if (!center) return <p>검사된 Die가 없어 사분면을 계산할 수 없습니다.</p>
  return <>
    <p className="leading-6">활성 Die의 평균 좌표 ({center.x.toFixed(3)}, {center.y.toFixed(3)})가 중심입니다.
      경계는 X ≥ 중심이면 오른쪽, Y ≥ 중심이면 위쪽에 포함합니다. 좌표는 표시할 때만 반올림합니다.</p>
    <p className="mt-1">불량률 = FAIL / (PASS + FAIL) × 100 · INACTIVE 제외 · 행을 클릭해 지도에서 강조</p>
    <div className="mt-4 overflow-x-auto">
      <div className="min-w-[510px]">
        <div className="chart-row quadrant-row chart-head">
          <span>영역</span><span>불량률 (%) · 0 – 100</span><span>검사 Die</span><span>PASS</span><span>FAIL</span>
        </div>
        {rows.map((r, i) => <button key={r.id} className="chart-row quadrant-row" onClick={() => onRegion(r.id)}>
          <span>{r.id} · {['우상', '좌상', '좌하', '우하'][i]}</span>
          <Bar value={r.failRate} color="#e57255" />
          <span>{r.tested}</span><span>{r.pass}</span><span>{r.fail}</span>
        </button>)}
      </div>
    </div>
    <p className="mt-2">검사 수가 0인 영역은 — 로 표시합니다. Core / Mid / Edge 분석은 Pattern Review에서 확인하세요.</p>
  </>
}

function Bar({ value, color, display = value }: { value: number | null; color: string; display?: number | null }) {
  return <span className="flex items-center gap-3">
    <span className="h-3 flex-1 overflow-hidden rounded bg-slate-100">
      <span className="block h-full rounded" style={{ background: color, width: (value ?? 0) + '%' }} />
    </span>
    <span className="w-14 text-right font-mono">{format(display)}</span>
  </span>
}

export function YieldChart({ wafers, onWafer }: { wafers: Wafer[]; onWafer: (w: Wafer) => void }) {
  const [order, setOrder] = useState<'asc' | 'desc'>('asc')
  const rows = useMemo(() => yieldComparison(wafers, order), [wafers, order])
  const lookup = useMemo(() => new Map(wafers.map(w => [w.wafer_id, w])), [wafers])
  return <>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p>수율 = PASS / (PASS + FAIL) × 100 · INACTIVE 제외 · 검사 수가 없으면 — 표시</p>
      <div className="switcher">
        <button aria-pressed={order === 'asc'} onClick={() => setOrder('asc')}>Lowest first</button>
        <button aria-pressed={order === 'desc'} onClick={() => setOrder('desc')}>Highest first</button>
      </div>
    </div>
    <div className="mt-4 max-h-[420px] overflow-auto">
      <div className="min-w-[440px]">
        <div className="chart-row yield-row chart-head"><span>Wafer ID</span><span>수율 (%) · 0 – 100</span><span>FAIL</span><span>검사 Die</span></div>
        {rows.map(r => {
          const wafer = lookup.get(r.wafer_id)!
          return <button key={r.wafer_id} className="chart-row yield-row" onClick={() => onWafer(wafer)}>
            <span className="font-mono text-signal">{r.wafer_id}</span>
            <Bar value={r.yieldPct} display={r.tested ? wafer.kpis.yield : null} color="#3975e8" />
            <span>{r.fail}</span><span>{r.tested}</span>
          </button>
        })}
      </div>
    </div>
    <p className="mt-3">막대를 선택해 해당 웨이퍼를 엽니다. 수율 순서는 공정 합격 기준을 의미하지 않습니다.</p>
  </>
}

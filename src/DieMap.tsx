import { useEffect, useMemo, useRef, useState } from 'react'
import Plot from 'react-plotly.js'
import { Crosshair, X } from 'lucide-react'
import { binLabel, mapBounds, statusColors, visibleDies } from './inspection'
import type { Bin, BinNames, Filters } from './inspection'
import type { Die, Wafer } from './types'
import { quadrantAnalysis, quadrantOf } from './analytics'
import type { Quadrant } from './analytics'

export type MapOptions = {
  colors: Map<Bin, string>
  byBin: boolean
  filters: Filters
}

export function dieColor(die: Die, options: MapOptions) {
  return options.byBin ? options.colors.get(die.bin)! : statusColors[die.status]
}

function inRegion(die: Die, center: { x: number; y: number }, region: Quadrant) {
  return die.status !== 'INACTIVE' && quadrantOf(die, center) === region
}

export function DieMap({ wafer, options, names, region }: {
  wafer: Wafer
  options: MapOptions
  names: BinNames
  region: Quadrant | null
}) {
  const [selected, setSelected] = useState<Die | null>(null)
  const container = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ width: 0, height: 0 })
  const bounds = useMemo(() => mapBounds(wafer.dies), [wafer])
  const visible = useMemo(() => visibleDies(wafer.dies, options.filters), [wafer, options.filters])
  const center = useMemo(() => region ? quadrantAnalysis(wafer).center : null, [wafer, region])
  const chosen = selected && visible.includes(selected) ? selected : null
  useEffect(() => {
    if (selected && !chosen) setSelected(null)
  }, [selected, chosen])
  useEffect(() => {
    const observer = new ResizeObserver(([{ contentRect }]) => {
      setSize({ width: Math.floor(contentRect.width), height: Math.floor(contentRect.height) })
    })
    observer.observe(container.current!)
    return () => observer.disconnect()
  }, [])

  const markerSize = Math.max(2, Math.min(20,
    (size.width - 32) / (bounds.x[1] - bounds.x[0]),
    (size.height - 48) / (bounds.y[1] - bounds.y[0])) * 0.9)
  const points = useMemo(() => ({
    x: visible.map(die => die.x),
    y: visible.map(die => die.y),
    text: visible.map(die => `X ${die.x} · Y ${die.y}<br>${die.status}<br>${binLabel(die.bin, {})}`),
    marker: {
      size: markerSize, color: visible.map(die => dieColor(die, options)),
      opacity: center && region ? visible.map(die => inRegion(die, center, region) ? 1 : 0.12) : 1,
      line: { width: markerSize > 6 ? 0.6 : 0, color: center ? '#334155' : 'white' },
    },
  }), [visible, options, markerSize, center, region])
  const axis = { showticklabels: false, zeroline: false, gridcolor: '#edf2f7' }

  return <>
    <div ref={container} className="relative h-[380px] w-full md:h-[465px]">
      {!visible.length && <div className="absolute inset-0 grid place-items-center text-xs text-slate-500">조건에 맞는 Die가 없습니다. 필터를 초기화하세요.</div>}
      {size.width > 0 && visible.length > 0 && <Plot
        data={[{
          ...points, type: visible.length > 5000 ? 'scattergl' : 'scatter', mode: 'markers',
          hovertemplate: '%{text}<extra></extra>',
        }, {
          type: visible.length > 5000 ? 'scattergl' : 'scatter', mode: 'markers', hoverinfo: 'skip',
          x: chosen ? [chosen.x] : [], y: chosen ? [chosen.y] : [],
          marker: {
            size: Math.max(14, markerSize + 7), color: 'transparent', line: { width: 2.5, color: '#1d4ed8' },
            opacity: chosen && center && region && !inRegion(chosen, center, region) ? 0.3 : 1,
          },
        }]}
        layout={{
          ...size, margin: { l: 16, r: 16, t: 32, b: 16 }, showlegend: false,
          paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
          uirevision: wafer.wafer_id + (region ?? ''), dragmode: 'pan',
          shapes: center && region ? [{
            type: 'rect', layer: 'below', fillcolor: 'rgba(37,99,235,.07)',
            line: { color: '#2563eb', width: 1, dash: 'dot' },
            x0: center.x, y0: center.y,
            x1: bounds.x[region === 'Q1' || region === 'Q4' ? 1 : 0],
            y1: bounds.y[region === 'Q1' || region === 'Q2' ? 1 : 0],
          }] : [],
          xaxis: { ...axis, range: [...bounds.x], scaleanchor: 'y', scaleratio: 1 },
          yaxis: { ...axis, range: [...bounds.y] },
          hoverlabel: { bgcolor: '#ffffff', bordercolor: '#cbd5e1', font: { color: '#0f172a', size: 11 } },
        }}
        config={{ displaylogo: false, scrollZoom: true, doubleClick: 'reset',
          modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'] }}
        onClick={({ points }) => {
          const point = points.find(p => p.curveNumber === 0)
          if (point && visible[point.pointNumber]) setSelected(visible[point.pointNumber])
        }}
      />}
    </div>
    <div className="flex flex-wrap justify-between gap-2 border-t border-line px-5 py-3 text-[11px] text-slate-500">
      <span>{visible.length.toLocaleString()} / {wafer.dies.length.toLocaleString()} dies shown</span>
      <span>Scroll to zoom · Drag to pan · Double-click to reset</span>
    </div>
    <div aria-live="polite" className="flex items-center gap-3 border-t border-blue-100 bg-blue-50/60 px-5 py-4 text-xs">
      <Crosshair size={18} className="shrink-0 text-signal" />
      {chosen ? <>
        <dl className="flex min-w-0 flex-1 flex-wrap gap-x-6 gap-y-2">
          <div><dt>Wafer ID</dt><dd>{wafer.wafer_id}</dd></div>
          <div><dt>Die (X, Y)</dt><dd>({chosen.x}, {chosen.y})</dd></div>
          <div><dt>Status</dt><dd>{chosen.status}</dd></div>
          <div><dt>Bin</dt><dd>{binLabel(chosen.bin, names)}</dd></div>
        </dl>
        <button aria-label="Clear die selection" onClick={() => setSelected(null)} className="button-icon"><X size={14} /></button>
      </> : <span className="text-slate-600">Die를 클릭하면 좌표, 상태, Bin 정보를 확인할 수 있습니다.</span>}
    </div>
  </>
}

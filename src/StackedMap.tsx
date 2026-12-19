import { useEffect, useMemo, useRef, useState } from 'react'
import Plot from 'react-plotly.js'
import { stackedWafer } from './analytics'
import type { Wafer } from './types'

type Cell = ReturnType<typeof stackedWafer>['cells'][number]
const rate = (p: Cell) => p.failRate === null ? '—' : p.failRate.toFixed(1) + '%'
const label = (p: Cell) => '(' + p.x + ', ' + p.y + ')'
const colors = ['#cbd5e1', '#ffdfb8', '#f9ac64', '#f8784c', '#df4745', '#a7193e']

function Heatmap({ cells, metric, selected, onSelect }: {
  cells: Cell[]
  metric: 'fail' | 'failRate'
  selected: Cell | null
  onSelect: (p: Cell) => void
}) {
  const container = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    observer.observe(container.current!)
    return () => observer.disconnect()
  }, [])
  const height = width < 500 ? 370 : 460
  const data = useMemo(() => {
    let xMin = Infinity, xMax = -Infinity, yMin = Infinity, yMax = -Infinity
    for (const p of cells) {
      xMin = Math.min(xMin, p.x)
      xMax = Math.max(xMax, p.x)
      yMin = Math.min(yMin, p.y)
      yMax = Math.max(yMax, p.y)
    }
    const size = Math.max(3, Math.min(26, (width - 90) / (xMax - xMin + 2), (height - 88) / (yMax - yMin + 2)) * 0.9)
    const max = metric === 'fail' ? cells.reduce((n, p) => Math.max(n, p.fail), 0) : 100
    return {
      max,
      trace: {
        x: cells.map(p => p.x), y: cells.map(p => p.y),
        text: cells.map(p => label(p) + '<br>Tested wafers ' + p.tested + '<br>FAIL ' + p.fail + '<br>Fail rate ' + rate(p)),
        marker: {
          symbol: 'square', size,
          color: cells.map(p => !p.tested ? '#f1f5f9' : !p.fail ? colors[0]
            : colors[Math.ceil((p[metric] ?? 0) / max * (colors.length - 1))]),
        },
      },
      xRange: [xMin - 1, xMax + 1], yRange: [yMin - 1, yMax + 1],
    }
  }, [cells, width, height, metric])
  const type = cells.length > 5000 ? 'scattergl' : 'scatter'
  const smallGrid = Math.max(data.xRange[1] - data.xRange[0], data.yRange[1] - data.yRange[0]) <= 8
  const axis = { gridcolor: '#edf2f7', zerolinecolor: '#cbd5e1', automargin: true, dtick: smallGrid ? 1 : undefined }
  return <div className="min-w-0">
    <div ref={container} className="w-full">
      {width > 0 && <Plot
        data={[
          { ...data.trace, type, mode: 'markers', hovertemplate: '%{text}<extra></extra>' },
          { type, mode: 'markers', hoverinfo: 'skip', x: selected ? [selected.x] : [], y: selected ? [selected.y] : [],
            marker: { color: 'transparent', size: data.trace.marker.size + 7, line: { color: '#1d4ed8', width: 2.5 } } },
        ]}
        layout={{
          width, height, margin: { t: 28, b: 50, l: 50, r: 18 }, showlegend: false,
          dragmode: 'pan', uirevision: [...data.xRange, ...data.yRange].join(','), font: { color: '#475569', size: 11 },
          xaxis: { ...axis, title: { text: 'Die X' }, range: [...data.xRange], scaleanchor: 'y' },
          yaxis: { ...axis, title: { text: 'Die Y' }, range: [...data.yRange] },
          hoverlabel: { bgcolor: 'white', font: { color: '#0f172a' } },
        }}
        config={{ displaylogo: false, scrollZoom: true, doubleClick: 'reset',
          modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'] }}
        onClick={({ points }) => {
          const point = points.find(p => p.curveNumber === 0)
          if (point && cells[point.pointNumber]) onSelect(cells[point.pointNumber])
        }}
      />}
    </div>
    <div className="flex flex-wrap items-center justify-center gap-2 text-[11px] text-slate-600">
      <span className="swatch border border-line bg-slate-100" />미검사
      <span className="swatch ml-2 bg-slate-300" />0
      {data.max > 0 && <>
        <span className="ml-2">{metric === 'fail' ? 'FAIL 횟수' : '불량률 (%)'}</span>
        <span className="flex overflow-hidden rounded">{colors.slice(1).map(color =>
          <span className="h-2.5 w-5" key={color} style={{ background: color }} />)}</span>
        <span>{data.max}{metric === 'fail' ? '회' : '%'}</span>
      </>}
    </div>
  </div>
}

export function StackedMap({ wafers }: { wafers: Wafer[] }) {
  const { cells, repeated, layoutMismatch } = useMemo(() => stackedWafer(wafers), [wafers])
  const [metric, setMetric] = useState<'fail' | 'failRate'>('fail')
  const [point, setPoint] = useState<Cell | null>(null)
  const selected = point && cells.includes(point) ? point : null
  const [limit, setLimit] = useState(40)
  return <>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p>CSV의 동일한 (X, Y) 좌표를 이동·회전 없이 겹칩니다. 누락 좌표와 INACTIVE는 검사 수에서 제외합니다.<br/>
        동일 Lot도 물리적 위치 일치는 확인할 수 없습니다. 제품, 원점, 방향, Die 간격을 대조하세요.</p>
      <div className="switcher">
        <button aria-pressed={metric === 'fail'} onClick={() => setMetric('fail')}>Fail count</button>
        <button aria-pressed={metric === 'failRate'} onClick={() => setMetric('failRate')}>Fail rate</button>
      </div>
    </div>
    {layoutMismatch && <p className="demo-banner mt-3">웨이퍼 크기 또는 좌표 배치가 다릅니다. 원점, 방향, Die 간격이 같은지 확인하세요. 위치마다 검사 수가 다를 수 있습니다.</p>}
    {wafers.length === 1 && <p className="mt-3 text-amber-800">한 장만 선택했습니다. 반복 불량 확인에는 두 장 이상이 필요합니다.</p>}
    <div className="mt-3 grid gap-4 xl:grid-cols-[minmax(0,1fr)_330px]">
      <Heatmap cells={cells} metric={metric} selected={selected} onSelect={setPoint} />
      <div className="min-w-0">
        <div aria-live="polite" className="rounded-xl border border-blue-100 bg-blue-50 p-4 text-blue-900">
          {selected ? <>
            <div className="font-mono font-semibold">Die {label(selected)}</div>
            <p className="mt-1">검사 {selected.tested}장 · PASS {selected.pass} · FAIL {selected.fail} · 불량률 {rate(selected)}</p>
          </> : '맵 또는 목록에서 좌표를 선택하세요.'}
        </div>
        <h3 className="mb-1 mt-4 text-sm font-semibold text-slate-900">반복 불량 위치 · {repeated.length}개</h3>
        <p>같은 좌표에서 2회 이상 FAIL이 발생한 위치입니다. 공정 원인은 추가 확인이 필요합니다.</p>
        {repeated.length > 0 && <div className="mt-3 max-h-72 overflow-auto">
          <table className="analysis-table">
            <thead><tr><th>(X, Y)</th><th>검사(장)</th><th>FAIL</th><th>불량률</th></tr></thead>
            <tbody>{repeated.slice(0, limit).map(p => <tr key={label(p)} className={selected === p ? 'bg-blue-50' : ''}>
              <td><button className="font-mono text-signal underline" onClick={() => setPoint(p)}>{label(p)}</button></td>
              <td>{p.tested}</td><td>{p.fail}</td><td>{rate(p)}</td>
            </tr>)}</tbody>
          </table>
          {repeated.length > limit && <button className="button-secondary" onClick={() => setLimit(limit + 40)}>더 보기</button>}
        </div>}
      </div>
    </div>
  </>
}

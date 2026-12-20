import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { InspectionPanel } from './InspectionPanel'
import { apiBase, authHeaders } from './api'
import { csvCell } from './report'
import { YieldAgent } from './YieldAgent'
import { useWaferSelection } from './LotScope'
import { isAnalysis } from './AnalysisPanel'
import {
  Activity,
  AlertTriangle,
  ArrowDownToLine,
  BarChart3,
  Bot,
  ChartNoAxesCombined,
  ChartColumnIncreasing,
  Crosshair,
  Layers,
  BookOpen,
  Check,
  Database,
  FileDown,
  FlaskConical,
  Gauge,
  Grid2X2,
  Layers3,
  Menu,
  Network,
  RefreshCw,
  ScanSearch,
  ShieldCheck,
  UploadCloud,
  X,
  Zap,
} from 'lucide-react'
import type { Analysis, DieStatus, Pattern, Wafer } from './types'

const API_BASE = apiBase(import.meta.env.VITE_API_BASE, location.hostname)
const missingApi = 'VITE_API_BASE 설정이 없거나 올바르지 않습니다. 배포 환경의 분석 서버 주소를 확인하세요.'

const fallbackAnalysis: Analysis = {
  source: 'DEMO / backend unavailable',
  current_wafer_id: 'WFR-0421',
  wafer_id: 'WFR-0421',
  kpis: { total_die: 24, pass_die: 19, fail_die: 5, inactive_die: 4, yield: 79.2, fail_rate: 20.8 },
  dies: Array.from({ length: 28 }, (_, index) => {
    const x = (index % 7) - 3
    const y = Math.floor(index / 7) - 1
    const status: DieStatus = [4, 10, 17, 18, 22].includes(index) ? 'FAIL' : index > 23 ? 'INACTIVE' : 'PASS'
    return { x, y, status, bin: status === 'PASS' ? 1 : status === 'FAIL' ? 7 : 0 }
  }),
  patterns: [],
  zones: [],
  status_counts: [{ status: 'Pass', count: 19 }, { status: 'Fail', count: 5 }, { status: 'Inactive', count: 4 }],
  wafers: [],
  schema: [],
  pattern_engine: { name: 'Rule-based spatial heuristics', status: 'unavailable', ai_status: 'AI model not connected', ai_ready: true },
}

function formatNumber(value: number) {
  return new Intl.NumberFormat('en-US').format(value)
}

function formatPercent(value: number | null | undefined) {
  if (value == null) return '—'
  return `${value.toFixed(1)}%`
}

async function requestAnalysis(signal: AbortSignal, file?: File, code = ''): Promise<Analysis> {
  if (API_BASE === null) throw new Error(missingApi)
  const body = new FormData()
  if (file) body.append('file', file)
  const response = await fetch(`${API_BASE}/api/${file ? 'analyze' : 'demo'}`,
    { signal, headers: authHeaders(code), redirect: 'error', cache: 'no-store',
      ...(file ? { method: 'POST', body } : {}) })
  const payload = await response.json().catch(() => null)
  if (!response.ok || !payload?.wafers?.length) {
    const detail = payload?.detail
    if (typeof detail === 'string') throw new Error(detail)
    if (detail?.message) {
      const hints = [detail.column, detail.missing_columns?.join(', '), detail.values?.slice(0, 5).join(', '),
        detail.row_count && `${detail.row_count}개 행`].filter(Boolean)
      throw new Error([detail.message, ...hints].join(' · '))
    }
    throw new Error(`분석 서버 응답을 확인할 수 없습니다 (HTTP ${response.status}). 다시 시도하세요.`)
  }
  return payload
}

const navigation = [
  { id: 'overview', label: 'Overview', icon: Grid2X2 },
  { id: 'agent', label: 'AI Yield Agent', icon: Bot },
  { id: 'map', label: 'Wafer Map', icon: ScanSearch },
  { id: 'bins', label: 'Bin analysis', icon: BarChart3 },
  { id: 'patterns', label: 'Pattern Review', icon: Network },
  { id: 'compare', label: 'Compare wafers', icon: Layers3 },
  { id: 'stacked', label: 'Stacked Wafer Map', icon: Layers },
  { id: 'pareto', label: 'Bin Pareto', icon: ChartNoAxesCombined },
  { id: 'quadrants', label: 'Quadrant analysis', icon: Crosshair },
  { id: 'yields', label: 'Yield comparison', icon: ChartColumnIncreasing },
  { id: 'lot', label: 'Wafer list', icon: Database },
  { id: 'schema', label: 'CSV schema', icon: BookOpen },
]

function App() {
  const inputRef = useRef<HTMLInputElement>(null)
  const request = useRef<AbortController | null>(null)
  const sourceFile = useRef<File | undefined>(undefined)
  const [code, setCode] = useState('')

  async function unlock(value: string) {
    if (loading || mode === 'local') return
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    const payload = await requestAnalysis(controller.signal, sourceFile.current, value)
    if (controller.signal.aborted) return
    if (!payload.agent?.session_id) throw new Error('AI 서버 설정을 확인한 뒤 다시 시도하세요.')
    setAnalysis(payload)
    setCode(value)
  }
  const [analysis, setAnalysis] = useState<Analysis>(fallbackAnalysis)
  const [revision, setRevision] = useState(0)
  const [activeNav, setActiveNav] = useState('overview')
  const [selectedWafer, setSelectedWafer] = useState(fallbackAnalysis.wafer_id)
  const [loading, setLoading] = useState('예제 데이터를 불러오는 중…')
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [mode, setMode] = useState<'demo' | 'uploaded' | 'local'>('local')
  const [compare, setCompare] = useState(false)
  const focusMapAfterAnalysis = useRef(false)
  const wafers = useMemo(() => analysis.wafers.length ? analysis.wafers : [analysis], [analysis])
  const selection = useWaferSelection(wafers)
  const currentWafer = wafers.find(w => w.wafer_id === selectedWafer) ?? wafers[0]
  const isDemoMode = mode !== 'uploaded'
  const fullWidth = compare || isAnalysis(activeNav)

  function navigate(id: string) {
    setSidebarOpen(false)
    setActiveNav(id)
    if (id === 'map' || id === 'compare') setCompare(id === 'compare')
    if (isAnalysis(id)) setCompare(false)
    focusMapAfterAnalysis.current = id === 'map' && (isAnalysis(activeNav) || activeNav === 'agent')
    if (focusMapAfterAnalysis.current) return
    requestAnimationFrame(() => {
      const target = isAnalysis(id) ? 'analytics' : id === 'compare' ? 'map' : id
      document.getElementById(target)?.scrollIntoView({ block: 'start' })
    })
  }

  // Wait for the analysis panel to unmount before positioning the single map.
  useLayoutEffect(() => {
    if (!focusMapAfterAnalysis.current || activeNav !== 'map' || compare) return
    focusMapAfterAnalysis.current = false
    const card = document.getElementById('map')
    card?.focus({ preventScroll: true })
    card?.scrollIntoView({ block: 'start' })
  }, [activeNav, compare])

  function selectWafer(wafer: Wafer) {
    setSelectedWafer(wafer.wafer_id)
    navigate('map')
  }

  async function load(file?: File, initial = false) {
    setToast('')
    setError('')
    request.current?.abort()
    if (file && (!file.name.toLowerCase().endsWith('.csv') || file.size > 20 * 1024 * 1024 || !file.size)) {
      setLoading('')
      setError(`${file.name} · 비어 있지 않은 20 MB 이하 CSV 파일을 선택하세요.`)
      return
    }
    const controller = new AbortController()
    request.current = controller
    setLoading(file ? `${file.name} 업로드 및 분석 중…` : '예제 데이터를 불러오는 중…')
    try {
      const payload = await requestAnalysis(controller.signal, file, code)
      if (controller.signal.aborted) return
      sourceFile.current = file
      setAnalysis(payload)
      selection.setIds(null)
      setSelectedWafer(payload.current_wafer_id)
      setMode(file ? 'uploaded' : 'demo')
      setRevision(n => n + 1)
      setCompare(false)
      if (!initial) setActiveNav('overview')
      if (file) setToast(`${file.name} 분석 완료 · 웨이퍼 ${payload.wafers.length}장`)
    } catch (reason) {
      if (controller.signal.aborted) return
      if (file) {
        const message = reason instanceof TypeError ? '분석 서버에 연결할 수 없습니다. 잠시 후 다시 시도하세요.'
          : reason instanceof Error ? reason.message : '업로드를 처리하지 못했습니다.'
        setError(`${file.name} 업로드 실패 · ${message}`)
      } else {
        setCode('')
        sourceFile.current = undefined
        setAnalysis(fallbackAnalysis)
        selection.setIds(null)
        setSelectedWafer(fallbackAnalysis.wafer_id)
        setMode('local')
        setRevision(n => n + 1)
        setCompare(false)
        if (!initial) setActiveNav('overview')
      }
    } finally {
      if (!controller.signal.aborted) setLoading('')
    }
  }

  useEffect(() => {
    // Do not navigate away if the user opened the agent during initial loading.
    void load(undefined, true)
    return () => request.current?.abort()
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 4000)
    return () => window.clearTimeout(timer)
  }, [toast])

  const handleExport = () => {
    const rows = [
      ['metric', 'value'],
      ['data_mode', isDemoMode ? 'DEMO MODE' : 'UPLOADED CSV'],
      ['wafer_id', currentWafer.wafer_id],
      ['total_die', currentWafer.kpis.total_die],
      ['pass_die', currentWafer.kpis.pass_die],
      ['fail_die', currentWafer.kpis.fail_die],
      ['inactive_die', currentWafer.kpis.inactive_die],
      ['yield_percent', currentWafer.kpis.total_die ? currentWafer.kpis.yield : null],
      ['fail_rate_percent', currentWafer.kpis.total_die ? currentWafer.kpis.fail_rate : null],
      ...(currentWafer.kpis.total_die ? currentWafer.patterns : []).map((pattern) => [`pattern_${pattern.name.toLowerCase().replace(/ /g, '_')}_rule_signal_score`, pattern.score]),
      ...currentWafer.zones.map((zone) => [`zone_${zone.zone.toLowerCase()}_fail_rate`, zone.total ? zone.fail_rate : null]),
    ]
    const csv = rows.map((row) => row.map(csvCell).join(',')).join('\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${currentWafer.wafer_id.toLowerCase()}_analysis.csv`
    link.click()
    URL.revokeObjectURL(url)
    setToast('분석 통계 CSV를 저장했습니다')
  }

  return (
    <div className="min-h-screen bg-ink text-slate-800">
      <div className="grain" />
      <div className="relative flex min-h-screen">
        <aside className={`${sidebarOpen ? 'translate-x-0' : '-translate-x-full'} fixed inset-y-0 left-0 z-40 flex w-[250px] flex-col border-r border-line bg-white px-5 py-6 backdrop-blur-xl transition-transform lg:sticky lg:h-screen lg:translate-x-0 overflow-y-auto shrink-0`}>
          <div className="flex items-center gap-3 px-2">
            <div className="relative grid h-9 w-9 place-items-center rounded-xl bg-signal shadow-[0_0_28px_rgba(255,117,87,.28)]">
              <div className="h-4 w-4 rounded-full border-2 border-ink" />
              <div className="absolute h-1.5 w-1.5 rounded-full bg-white" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-500">WFR / OPS</div>
              <div className="text-sm font-bold tracking-tight text-slate-900">WaferIQ</div>
            </div>
          </div>

          <div className="mt-12 px-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-slate-600">Workspace</div>
          <nav className="mt-3 space-y-1" aria-label="Workspace">
            {navigation.map(({ id, label, icon: Icon }) => (
              <button key={id} onClick={() => navigate(id)} aria-current={activeNav === id ? 'location' : undefined}
                className={`nav-item ${activeNav === id ? 'nav-active' : ''}`}>
                <Icon size={16} strokeWidth={1.8} />
                <span>{label}</span>
                {id === 'compare' && <span className="ml-auto font-mono">{wafers.length}</span>}
              </button>
            ))}
          </nav>
          <div className="mt-auto rounded-xl border border-line bg-slate-50 p-4 text-xs">
            <div className="eyebrow">Analysis</div>
            <div className="mt-2">{loading ? 'Processing…' : mode === 'local' ? 'Local demo preview' : 'Rule engine · FastAPI'}</div>
          </div>
        </aside>

        {sidebarOpen && <button aria-label="Close sidebar" className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={() => setSidebarOpen(false)} />}

        <main className="min-w-0 flex-1">
          <header className="sticky top-0 z-20 flex h-[74px] items-center justify-between border-b border-line bg-ink/90 px-5 backdrop-blur-xl md:px-8">
            <div className="flex items-center gap-3">
              <button aria-label="Open sidebar" className="rounded-lg border border-line p-2 text-slate-400 lg:hidden" onClick={() => setSidebarOpen(true)}><Menu size={18} /></button>
              <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex"><span className="h-2 w-2 rounded-full bg-mint" />Yield operations <span className="text-slate-400">/</span> <span className="text-slate-700">{navigation.find(item => item.id === activeNav)?.label}</span></div>
            </div>
            <div className="flex min-w-0 items-center gap-2 text-xs">
              <label htmlFor="wafer-select" className="text-slate-500">Wafer</label>
              <select id="wafer-select" className="field max-w-[45vw] font-mono" value={selectedWafer}
                onChange={e => {
                  if (isAnalysis(activeNav) || activeNav === 'agent') setSelectedWafer(e.target.value)
                  else selectWafer(wafers[e.target.selectedIndex])
                }}>
                {wafers.map(w => <option key={w.wafer_id} value={w.wafer_id}>{w.wafer_id}</option>)}
              </select>
              <button className="button-icon" title="Compare wafers" aria-label="Open comparison" onClick={() => navigate('compare')}><Layers3 size={16} /></button>
            </div>
          </header>

          <div className="mx-auto max-w-[1536px] px-5 py-7 md:px-8 md:py-10">
            <section id="overview" className="flex flex-col justify-between gap-6 xl:flex-row xl:items-end">
              <div>
                <div className="mb-3 flex flex-wrap items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-signal"><Activity size={13} />Inline quality console <span className="text-slate-400">·</span> {isDemoMode ? 'DEMO MODE' : 'UPLOADED CSV'} <span className="text-slate-400">·</span> {analysis.source}</div>
                <h1 className="text-3xl font-bold tracking-[-0.04em] text-slate-900 md:text-[42px]">Wafer quality intelligence<span className="text-signal">.</span></h1>
                <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">Inspect individual dies, review rule-based patterns and compare wafer yields.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button onClick={() => load()} disabled={!!loading} className="button-secondary"><RefreshCw size={15} />Load sample</button>
                <button onClick={() => inputRef.current?.click()} className="button-primary"><UploadCloud size={15} />Upload CSV</button>
                <button onClick={handleExport} disabled={!!loading || mode === 'local'} className="button-icon" title="Download analysis CSV"><ArrowDownToLine size={16} /></button>
                <input ref={inputRef} type="file" accept=".csv,text/csv" className="hidden" onChange={event => {
                  const file = event.target.files?.[0]
                  event.target.value = ''
                  if (file) void load(file)
                }} />
              </div>
            </section>

            {loading && <div role="status" className="mt-6 flex items-center gap-2 rounded-xl bg-blue-50 p-4 text-sm text-blue-800">
              <RefreshCw size={15} className="animate-spin" />{loading} 기존 화면은 완료 후 갱신됩니다.
            </div>}
            {isDemoMode && <div className="demo-banner mt-6"><FlaskConical size={17} className="shrink-0 text-amber-600" />
              <div><strong>DEMO MODE</strong>{mode === 'local'
                ? loading ? '로컬 미리보기입니다.' : API_BASE === null ? missingApi : 'Backend unavailable · 서버 연결에 실패해 로컬 미리보기를 표시합니다.'
                : '생성된 샘플 데이터입니다. 실제 분석을 위해 CSV를 업로드하세요.'}</div>
            </div>}
            {error && <div role="alert" className="mt-6 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              <AlertTriangle size={17} className="mt-0.5 shrink-0" />
              <div className="flex-1">{error}<div className="mt-1 text-xs">기존 결과를 유지했습니다. <button className="underline" onClick={() => navigate('schema')}>CSV 형식 확인</button></div></div>
              <button aria-label="Dismiss error" onClick={() => setError('')}><X size={15} /></button>
            </div>}

            <section className="mt-8 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <KpiCard label="Yield" value={currentWafer.kpis.total_die ? formatPercent(currentWafer.kpis.yield) : '—'} tone="mint" icon={<Gauge size={17} />} />
              <KpiCard label="Active die" value={formatNumber(currentWafer.kpis.total_die)} delta={`${formatNumber(currentWafer.kpis.pass_die)} passing`} tone="cyan" icon={<Grid2X2 size={17} />} />
              <KpiCard label="Fail die" value={formatNumber(currentWafer.kpis.fail_die)} delta={currentWafer.kpis.total_die ? `${formatPercent(currentWafer.kpis.fail_rate)} of active` : 'No active dies'} tone="signal" icon={<AlertTriangle size={17} />} />
              <KpiCard label="Edge risk" value={formatPercent(currentWafer.zones.find((zone) => zone.zone === 'Edge' && zone.total)?.fail_rate)} delta="Rule-based zone signal" tone="amber" icon={<Zap size={17} />} />
            </section>

            <YieldAgent key={revision} analysis={analysis} selection={selection} wafer={currentWafer.wafer_id} active={activeNav === 'agent'} api={API_BASE ?? ''} code={code} unlock={unlock} loading={!!loading}
              open={id => {
                const match = wafers.find(w => w.wafer_id === id)
                if (match) selectWafer(match)
              }} />
            <section className={`mt-5 grid gap-5 ${fullWidth ? '' : 'xl:grid-cols-[minmax(0,1.7fr)_minmax(330px,.8fr)]'}`}>
              <InspectionPanel key={revision} view={activeNav} wafer={currentWafer} selection={selection} compare={compare}
                navigate={navigate} select={selectWafer} />

              <div id="patterns" className={fullWidth ? 'grid gap-5 md:grid-cols-2' : 'space-y-5'}>
                <div className="panel p-5 md:p-6">
                  <div className="flex items-start justify-between"><div><div className="eyebrow">Defect signature</div><h2 className="mt-1 text-lg font-semibold text-slate-900">Rule-based signals</h2><p className="mt-1 font-mono text-xs text-slate-500">{currentWafer.wafer_id}</p></div><span className="badge badge-orange"><FlaskConical size={12} />RULE SIGNAL</span></div>
                  <div className="mt-5 space-y-4">{!currentWafer.kpis.total_die ? '미검사 · 검사 Die가 없어 패턴을 판단할 수 없습니다.' : currentWafer.patterns.map((pattern, index) => <PatternRow key={pattern.name} pattern={pattern} rank={index + 1} />)}</div>
                  <p className="mt-5 rounded-lg bg-blue-50 p-3 text-[11px] leading-5 text-slate-600">
                    {mode === 'local' ? '로컬 미리보기에서는 패턴 분석이 제공되지 않습니다.' : 'Scores indicate spatial rule strength, not AI probability or accuracy.'}
                  </p>
                </div>
                <ZoneChart zones={currentWafer.zones} />
              </div>
            </section>

            <section className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,.85fr)]">
              <div id="lot" className="panel min-w-0 p-5 md:p-6">
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start"><div><div className="eyebrow">Lot context</div><h2 className="mt-1 text-lg font-semibold text-slate-900">Wafer comparison</h2><p className="mt-1 text-xs text-slate-500">Select a wafer to open its map and analysis.</p></div><button className="button-secondary" onClick={() => navigate('compare')}><Layers3 size={14} />Compare ({wafers.length})</button></div>
                <div className="mt-5 overflow-x-auto"><table className="w-full min-w-[560px] text-left"><thead><tr className="border-b border-line text-[10px] uppercase tracking-[0.16em] text-slate-600"><th className="pb-3 pl-1 font-medium">Wafer</th><th className="pb-3 font-medium">Yield</th><th className="pb-3 font-medium">Fail die</th><th className="pb-3 font-medium">Primary signature</th><th className="pb-3 pr-1 text-right font-medium">Map</th></tr></thead><tbody>{wafers.map((wafer) => <WaferRow key={wafer.wafer_id} wafer={wafer} selected={wafer.wafer_id === selectedWafer} onSelect={() => selectWafer(wafer)} />)}</tbody></table></div>
              </div>
              <div id="schema" className="panel p-5 md:p-6">
                <div className="flex items-start justify-between">
                  <div><div className="eyebrow">Ingest contract</div><h2 className="mt-1 text-lg font-semibold text-slate-900">CSV schema</h2></div>
                  <a href={API_BASE === null ? undefined : `${API_BASE}/api/demo/csv`} target="_blank" rel="noopener" className="button-icon" title="Download demo CSV" aria-label="Download demo CSV"><FileDown size={16} /></a>
                </div>
                <div className="mt-4 space-y-2">{(analysis.schema.length ? analysis.schema : [{ field: 'wafer_id', type: 'string', required: 'yes', description: 'Wafer identifier' }, { field: 'die_x', type: 'integer', required: 'yes', description: 'X coordinate' }, { field: 'die_y', type: 'integer', required: 'yes', description: 'Y coordinate' }, { field: 'status', type: 'PASS | FAIL | INACTIVE', required: 'yes', description: 'Test result' }, { field: 'bin', required: 'no', description: 'Optional integer bin code' }]).map((field) => <div key={field.field} className="flex items-center gap-3 rounded-lg border border-line bg-slate-50 px-3 py-2.5"><div className="min-w-[76px] font-mono text-[11px] text-signal">{field.field}</div><div className="flex-1 text-[11px] text-slate-500">{field.description}</div><div className="font-mono text-[10px] text-slate-600">{field.required === 'yes' ? 'REQ' : 'OPT'}</div></div>)}</div>
                <div className="mt-5 flex gap-2 text-[11px] text-slate-500"><ShieldCheck size={14} className="text-mint" /><span>20 MB · 500,000 rows maximum. Use unique integer coordinates per wafer.</span></div>
              </div>
            </section>

            <footer className="mt-8 flex flex-wrap justify-between gap-3 border-t border-line py-5 text-[11px] text-slate-600">
              <span>CSV uploads are sent to the FastAPI server for analysis.</span>
              <span>FastAPI + pandas · React + Plotly</span>
            </footer>
          </div>
        </main>
      </div>
      {toast && <div className="toast" role="status"><Check size={15} className="text-mint" />{toast}</div>}
    </div>
  )
}

function KpiCard({ label, value, delta, tone, icon }: { label: string; value: string; delta?: string; tone: string; icon: React.ReactNode }) {
  return <div className="panel relative overflow-hidden p-5"><div className={`absolute right-[-20px] top-[-25px] h-24 w-24 rounded-full blur-3xl ${tone === 'signal' ? 'bg-signal/10' : tone === 'mint' ? 'bg-mint/10' : tone === 'cyan' ? 'bg-cyan/10' : 'bg-amber-300/10'}`} /><div className="relative flex items-center justify-between"><span className="eyebrow">{label}</span><span className={`kpi-icon ${tone}`}>{icon}</span></div><div className="relative mt-4 text-3xl font-semibold tracking-[-0.04em] text-slate-900">{value}</div>{delta && <div className="relative mt-2 flex items-center gap-1.5 text-[11px] text-slate-500"><span className={`h-1.5 w-1.5 rounded-full ${tone === 'signal' ? 'bg-red-500' : 'bg-mint'}`} />{delta}</div>}</div>
}

function PatternRow({ pattern, rank }: { pattern: Pattern; rank: number }) {
  return <div className="group"><div className="flex items-center gap-3"><div className={`grid h-7 w-7 place-items-center rounded-lg text-[11px] font-semibold ${rank === 1 ? 'bg-blue-50 text-signal' : 'bg-slate-100 text-slate-500'}`}>0{rank}</div><div className="flex-1"><div className="flex items-center justify-between gap-3"><span className="text-xs font-medium text-slate-800">{pattern.name}</span><span className={`font-mono text-[11px] ${rank === 1 ? 'text-signal' : 'text-slate-500'}`}>{pattern.score}/100</span></div><div className="mt-2 h-1 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${rank === 1 ? 'bg-signal' : 'bg-slate-300'}`} style={{ width: `${Math.max(pattern.score, 4)}%` }} /></div></div></div><div className="ml-10 mt-2 text-[10px] leading-4 text-slate-500">Heuristic signal strength · not AI probability · {pattern.evidence}</div></div>
}

function ZoneChart({ zones }: { zones: Wafer['zones'] }) {
  return <div className="panel p-5 md:p-6"><div className="flex items-start justify-between"><div><div className="eyebrow">Radial zones</div><h2 className="mt-1 text-lg font-semibold text-slate-900">Fail rate by radius</h2></div><div className="rounded-lg bg-blue-50 p-2 text-signal"><BarChart3 size={16} /></div></div><div className="mt-5 space-y-4">{zones.length === 0 && <p className="text-xs text-slate-500">No zone data available</p>}{zones.map((zone) => <div key={zone.zone}><div className="mb-1.5 flex items-center justify-between text-[11px]"><span className="text-slate-600">{zone.zone} <span className="font-mono text-[10px] text-slate-500">{zone.fails}/{zone.total}</span></span><span className={(zone.fail_rate ?? 0) > 20 ? 'font-mono text-red-600' : 'font-mono text-slate-500'}>{formatPercent(zone.total ? zone.fail_rate : null)}</span></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${(zone.fail_rate ?? 0) > 20 ? 'bg-red-500' : 'bg-cyan/70'}`} style={{ width: `${zone.fail_rate ?? 0}%` }} /></div></div>)}</div><div className="mt-5 border-t border-line pt-4 text-[10px] leading-4 text-slate-500">Zone boundaries are inferred from active die radial distance. This signal is diagnostic, not an AI classification.</div></div>
}

function WaferRow({ wafer, selected, onSelect }: { wafer: Wafer; selected: boolean; onSelect: () => void }) {
  const pattern = wafer.patterns[0]
  return <tr onClick={onSelect} className={`cursor-pointer border-b border-line/70 text-xs transition hover:bg-slate-50 ${selected ? 'bg-blue-50/60' : ''}`}><td className="py-3.5 pl-1"><div className="flex items-center gap-2.5"><span className={`h-1.5 w-1.5 rounded-full ${selected ? 'bg-signal shadow-[0_0_8px_#2563eb]' : 'bg-slate-400'}`} /><span className={selected ? 'font-mono text-signal' : 'font-mono text-slate-700'}>{wafer.wafer_id}</span></div></td><td className="py-3.5 font-mono text-emerald-700">{wafer.kpis.total_die ? formatPercent(wafer.kpis.yield) : '—'}</td><td className="py-3.5 font-mono text-slate-700">{wafer.kpis.fail_die}</td><td className="py-3.5 text-slate-500">{pattern?.name || '—'}</td><td className="py-3.5 pr-1 text-right"><button className="font-semibold text-signal" aria-label={`Open ${wafer.wafer_id}`}>{selected ? 'Selected' : 'Open'}</button></td></tr>
}

export default App

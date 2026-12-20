import { useEffect, useRef, useState } from 'react'
import { authHeaders } from './api'
import { ArrowUp, Bot, LoaderCircle, RefreshCw } from 'lucide-react'
import type { Analysis } from './types'
import { InvestigationReport } from './InvestigationReport'
import { LotScope, type WaferSelection } from './LotScope'
import type { Report } from './report'

const examples = [
  '수율이 가장 낮은 웨이퍼를 찾아줘.',
  '이 웨이퍼에서 가장 많이 발생한 불량 Bin을 분석해 줘.',
  '웨이퍼의 불량 패턴을 분석해 줘.',
  '여러 웨이퍼에서 반복적으로 불량이 발생한 위치를 찾아줘.',
  '수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘.',
]

type Step = { name: string; scope: string; wafer_ids: string[]; highlight: string; data: unknown }
type Turn = { question: string; wafer: string; ids?: string[]; report?: Report; error?: string; steps?: Step[] }
type Props = { code: string; unlock: (code: string) => Promise<void>; loading: boolean; analysis: Analysis; selection: WaferSelection; wafer: string; api: string; active: boolean; open: (id: string) => void }

export function YieldAgent({ analysis, selection, wafer, api, active, open, code, unlock, loading }: Props) {
  const agent = analysis.agent
  const [entry, setEntry] = useState('')
  const [accessError, setAccessError] = useState('')
  const [expired, setExpired] = useState(false)
  const [text, setText] = useState('')
  const [history, setHistory] = useState<Turn[]>([])
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState('')
  const controller = useRef<AbortController | null>(null)
  const log = useRef<HTMLDivElement>(null)
  useEffect(() => () => { controller.current?.abort(); controller.current = null }, [])
  useEffect(() => {
    if (!log.current) return
    const report = log.current.querySelector('article:last-child [data-report]')
    log.current.scrollTop = report
      ? report.getBoundingClientRect().top - log.current.getBoundingClientRect().top + log.current.scrollTop
      : log.current.scrollHeight
  }, [history, active])
  if (!active) return null

  const locked = !agent?.session_id || expired || loading
  async function authenticate() {
    if (busy || loading) return
    const value = entry.trim()
    if (!/^[A-Za-z0-9_-]{32,128}$/.test(value) || value.startsWith('sk-')) {
      setAccessError('개인 시연 코드를 확인하세요. API 키는 입력하지 마세요.')
      return
    }
    setProgress('시연 연결 중…')
    setBusy(true)
    setAccessError('')
    try {
      await unlock(value)
      setEntry('')
      setExpired(false)
      setHistory([])
    } catch (err) {
      setAccessError(err instanceof Error ? err.message : '시연 코드 확인에 실패했습니다.')
    } finally {
      setBusy(false)
    }
  }

  function send() {
    const ids = selection.selected.length === analysis.wafers.length ? undefined : selection.selected.map(w => w.wafer_id)
    void ask(text, wafer, ids)
  }
  async function ask(question: string, target: string, ids?: string[]) {
    if (busy || locked || !question.trim() || !agent?.session_id || ids?.length === 0) return
    const request = new AbortController()
    controller.current = request
    const timer = setTimeout(() => request.abort(), agent.provider === 'local' ? 330000 : 150000)
    const turn = { question: question.trim(), wafer: target, ids }
    setText('')
    setProgress('AI 응답 대기 중…')
    setBusy(true)
    setHistory(prev => [...prev.slice(-11), turn])
    const update = (data: Partial<Turn>) => {
      if (controller.current === request) setHistory(prev => [...prev.slice(0, -1), { ...prev[prev.length - 1], ...data }])
    }
    try {
      const response = await fetch(api + '/api/agent/investigate?stream=true&progress=true', {
        method: 'POST', redirect: 'error', signal: request.signal,
        headers: { 'Content-Type': 'application/json', ...authHeaders(code) },
        body: JSON.stringify({ question: turn.question, wafer_id: target, wafer_ids: ids, session_id: agent.session_id }),
      })
      if (!response.ok) {
        if (response.status === 410 || response.status === 401) setExpired(true)
        const payload = await response.json().catch(() => null)
        const message = response.status >= 500 ? '분석 서버 연결 및 실행 상태를 확인하고 다시 시도하세요.' : '질문 또는 대상 웨이퍼를 확인하세요.'
        update({ error: typeof payload?.detail === 'string' ? payload.detail : message })
        return
      }
      const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
      let buffer = ''
      const steps: Step[] = []
      while (true) {
        const { value, done } = await reader.read()
        if (done) throw new Error('incomplete')
        const lines = (buffer + value).split('\n')
        buffer = lines.pop()!
        for (const line of lines) {
          if (!line.trim()) continue
          const event = JSON.parse(line)
          if (controller.current !== request) return
          if (event.progress) {
            if (event.progress === 'running') setProgress(`${event.number}. ${event.tool} 실행 중…`)
            if (event.progress === 'followup') setProgress('추가 분석 검토 중 · AI 응답 대기 중…')
            if (event.progress === 'reporting') setProgress('조사 보고서 작성 및 근거 검증 중…')
            continue
          }
          if (event.error) return update({ error: event.error })
          if (event.report) return update({ report: event.report })
          if (!event.step?.name) throw new Error('invalid step')
          steps.push(event.step)
          setProgress(`${steps.length}. ${event.step.name} 실행 완료`)
          update({ steps: [...steps] })
        }
      }
    } catch {
      update({ error: request.signal.aborted ? '조사 응답 시간이 초과되었습니다. 다시 시도하세요.' : '분석 서버 연결이 끊겼습니다. 연결 후 다시 시도하세요.' })
    } finally {
      clearTimeout(timer)
      if (controller.current === request) setBusy(false)
    }
  }

  return <section id="agent" className="panel mt-5 min-w-0 p-5 text-sm text-slate-700 md:p-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex min-w-0 items-center gap-3">
        <span className="rounded-xl bg-blue-50 p-2.5 text-signal"><Bot size={21} /></span>
        <div className="min-w-0"><h2 className="text-lg font-semibold text-slate-900">AI Yield Agent</h2>
          <p className="text-xs text-slate-500">{analysis.source} · 현재 {wafer} · 전체 {analysis.wafers.length}장</p>
        </div>
      </div>
      <span className="badge badge-neutral">{agent?.enabled ? agent.provider + ' · ' + agent.model : 'AI 미설정'}</span>
    </div>
    <div className="mt-3 text-xs text-slate-600">
      수율 순위·중첩 범위 · {selection.selected.length} / {analysis.wafers.length}장 · Stacked Wafer Map과 공유
      <LotScope selection={selection} />
      {!selection.selected.length ? <p role="status" className="text-amber-800">Stacked Wafer Map에서 분석할 웨이퍼를 선택하세요.</p>
        : !selection.ids.has(wafer) && <p className="text-amber-800">현재 웨이퍼 {wafer}는 선택 범위 밖입니다. 단일 분석은 상단의 현재 웨이퍼를 사용합니다.</p>}
    </div>
    {agent?.enabled && agent.access_required && (!agent.session_id || expired) &&
      <form className="mt-4 space-y-2 text-xs" onSubmit={event => { event.preventDefault(); void authenticate() }}>
        <label className="block" htmlFor="agent-code">개인 시연 코드 · OpenAI API 키는 입력하지 마세요.</label>
        <div className="flex flex-wrap gap-2">
          <input id="agent-code" type="password" autoComplete="off" maxLength={128} value={entry}
            className="min-w-0 rounded-lg border border-line px-3 py-2" onChange={e => setEntry(e.target.value)} />
          <button className="button-secondary" disabled={loading || busy || !entry.trim()}>시연 연결</button>
        </div>
        <p>연결 시 현재 파일 또는 예제를 분석 서버에 다시 불러옵니다. 공용 PC에서는 사용 후 새로고침하세요.</p>
        {accessError && <p role="alert" className="text-red-700">{accessError}</p>}
      </form>}
    {!agent?.enabled && <p role="status" className="demo-banner mt-4">{agent
      ? 'AI 미설정 · 서버의 모델과 접근 설정을 확인한 뒤 데이터를 다시 불러오세요.'
      : 'AI 세션을 사용할 수 없습니다. 백엔드 연결 후 데이터를 다시 불러오세요.'}</p>}
    <div ref={log} role="log" aria-label="조사 대화" className="my-4 max-h-[52vh] space-y-5 overflow-y-auto">
      {!history.length && <div className="rounded-xl border border-line bg-slate-50 p-4">
        <p className="mb-3 font-semibold">어떤 수율 이상을 조사할까요?</p>
        <div className="flex flex-wrap gap-2">{examples.map((q, i) =>
          <button key={q} className="button-secondary text-left" disabled={busy} onClick={() => setText(q)}>
            {i === 4 ? '최저 수율 웨이퍼 종합 조사' : q}
          </button>)}</div>
      </div>}
      {history.map((turn, i) => <article key={i} className="space-y-3">
        <div className="ml-auto w-fit max-w-[90%] rounded-xl bg-blue-50 px-4 py-3 text-blue-950">
          <div className="mb-1 text-xs text-blue-700">질문 · {turn.wafer}</div>{turn.question}
        </div>
        {turn.error && <div role="alert" className="flex flex-wrap items-center gap-3 text-red-700">
          {turn.error}<button disabled={busy || locked} className="button-secondary" onClick={() => ask(turn.question, turn.wafer, turn.ids)}>
            <RefreshCw size={13} />다시 시도</button></div>}
        {turn.steps?.map((step, index) => <details className="rounded-lg border border-line bg-slate-50 p-3 text-xs" key={index}>
          <summary className="cursor-pointer text-slate-700"><span className="mr-2 text-emerald-700">완료</span>
            {index+1}. {step.name} · {step.scope} · {step.highlight}</summary>
          <pre className="mt-2 max-h-60 overflow-auto">{JSON.stringify(step.data, null, 2)}</pre>
        </details>)}
        {turn.report && <InvestigationReport key={turn.question + turn.wafer} report={turn.report} ids={turn.steps?.flatMap(s => s.wafer_ids) ?? []} open={open}/>}
      </article>)}
    </div>
    {busy && <p role="status" className="mb-3 flex items-center gap-2 text-xs text-signal"><LoaderCircle className="animate-spin" size={15}/>{progress}</p>}
    <form className="flex items-end gap-2 rounded-xl border border-line p-2 focus-within:border-blue-500"
      onSubmit={e => { e.preventDefault(); send() }}>
      <textarea rows={2} aria-label="조사 질문" maxLength={1200} className="min-w-0 flex-1 resize-none p-2 text-sm focus:outline-none"
        placeholder="현재 웨이퍼 또는 선택 범위에 대해 질문하세요" value={text} onChange={e => setText(e.target.value)}
        onKeyDown={e => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            send()
          }
        }} />
      <button aria-label="질문 전송" className="button-primary disabled:opacity-40" disabled={busy || locked || !text.trim() || !selection.selected.length}><ArrowUp size={17} /></button>
    </form>
    <p className="mt-2 text-xs text-slate-500">질문마다 새 조사를 시작합니다. {agent?.provider === 'openai' && '질문 시 질문 내용, 웨이퍼 ID와 분석 요약이 OpenAI에 전송됩니다. 외부 전송이 허용된 데이터만 사용하세요.'}</p>
  </section>
}

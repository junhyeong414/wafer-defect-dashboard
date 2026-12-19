import { Check, Copy, Download, Map } from 'lucide-react'
import { useRef, useState } from 'react'
import { markdown } from './report'
import type { Report } from './report'

export function InvestigationReport({ report, ids, open }: { report: Report; ids: string[]; open: (id: string) => void }) {
  const [copy, setCopy] = useState<'idle' | 'done' | 'manual'>('idle')
  const selection = useRef<HTMLTextAreaElement>(null)
  async function copyReport() {
    try {
      await navigator.clipboard.writeText(markdown(report))
      setCopy('done')
    } catch {
      setCopy('manual')
      requestAnimationFrame(() => {
        selection.current?.focus()
        selection.current?.select()
      })
    }
  }
  function save() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([markdown(report)], { type: 'text/markdown;charset=utf-8' }))
    link.download = 'waferiq-investigation.md'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }

  return <div data-report className="space-y-4 rounded-xl border border-line p-4 text-xs leading-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="eyebrow">AI Yield Agent · 조사 완료</div>
      <div className="flex flex-wrap items-center gap-2">
        <button className="button-secondary" onClick={copyReport}>{copy === 'done' ? <Check size={13}/> : <Copy size={13}/>}보고서 복사</button>
        <button className="button-secondary" onClick={save}><Download size={13}/>Markdown 저장</button>
      </div>
      {copy === 'done' && <span role="status">복사 완료</span>}
      {copy === 'manual' && <div className="w-full">
        <p role="status">자동 복사가 차단되었습니다. 선택된 보고서를 Ctrl+C 또는 ⌘C로 복사하세요.</p>
        <textarea ref={selection} readOnly aria-label="보고서 전체 Markdown" rows={4}
          className="field w-full font-mono" value={markdown(report)} onFocus={e => e.currentTarget.select()} />
      </div>}
    </div>
    <div className="rounded-lg bg-blue-50 p-3 text-blue-950">
      <h3 className="mb-1 text-sm font-semibold">Investigation Summary</h3>
      {report.summary.map((line, i) => <p key={i}>{line}</p>)}
      <div className="mt-2 flex flex-wrap gap-2">
        {Array.from(new Set([...(report.target ? [report.target] : []), ...ids])).map(id =>
          <button key={id} className="button-secondary" onClick={() => open(id)}><Map size={13}/>{id} 지도</button>)}
      </div>
    </div>
    <div>
      <h3 className="mb-1 text-sm font-semibold text-slate-900">Key Findings · AI가 정렬한 관찰 결과</h3>
      {report.findings.map(line => <p key={line}>{line}</p>)}
    </div>
    <div>
      <h3 className="text-sm font-semibold text-slate-900">Evidence · 계산 근거</h3>
      <p className="mb-1 text-slate-500">{report.source}</p>
      {report.evidence.map(item => <details key={item.reference} className="border-t border-line py-2">
        <summary className="cursor-pointer font-medium text-signal">[{item.reference}] {item.tool} · {item.scope}</summary>
        {item.lines.map((line, i) => <p key={i} className="pl-3 font-mono">{line}</p>)}
      </details>)}
    </div>
    <div className="rounded-lg bg-amber-50 p-3 text-amber-950">
      <h3 className="font-semibold">Possible Causes / Hypotheses · 미확인 가설</h3>
      <p>{report.hypotheses.join(' · ')}</p><p className="mt-1">{report.limits}</p>
    </div>
    <div>
      <h3 className="text-sm font-semibold text-slate-900">Recommended Engineering Checks · AI 제안</h3>
      <ol className="ml-5 list-decimal">{report.checks.map(line => <li key={line}>{line}</li>)}</ol>
    </div>
  </div>
}

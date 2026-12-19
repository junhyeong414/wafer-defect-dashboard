export type Report = {
  target: string | null
  source: string
  summary: string[]
  findings: string[]
  evidence: { reference: number; tool: string; scope: string; lines: string[] }[]
  hypotheses: string[]
  limits: string
  checks: string[]
}

// A missing measurement is an empty field. Keep a measured zero numeric.
export function csvCell(value: string | number | null) {
  const text = String(value ?? '')
  const literal = typeof value === 'string' && /^\s*[=+@-]/.test(text) ? "'" + text : text
  return '"' + literal.replace(/"/g, '""') + '"'
}

// Uploaded names and identifiers are untrusted, even in exported Markdown.
const plain = (s: string) => s.replace(/[\r\n]/g, ' ').replace(/[\\<>\[\]*_`!#|]/g, '\\$&')
const list = (items: string[]) => items.map(s => '- ' + plain(s)).join('\n')

export function markdown(r: Report) {
  return ['# WaferIQ · Yield Investigation', '## Investigation Summary', list(r.summary),
    '## Key Findings', list(r.findings), '## Evidence', plain(r.source),
    ...r.evidence.map(e => '### ' + e.reference + '. ' + plain(e.tool) + ' · ' + plain(e.scope) + '\n\n' + list(e.lines)),
    '## Possible Causes / Hypotheses · 미확인 가설', list(r.hypotheses), plain(r.limits),
    '## Recommended Engineering Checks', list(r.checks)].join('\n\n') + '\n'
}

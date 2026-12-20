export type DieStatus = 'PASS' | 'FAIL' | 'INACTIVE'

export type Die = {
  x: number
  y: number
  status: DieStatus
  bin: number | null
}

export type Kpis = {
  total_die: number
  pass_die: number
  fail_die: number
  inactive_die: number
  yield: number | null
  fail_rate: number | null
}

export type Pattern = {
  name: string
  score: number
  evidence: string
  source: string
}

export type Zone = {
  zone: string
  total: number
  fails: number
  fail_rate: number | null
}

export type Wafer = {
  wafer_id: string
  lot_id?: string | null
  kpis: Kpis
  dies: Die[]
  patterns: Pattern[]
  zones: Zone[]
  status_counts: { status: string; count: number }[]
}

export type Analysis = Wafer & {
  agent?: { provider: 'openai' | 'local'; model: string | null; enabled: boolean; access_required?: boolean; session_id: string | null }
  source: string
  current_wafer_id: string
  wafers: Wafer[]
  schema: { field: string; type: string; required: string; description: string }[]
  pattern_engine: { name: string; status: string; ai_status: string; ai_ready: boolean }
}

import { useMemo, useState } from 'react'
import { lotScope } from './analytics'
import type { Wafer } from './types'

// The dashboard and agent share the same ordered subset, reset on each successful upload.
export function useWaferSelection(wafers: Wafer[]) {
  const [ids, setIds] = useState<Set<string> | null>(null)
  return useMemo(() => {
    const selected = ids ? wafers.filter(w => ids.has(w.wafer_id)) : wafers
    return { ids: ids ?? new Set(wafers.map(w => w.wafer_id)), setIds, selected, wafers }
  }, [ids, wafers])
}

export type WaferSelection = ReturnType<typeof useWaferSelection>

export function LotScope({ selection }: { selection: WaferSelection }) {
  const { selected, wafers, setIds } = selection
  const options = useMemo(() => lotScope(wafers).lots.filter(l => l.lot_id !== null), [wafers])
  const { lots, mixedLots, unknownLotCount } = useMemo(() => lotScope(selected), [selected])
  const match = options.findIndex(l => lots.length === 1 && l.lot_id === lots[0].lot_id && l.count === selected.length)
  const value = selected.length === wafers.length ? 'all' : match >= 0 ? String(match) : 'custom'
  return <div className="mt-2 flex flex-wrap items-center gap-2 text-xs leading-5">
    {options.length > 0 && <label>Lot <select className="field max-w-48" aria-label="Lot 범위" value={value}
      onChange={e => {
        const index = e.target.value
        if (index === 'all') setIds(null)
        else setIds(new Set(wafers.filter(w => w.lot_id === options[Number(index)].lot_id).map(w => w.wafer_id)))
      }}>
      <option value="all">전체 Lot</option>
      {value === 'custom' && <option disabled value="custom">직접 선택</option>}
      {options.map((l, i) => <option key={l.lot_id} value={i}>{l.lot_id} · {l.count}장</option>)}
    </select></label>}
    {lots.length > 0 && <span className="max-h-20 overflow-auto break-all">Lot 구성 · {lots.map(l =>
      (l.lot_id ?? '정보 없음') + ' ' + l.count + '장').join(', ')}</span>}
    {mixedLots && <strong className="text-amber-800">Lot 혼합 · 반복 좌표로 공정 원인을 추론할 수 없습니다.</strong>}
    {unknownLotCount > 0 && <span className="text-amber-800">Lot 미상 {unknownLotCount}장 · 동일 Lot 여부 확인 불가</span>}
  </div>
}

// Totals for the Next rebalance page, the same rules as pages.py rebalance().
import type { Preview, PreviewRow } from '../types.ts'

const CASH = 'USD' // the name of the cash row in the preview file

/** The planned action in lower case: "enter", "hold" or "exit". */
export const actionOf = (r: PreviewRow) => (r.action ?? '').toLowerCase()

export function previewSummary(preview: Preview) {
  const rows = preview.rows.filter((r) => r.coin !== CASH)
  const add = (list: PreviewRow[], key: 'currentWeight' | 'targetWeight' | 'tradeUsd' | 'estFeeUsd') =>
    list.reduce((total, r) => total + (r[key] ?? 0), 0)
  const cashWeight = add(preview.rows.filter((r) => r.coin === CASH), 'currentWeight')
  const buys = rows.filter((r) => (r.tradeUsd ?? 0) > 0)
  const bought = add(buys, 'tradeUsd')
  const fees = add(rows, 'estFeeUsd')
  const having = (action: string) => rows.filter((r) => actionOf(r) === action).length
  // leaving coins go last; within each group the largest target comes first
  const leaving = (r: PreviewRow) => (actionOf(r) === 'exit' ? 1 : 0)
  const coins = [...rows].sort((a, b) => leaving(a) - leaving(b) || (b.targetWeight ?? 0) - (a.targetWeight ?? 0))
  return {
    coins,
    cashWeight,
    cashUsd: preview.startValue === null ? null : cashWeight * preview.startValue,
    buys: buys.length,
    sells: rows.filter((r) => (r.tradeUsd ?? 0) < 0).length,
    bought,
    fees,
    feeShare: bought ? fees / bought : null, // no buys: nothing to divide by
    net: add(rows, 'tradeUsd'),
    sumCurrent: add(rows, 'currentWeight'),
    sumTarget: add(rows, 'targetWeight'),
    entering: having('enter'),
    staying: having('hold'),
    leaving: having('exit'),
  }
}

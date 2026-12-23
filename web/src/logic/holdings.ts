// Totals and sorting for the Holdings page, the same rules as pages.py holdings().
import type { HoldingRow } from '../types.ts'

export const SORTS = ['Current weight', 'Target weight', 'Drift', 'Coin'] as const
export type Sort = (typeof SORTS)[number]

// Adds up one column, counting a missing value as nothing
const sum = (rows: HoldingRow[], key: 'valueUsd' | 'weight' | 'targetWeight') =>
  rows.reduce((total, r) => total + (r[key] ?? 0), 0)

/** True when a coin has drifted from its target by more than the threshold, in either direction. */
export const isOver = (r: HoldingRow, threshold: number) => Math.abs(r.driftPp ?? 0) > threshold

export function holdingsSummary(rows: HoldingRow[], threshold: number) {
  const coins = rows.filter((r) => !r.isCash)
  const cash = rows.filter((r) => r.isCash)
  const total = sum(rows, 'valueUsd')
  const cashUsd = sum(cash, 'valueUsd')
  // the first coin with the largest drift, whatever its direction
  const largest = coins.reduce<HoldingRow | null>(
    (best, r) => (best === null || Math.abs(r.driftPp ?? 0) > Math.abs(best.driftPp ?? 0) ? r : best), null)
  return {
    coins,
    total,
    cashUsd,
    cashShare: total ? cashUsd / total : 0,
    cashWeight: sum(cash, 'weight'),
    cashTarget: sum(cash, 'targetWeight'),
    sumWeight: sum(rows, 'weight'),
    sumTarget: sum(rows, 'targetWeight'),
    largest,
    over: coins.filter((r) => isOver(r, threshold)).length,
  }
}

/** A sorted copy: weights and drift from large to small, coins from A to Z. */
export function sortHoldings(rows: HoldingRow[], by: Sort): HoldingRow[] {
  if (by === 'Coin') return [...rows].sort((a, b) => (a.coin < b.coin ? -1 : a.coin > b.coin ? 1 : 0))
  const key = ({ 'Current weight': 'weight', 'Target weight': 'targetWeight', Drift: 'driftPp' } as const)[by]
  // -Number.MAX_VALUE puts missing values last
  const value = (r: HoldingRow) => r[key] ?? -Number.MAX_VALUE
  return [...rows].sort((a, b) => value(b) - value(a))
}

// Order counts and fees, the same rules as pages.py trade_log() and data.fees_paid.
import type { Trade } from '../types.ts'

export function orderStats(trades: Trade[]) {
  const count = trades.length
  const skipped = trades.filter((t) => t.skipped).length
  return {
    count,
    skipped,
    filled: count - skipped,
    fillRate: count ? (count - skipped) / count : null, // no orders: nothing to divide by
    fees: trades.reduce((total, t) => total + (t.executed ? (t.fee ?? 0) : 0), 0),
  }
}

/** Every order on the newest date, in file order, or null when there are no orders. */
export function lastRebalance(trades: Trade[] | null): { date: string; orders: Trade[] } | null {
  if (!trades || trades.length === 0) return null
  const date = trades.reduce((newest, t) => (t.date > newest ? t.date : newest), '')
  return { date, orders: trades.filter((t) => t.date === date) }
}

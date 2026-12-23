// The Trade log filters, the same rules as data.filter_trades.
import type { Trade } from '../types.ts'

export interface TradeFilter {
  from: string // "YYYY-MM-DD", or "" for no lower limit
  to: string // "YYYY-MM-DD", or "" for no upper limit
  coins: string[] // empty = all coins
  status: 'All' | 'Filled' | 'Skipped'
}

/** The trades that match every filter, in their original order. Dates are inclusive. */
export function filterTrades(trades: Trade[], f: TradeFilter): Trade[] {
  return trades.filter(
    (t) =>
      (!f.from || t.date >= f.from) &&
      (!f.to || t.date <= f.to) &&
      (f.coins.length === 0 || f.coins.includes(t.coin)) &&
      // "Filled" means "not skipped", so paper orders marked "intended" count too
      (f.status === 'All' || t.skipped === (f.status === 'Skipped')),
  )
}

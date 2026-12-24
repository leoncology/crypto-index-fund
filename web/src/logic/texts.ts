// Sentences that depend on the mode and the data, worded as in dashboard/pages.py.
import { money } from '../format.ts'
import type { DashboardData, MonthlyYear } from '../types.ts'
import { nextRebalance } from './dates.ts'
import type { Page } from './routes.ts'

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
  'November', 'December']

/** The day before a "YYYY-MM-DD" date. */
export function dayBefore(iso: string): string {
  return new Date(Date.parse(iso) - 24 * 3600 * 1000).toISOString().slice(0, 10) // a date alone is read as UTC
}

/** The line above the footer: how far the shown data reaches. */
export function disclosure(data: DashboardData, page: Page): string {
  if (page === 'next-rebalance') {
    if (!data.preview) return 'No preview yet'
    // the hosted build has a preview table but no date for it
    return data.preview.date ? `Scores as of ${dayBefore(data.preview.date)}` : 'Date not recorded'
  }
  if (data.mode === 'LIVE') return 'No live data'
  if (data.mode === 'PAPER') return data.dataTo ? `Paper data to ${data.dataTo}` : 'No paper month logged yet'
  return data.dataTo ? `Backtest data to ${data.dataTo}` : 'No backtest data'
}

// "YYYY-MM-DD" text sorts like a date, so "<" means "earlier than today (UTC)"
const isPast = (date: string, now: Date) => date < now.toISOString().slice(0, 10)

/** The line under the preview's date; says when that date has already gone by. */
export function previewPeriod(date: string | null, now: Date): string {
  const plain = 'Rebalance date · preview'
  return date !== null && isPast(date, now) ? `${plain} from a past rebalance date` : plain
}

/** The note under the planned trades table. */
export function cashNote(cashWeight: number, startValue: number | null): string {
  // Below 99.9% cash the paper portfolio already holds coins
  if (cashWeight < 0.999)
    return 'Current weight is the paper portfolio before the rebalance. Estimated fee = taker fee on the trade.'
  return `From paper\\run_rebalance.py. Current weight is 0% because the paper portfolio starts from ${money(startValue)} cash. Estimated fee = taker fee on the planned trade.`
}

/** What to do when a section is empty. */
export function noDataText(data: DashboardData, now: Date): string {
  if (data.mode !== 'PAPER')
    return 'Press Refresh data in the local Streamlit dashboard to pull prices for the first time.'
  const next = nextRebalance(now, data.config.rebalanceDay)
  if (data.values?.length) return `The chart needs two logged paper months (next rebalance ${next}).`
  return `No paper month has been logged yet. Logging one runs paper\\run_rebalance.py --log (next rebalance ${next}).`
}

/** What to say where a list of orders is empty. */
export function noTradesText(data: DashboardData, now: Date): string {
  return `Orders appear here after the first rebalance. Next rebalance: ${nextRebalance(now, data.config.rebalanceDay)}.`
}

/** Explains the gaps at both ends of the monthly returns grid. */
export function monthlyNote(monthly: MonthlyYear[]): string {
  if (monthly.length === 0) return ''
  const first = monthly[0]
  const last = monthly[monthly.length - 1]
  const start = first.months.findIndex((m) => m !== null)
  // position of the last month that has a value (-1 when there is none)
  const end = last.months.reduce<number>((found, m, i) => (m !== null ? i : found), -1)
  if (start < 0 || end < 0) return ''
  return `${first.year} starts in ${MONTHS[start]}; ${last.year} ends in ${MONTHS[end]}.`
}

/** The last data pull as "2026-12-01 18:02 UTC", or "Never". */
export function refreshText(lastRefresh: string | null): string {
  if (lastRefresh === null) return 'Never'
  return `${new Date(lastRefresh).toISOString().slice(0, 16).replace('T', ' ')} UTC`
}

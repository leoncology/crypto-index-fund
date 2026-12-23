// Date rules copied from the Python dashboard. Everything works in UTC, like the Python code, so a
// visitor's time zone never changes a date.
import type { Status } from '../types.ts'

// "YYYY-MM-DD" for a year, a month counted from 0 and a day. A month of 12 or -1 rolls the year over.
const isoDay = (year: number, month: number, day: number) =>
  new Date(Date.UTC(year, month, day)).toISOString().slice(0, 10)

/** The date `months` months before `iso`. A day the earlier month lacks becomes its last day,
 *  as pandas.DateOffset does (31 August minus 6 months is 28 February). */
export function monthsBefore(iso: string, months: number): string {
  const [year, month, day] = iso.split('-').map(Number)
  const target = month - 1 - months // month counted from 0; may be negative
  // day 0 of the following month means "the last day of the target month"
  const lastDay = new Date(Date.UTC(year, target + 1, 0)).getUTCDate()
  return isoDay(year, target, Math.min(day, lastDay))
}

/** The next rebalance day: `day` of this month if still ahead, otherwise of next month. */
export function nextRebalance(today: Date, day: number): string {
  const month = today.getUTCMonth() + (day > today.getUTCDate() ? 0 : 1)
  return isoDay(today.getUTCFullYear(), month, day)
}

/** API requests used this month. The exported count is 0 again once a new month starts. */
export function budgetUsed(status: Status, now: Date): number {
  return status.budgetMonth === now.toISOString().slice(0, 7) ? status.budgetUsed : 0
}

/** True when the last refresh is older than `hours`. No refresh at all shows "Never", not stale. */
export function isStale(lastRefresh: string | null, now: Date, hours: number): boolean {
  if (lastRefresh === null) return false
  return now.getTime() - Date.parse(lastRefresh) > hours * 3600 * 1000 // times are in milliseconds
}

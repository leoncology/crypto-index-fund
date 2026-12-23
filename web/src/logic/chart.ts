// Picks the rows and labels for the value chart. No drawing happens here.
import type { Mode, ValueRow, ValueTuple } from '../types.ts'
import { monthsBefore } from './dates.ts'

export type Range = '6M' | 'YTD' | '1Y' | '3Y' | 'All'

// How many months back each fixed-length range reaches
const MONTHS = { '6M': 6, '1Y': 12, '3Y': 36 }
const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** The file's [date, portfolio, btc, sp500] rows as named rows. No data gives an empty list. */
export function toValueRows(values: ValueTuple[] | null): ValueRow[] {
  return (values ?? []).map(([date, portfolio, btc, sp500]) => ({ date, portfolio, btc, sp500 }))
}

/** The month-end rows a range shows (rows are oldest first). */
export function windowRows(values: ValueRow[], range: Range): ValueRow[] {
  if (values.length === 0 || range === 'All') return values
  const last = values[values.length - 1].date
  if (range === 'YTD') {
    // start at the row just before the first row of the last row's year (normally 31 December)
    const firstOfYear = values.findIndex((r) => r.date.slice(0, 4) === last.slice(0, 4))
    return values.slice(Math.max(0, firstOfYear - 1))
  }
  // same rule as data.window: keep rows on or after "last date minus N months"
  const first = monthsBefore(last, MONTHS[range])
  return values.filter((r) => r.date >= first) // ISO dates compare correctly as text
}

/** The dollar value the change over the shown rows is measured from. `firstDate` is the date of the
 *  first logged row of all the data. 0 when there are no rows. */
export function chartBase(rows: ValueRow[], firstDate: string | undefined, mode: Mode, paperStartCash: number): number {
  // Paper: a window that reaches back to the first logged month covers the whole history, so it is
  // measured from the starting cash, like Total return (no data at all also gives the starting cash)
  if (mode === 'PAPER' && rows[0]?.date === firstDate) return paperStartCash
  return rows[0]?.portfolio ?? 0
}

/** The portfolio in real dollars, with each benchmark scaled so that its first point equals `base`. */
export function series(rows: ValueRow[], base: number) {
  // one benchmark value on the chart's scale, or null when it cannot be worked out
  const scale = (x: number | null, first: number | null) =>
    x === null || !first ? null : base * (x / first) // !first also rejects 0, which cannot be divided by
  return rows.map((r) => ({
    date: r.date,
    portfolio: r.portfolio,
    btc: scale(r.btc, rows[0].btc),
    sp500: scale(r.sp500, rows[0].sp500),
  }))
}

/** Date labels under the chart: `i` is the point's position, as in the approved mockup. */
export function xTicks(dates: string[]): { i: number; label: string }[] {
  const long = dates.length > 30 // long ranges show one label per year (at January)
  const step = Math.max(1, Math.ceil(dates.length / 7)) // short ranges: about seven month labels
  return dates
    .map((date, i) => ({ date, i }))
    // the last point gets no label, so the text does not run off the right edge
    .filter(({ date, i }) => i < dates.length - 1 && (long ? date.slice(5, 7) === '01' : i % step === 0))
    .map(({ date, i }) => ({ i, label: long ? date.slice(0, 4) : MONTH_NAMES[Number(date.slice(5, 7)) - 1] }))
}

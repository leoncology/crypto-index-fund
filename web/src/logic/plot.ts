// Turns the chart's rows into headline figures and drawing positions. No drawing happens here.
import type { DashboardData } from '../types.ts'
import { money } from '../format.ts'
import { chartBase, toValueRows, windowRows, type Range, type series } from './chart.ts'

export type Scale = 'Linear' | 'Log'

// What the big headline above the chart shows
export interface ChartPoint {
  value: number | null
  change: number | null // dollars since the start of the range
  changePct: number | null // the same as a fraction
  period: string
}

type ChartData = Pick<DashboardData, 'mode' | 'values' | 'config'>

// The chart is drawn in a 1000 x 360 box that the browser stretches to the real width
export const WIDTH = 1000
export const HEIGHT = 360

const PERIODS = { '6M': 'Past 6 months', YTD: 'Year to date', '1Y': 'Past year', '3Y': 'Past 3 years' }

/** The rows a range shows and the dollar value its change is measured from. */
export function chartRange(data: ChartData, range: Range) {
  const all = toValueRows(data.values)
  const rows = windowRows(all, range)
  return { rows, base: chartBase(rows, all[0]?.date, data.mode, data.config.paperStartCash) }
}

/** Headline figures for the hovered point, or for the newest point when `hover` is null. */
export function chartPoint(data: ChartData, range: Range, hover: number | null): ChartPoint {
  const { rows, base } = chartRange(data, range)
  if (rows.length === 0) return { value: null, change: null, changePct: null, period: 'No data yet' }
  const hovered = hover === null ? undefined : rows[hover]
  const value = (hovered ?? rows[rows.length - 1]).portfolio
  const since = data.mode === 'BACKTEST' ? data.config.backtestStart : 'the first logged month'
  return {
    value,
    change: value - base,
    changePct: base ? value / base - 1 : null, // same formula as Total return; null avoids dividing by 0
    period: hovered?.date ?? (range === 'All' ? `Since ${since}` : PERIODS[range]),
  }
}

/** Which point (0 to n - 1) is nearest to a pointer `offset` pixels into a chart `width` pixels wide. */
export function indexAt(offset: number, width: number, n: number): number {
  if (width <= 0) return n - 1
  return Math.min(n - 1, Math.max(0, Math.round((offset / width) * (n - 1))))
}

/** Position functions and price labels for a set of rows. */
export function plot(rows: ReturnType<typeof series>, scale: Scale) {
  const all = rows.flatMap((r) => [r.portfolio, r.btc, r.sp500]).filter((v) => v !== null)
  // a little empty space below the lowest and above the highest value
  const lo = Math.min(...all) * 0.9
  let hi = Math.max(...all) * 1.08
  if (!(hi > lo)) hi = lo + 1 // every value is 0: still leave some height to draw in
  const log = scale === 'Log' && lo > 0 // zero has no logarithm, so such data is drawn linearly
  const t = (v: number) => (log ? Math.log(v) : v)
  const x = (i: number) => (rows.length > 1 ? (i / (rows.length - 1)) * WIDTH : 0)
  const y = (v: number) => HEIGHT - ((t(v) - t(lo)) / (t(hi) - t(lo))) * HEIGHT

  let values: number[] = []
  let decimals = 0
  if (log) {
    // 1, 2, 5, 10, 20, 50 ... for every power of ten in view
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++)
      for (const m of [1, 2, 5]) values.push(Number(`${m}e${e}`)) // text form avoids 0.30000000000000004
    values = values.filter((v) => v > lo && v < hi)
    decimals = Math.max(0, -Math.floor(Math.log10(lo))) // cents for values under $1
  }
  if (values.length < 3) {
    // too few round numbers in view: use even steps, the largest round step that gives three labels
    const power = 10 ** Math.floor(Math.log10((hi - lo) / 4))
    for (const m of [10, 5, 2, 1]) {
      const step = m * power
      decimals = Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) // enough to tell two labels apart
      values = []
      for (let k = Math.ceil(lo / step); k * step < hi; k++) values.push(k * step)
      if (values.length >= 3) break
    }
  }
  return { x, y, ticks: values.map((v) => ({ label: money(v, decimals), y: y(v) })) }
}

import { test } from 'node:test'
import assert from 'node:assert/strict'
import { toValueRows, windowRows, chartBase, series, xTicks } from './chart.ts'
import type { ValueRow } from '../types.ts'

// Month-end rows from 2024-12-31 to 2025-10-31; btc is twice the portfolio
const ENDS = ['2024-12-31', '2025-01-31', '2025-02-28', '2025-03-31', '2025-04-30', '2025-05-31',
  '2025-06-30', '2025-07-31', '2025-08-31', '2025-09-30', '2025-10-31']
const rows = (dates: string[]): ValueRow[] =>
  dates.map((date, i) => ({ date, portfolio: 100 + i, btc: 200 + 2 * i, sp500: 50 + i }))
const v = rows(ENDS)

test('toValueRows names the columns of the file rows', () => {
  assert.deepEqual(toValueRows([['2025-01-31', 101, null, 99]]),
    [{ date: '2025-01-31', portfolio: 101, btc: null, sp500: 99 }])
  assert.deepEqual(toValueRows(null), [])
})

test('windowRows', () => {
  assert.equal(windowRows(v, '6M')[0].date, '2025-04-30')
  assert.equal(windowRows(v, '6M').length, 7)
  assert.equal(windowRows(v, 'YTD')[0].date, '2024-12-31')
  assert.equal(windowRows(v, '1Y').length, v.length)
  assert.equal(windowRows(v, '3Y').length, v.length)
  assert.equal(windowRows(v, 'All').length, v.length)
  assert.deepEqual(windowRows([], 'All'), [])
  assert.deepEqual(windowRows([], '6M'), [])
  assert.deepEqual(windowRows([], 'YTD'), [])
})

test('windowRows clamps to the end of a short month, as pandas does', () => {
  // 6 months before 2025-08-31 is 2025-02-28, not 2025-03-03
  assert.equal(windowRows(rows(['2025-01-31', '2025-02-28', '2025-08-31']), '6M')[0].date, '2025-02-28')
  // 1 year before the leap day is 2023-02-28
  assert.equal(windowRows(rows(['2023-01-31', '2023-02-28', '2024-02-29']), '1Y')[0].date, '2023-02-28')
})

test('windowRows YTD starts at the last row before this year', () => {
  const r = rows(['2024-11-30', '2024-12-31', '2025-12-31'])
  assert.equal(windowRows(r, 'YTD')[0].date, '2024-12-31')
  // no earlier year in the data: start at the first row
  assert.equal(windowRows(rows(['2025-02-28', '2025-03-31']), 'YTD')[0].date, '2025-02-28')
})

test('chartBase', () => {
  const first = v[0].date
  // PAPER: a window that reaches the first logged row is measured from the starting cash, whatever the range
  for (const range of ['1Y', '3Y', 'All'] as const)
    assert.equal(chartBase(windowRows(v, range), first, 'PAPER', 77), 77)
  assert.equal(chartBase(windowRows(v, 'YTD'), first, 'PAPER', 77), 77)
  // a shorter window is measured from its own first row
  assert.equal(chartBase(windowRows(v, '6M'), first, 'PAPER', 77), 104)
  assert.equal(chartBase(windowRows(v, 'All'), first, 'BACKTEST', 77), 100)
  assert.equal(chartBase([], undefined, 'BACKTEST', 100), 0)
  assert.equal(chartBase([], undefined, 'PAPER', 100), 100)
})

test('series keeps the portfolio in dollars and scales the benchmarks', () => {
  const s = series(v.slice(4), 500)
  assert.equal(s[0].portfolio, 104)
  assert.equal(s[0].btc, 500)
  assert.equal(s[0].sp500, 500)
  assert.equal(s[1].btc, 500 * (210 / 208))
  assert.equal(s.length, 7)
})

test('series with missing values', () => {
  const paper = series([{ date: '2026-12-01', portfolio: 71.9, btc: null, sp500: null }], 100)
  assert.deepEqual(paper, [{ date: '2026-12-01', portfolio: 71.9, btc: null, sp500: null }])
  // one point with numbers stays finite
  const one = series(rows(['2025-01-31']), 100)
  assert.deepEqual(one, [{ date: '2025-01-31', portfolio: 100, btc: 100, sp500: 100 }])
  // a gap stays a gap, and a benchmark that cannot be scaled is left out (never NaN or Infinity)
  const gap = series([v[0], { ...v[1], btc: null }], 100)
  assert.equal(gap[1].btc, null)
  const zero = series([{ ...v[0], btc: 0 }, v[1]], 100)
  assert.equal(zero[0].btc, null)
  assert.equal(zero[1].btc, null)
  assert.deepEqual(series([], 100), [])
})

test('xTicks labels months for short ranges', () => {
  // 11 points: every 2nd one, never the last
  assert.deepEqual(xTicks(ENDS), [
    { i: 0, label: 'Dec' }, { i: 2, label: 'Feb' }, { i: 4, label: 'Apr' },
    { i: 6, label: 'Jun' }, { i: 8, label: 'Aug' },
  ])
  assert.deepEqual(xTicks([]), [])
  assert.deepEqual(xTicks(['2025-01-31']), [])
  assert.deepEqual(xTicks(['2025-01-31', '2025-02-28']), [{ i: 0, label: 'Jan' }])
})

test('xTicks labels years when there are more than 30 points', () => {
  // 31 month-ends from January 2023 (the day does not matter here)
  const dates = Array.from({ length: 31 }, (_, i) =>
    `${2023 + Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}-28`)
  assert.deepEqual(xTicks(dates), [{ i: 0, label: '2023' }, { i: 12, label: '2024' }, { i: 24, label: '2025' }])
})

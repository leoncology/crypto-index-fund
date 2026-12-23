import { test } from 'node:test'
import assert from 'node:assert/strict'
import { chartPoint, indexAt, plot } from './plot.ts'
import type { DashboardData, Mode, ValueTuple } from '../types.ts'

// Only the parts of data.json the chart reads
const data = (values: ValueTuple[] | null, mode: Mode = 'BACKTEST') =>
  ({ mode, values, config: { backtestStart: '2020-07-01', paperStartCash: 100 } }) as unknown as DashboardData
const three: ValueTuple[] = [['2024-12-31', 200, 10, 10], ['2025-01-31', 100, 20, 5], ['2025-02-28', 250, 30, 10]]

test('the headline shows the last point, or the hovered one', () => {
  assert.deepEqual(chartPoint(data(three), 'All', null),
    { value: 250, change: 50, changePct: 0.25, period: 'Since 2020-07-01' })
  assert.deepEqual(chartPoint(data(three), 'All', 1),
    { value: 100, change: -100, changePct: -0.5, period: '2025-01-31' })
  assert.equal(chartPoint(data(three), '1Y', 99).value, 250) // a stale position falls back to the last point
})

test('no data and one paper month give no NaN', () => {
  assert.deepEqual(chartPoint(data(null, 'LIVE'), 'All', null),
    { value: null, change: null, changePct: null, period: 'No data yet' })
  // paper is measured from the $100 starting cash
  assert.deepEqual(chartPoint(data([['2026-12-01', 75, null, null]], 'PAPER'), 'All', null),
    { value: 75, change: -25, changePct: -0.25, period: 'Since the first logged month' })
  assert.equal(chartPoint(data([['2026-12-01', 0, null, null]]), 'All', null).changePct, null) // nothing to divide by
})

const line = (...v: number[]) => v.map((portfolio) => ({ date: '2025-01-31', portfolio, btc: null, sp500: null }))

test('log ticks follow 1-2-5 steps and stay inside the drawing', () => {
  const p = plot(line(100, 1000), 'Log')
  assert.deepEqual(p.ticks.map((t) => t.label), ['$100', '$200', '$500', '$1,000'])
  assert.ok(p.ticks.every((t) => t.y > 0 && t.y < 360))
  assert.equal(p.x(0), 0)
  assert.equal(p.x(1), 1000)
  assert.ok(p.y(1000) < p.y(100)) // larger values sit higher
})

test('narrow ranges use even steps with enough decimals', () => {
  assert.deepEqual(plot(line(100, 101), 'Log').ticks.map((t) => t.label), ['$90', '$95', '$100', '$105'])
  const small = plot(line(1, 1.01), 'Linear').ticks.map((t) => t.label)
  assert.equal(new Set(small).size, small.length) // no two labels read the same
  assert.ok(small.length >= 3)
})

test('flat, zero and benchmark values still give finite positions', () => {
  for (const rows of [line(100, 100), line(0, 0), line(0, 50)])
    for (const scale of ['Log', 'Linear'] as const) {
      const p = plot(rows, scale)
      assert.ok(rows.every((r) => Number.isFinite(p.y(r.portfolio))))
      assert.ok(p.ticks.every((t) => Number.isFinite(t.y)))
    }
  const p = plot([{ date: 'a', portfolio: 100, btc: 5000, sp500: null }, ...line(100)], 'Log')
  assert.ok(p.y(5000) >= 0) // the scale makes room for BTC
})

test('pointer position to nearest point', () => {
  assert.equal(indexAt(0, 200, 5), 0)
  assert.equal(indexAt(110, 200, 5), 2)
  assert.equal(indexAt(-20, 200, 5), 0)
  assert.equal(indexAt(999, 200, 5), 4)
  assert.equal(indexAt(10, 0, 5), 4) // a chart with no width yet
})

test('every view gets at least three price labels', () => {
  for (const [a, b] of [[96.6, 1240.8], [226, 295], [71.9, 98.9], [0.4, 0.9]])
    for (const scale of ['Log', 'Linear'] as const) {
      const n = plot(line(a, b), scale).ticks.length
      assert.ok(n >= 3 && n <= 10, `${a}-${b} ${scale}: ${n} labels`)
    }
})

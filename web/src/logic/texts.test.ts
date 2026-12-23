import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cashNote, dayBefore, disclosure, monthlyNote, noDataText, previewPeriod, refreshText } from './texts.ts'
import type { DashboardData } from '../types.ts'

const data = (over: object) => ({ mode: 'BACKTEST', dataTo: null, preview: null, values: null, config: { rebalanceDay: 1 }, ...over }) as unknown as DashboardData
const now = new Date('2026-12-23T12:00:00Z')

test('disclosure line', () => {
  assert.equal(disclosure(data({ dataTo: '2025-10-31' }), 'overview'), 'Backtest data to 2025-10-31')
  assert.equal(disclosure(data({}), 'overview'), 'No backtest data')
  assert.equal(disclosure(data({ mode: 'PAPER', dataTo: '2026-12-01' }), 'holdings'), 'Paper data to 2026-12-01')
  assert.equal(disclosure(data({ mode: 'PAPER' }), 'holdings'), 'No paper month logged yet')
  assert.equal(disclosure(data({ mode: 'LIVE' }), 'overview'), 'No live data')
  assert.equal(disclosure(data({ preview: { date: '2026-12-01' } }), 'next-rebalance'), 'Scores as of 2026-11-30')
  assert.equal(disclosure(data({ preview: { date: null } }), 'next-rebalance'), 'Date not recorded')
  assert.equal(disclosure(data({}), 'next-rebalance'), 'No preview yet')
})

test('day before crosses a year', () => assert.equal(dayBefore('2027-01-01'), '2026-12-31'))

test('empty-state hint', () => {
  assert.ok(noDataText(data({ mode: 'PAPER' }), now).startsWith('No paper month has been logged yet.'))
  assert.ok(noDataText(data({ mode: 'PAPER' }), now).includes('2027-01-01'))
  // one logged month: saying "none logged" would be wrong
  assert.ok(!noDataText(data({ mode: 'PAPER', values: [['2026-12-01', 1, null, null]] }), now).includes('No paper month'))
})

test('monthly note names the first and last covered month', () => {
  const months = (from: number, to: number) => Array.from({ length: 12 }, (_, i) => (i >= from && i <= to ? 0.1 : null))
  assert.equal(monthlyNote([{ year: 2020, months: months(6, 11), total: 1 }, { year: 2025, months: months(0, 9), total: 1 }]),
    '2020 starts in July; 2025 ends in October.')
  assert.equal(monthlyNote([]), '')
})

test('last refresh in UTC', () => {
  assert.equal(refreshText(null), 'Never')
  assert.equal(refreshText('2026-12-01T18:02:07+00:00'), '2026-12-01 18:02 UTC')
})

test('a preview from before today says so; today, later or undated does not', () => {
  assert.equal(previewPeriod('2026-12-01', now), 'Rebalance date · preview from a past rebalance date')
  assert.equal(previewPeriod('2026-12-23', now), 'Rebalance date · preview')
  assert.equal(previewPeriod('2027-01-01', now), 'Rebalance date · preview')
  assert.equal(previewPeriod(null, now), 'Rebalance date · preview')
})

test('an all-cash preview names the amount it started from', () => {
  assert.ok(cashNote(1, 100).includes('starts from $100.00 cash'))
  assert.ok(cashNote(0.2, 100).startsWith('Current weight is the paper portfolio before the rebalance.'))
})

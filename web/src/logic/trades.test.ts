import { test } from 'node:test'
import assert from 'node:assert/strict'
import { filterTrades } from './trades.ts'
import type { Trade } from '../types.ts'

const trade = (date: string, coin: string, skipped = false): Trade => ({
  date, coin, side: 'buy', qty: 1, price: 1, fee: 0, status: skipped ? 'SKIPPED' : 'filled',
  skipReason: skipped ? 'under $2' : null, skipped, executed: !skipped,
})
const t = [trade('2025-01-01', 'BTC'), trade('2025-02-01', 'ETH'), trade('2025-03-01', 'BTC', true)]
const all = { from: '', to: '', coins: [] as string[], status: 'All' as const }
const dates = (rows: Trade[]) => rows.map((r) => r.date)

test('no filters keeps every row in file order', () => {
  assert.deepEqual(filterTrades(t, all), t)
  assert.deepEqual(filterTrades([], all), [])
})

test('date range includes both ends', () => {
  assert.deepEqual(dates(filterTrades(t, { ...all, from: '2025-02-01', to: '2025-03-01' })),
    ['2025-02-01', '2025-03-01'])
  assert.deepEqual(filterTrades(t, { ...all, from: '2025-03-01', to: '2025-01-01' }), [])
})

test('coins: empty means all', () => {
  assert.equal(filterTrades(t, { ...all, coins: [] }).length, 3)
  assert.deepEqual(dates(filterTrades(t, { ...all, coins: ['BTC'] })), ['2025-01-01', '2025-03-01'])
  assert.equal(filterTrades(t, { ...all, coins: ['BTC', 'ETH'] }).length, 3)
  assert.deepEqual(filterTrades(t, { ...all, coins: ['XRP'] }), [])
})

test('status', () => {
  assert.deepEqual(dates(filterTrades(t, { ...all, status: 'Skipped' })), ['2025-03-01'])
  assert.deepEqual(dates(filterTrades(t, { ...all, status: 'Filled' })), ['2025-01-01', '2025-02-01'])
})

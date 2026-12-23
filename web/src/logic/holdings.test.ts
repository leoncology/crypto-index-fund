import { test } from 'node:test'
import assert from 'node:assert/strict'
import { holdingsSummary, sortHoldings } from './holdings.ts'
import type { HoldingRow } from '../types.ts'

const row = (coin: string, valueUsd: number, weight: number, targetWeight: number, isCash = false): HoldingRow => ({
  coin, units: 1, valueUsd, weight, targetWeight, driftPp: (weight - targetWeight) * 100, isCash,
})
const rows = [row('ETH', 50, 0.5, 0.45), row('BTC', 40, 0.4, 0.5), row('USD', 10, 0.1, 0.05, true)]

test('summary: totals include cash, drift does not', () => {
  const s = holdingsSummary(rows, 5.5)
  assert.equal(s.coins.length, 2)
  assert.equal(s.total, 100)
  assert.equal(s.cashUsd, 10)
  assert.equal(s.cashShare, 0.1)
  assert.equal(s.largest?.coin, 'BTC') // largest by size, whatever the direction
  assert.equal(s.over, 1)
  assert.equal(holdingsSummary(rows, 1).over, 2)
})

test('summary of only cash, or of nothing, has no NaN', () => {
  assert.equal(holdingsSummary([rows[2]], 2).largest, null)
  const empty = holdingsSummary([], 2)
  assert.equal(empty.total, 0)
  assert.equal(empty.cashShare, 0)
  assert.equal(empty.sumWeight, 0)
})

test('sorting: numbers from large to small, coins from A to Z, missing last', () => {
  const coins = rows.slice(0, 2)
  const names = (r: HoldingRow[]) => r.map((x) => x.coin).join()
  assert.equal(names(sortHoldings(coins, 'Current weight')), 'ETH,BTC')
  assert.equal(names(sortHoldings(coins, 'Target weight')), 'BTC,ETH')
  assert.equal(names(sortHoldings(coins, 'Drift')), 'ETH,BTC')
  assert.equal(names(sortHoldings(coins, 'Coin')), 'BTC,ETH')
  assert.equal(names(coins), 'ETH,BTC') // the input keeps its order
  assert.equal(names(sortHoldings([{ ...coins[0], weight: null }, coins[1]], 'Current weight')), 'BTC,ETH')
})

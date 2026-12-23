import { test } from 'node:test'
import assert from 'node:assert/strict'
import { lastRebalance, orderStats } from './orders.ts'
import type { Trade } from '../types.ts'

const trade = (date: string, fee: number | null, skipped = false): Trade => ({
  date, coin: 'BTC', side: 'buy', qty: 1, price: 1, fee, status: 'filled', skipReason: null, skipped, executed: !skipped,
})

test('stats count skipped orders and add up executed fees only', () => {
  const s = orderStats([trade('2025-01-01', 1), trade('2025-01-01', 9, true), trade('2025-02-01', null)])
  assert.deepEqual(s, { count: 3, filled: 2, skipped: 1, fillRate: 2 / 3, fees: 1 })
})

test('no orders gives no fill rate instead of NaN', () => {
  assert.deepEqual(orderStats([]), { count: 0, filled: 0, skipped: 0, fillRate: null, fees: 0 })
})

test('last rebalance is every order on the newest date', () => {
  const t = [trade('2025-01-01', 1), trade('2025-02-01', 2), trade('2025-02-01', 3)]
  assert.deepEqual(lastRebalance(t), { date: '2025-02-01', orders: [t[1], t[2]] })
  assert.equal(lastRebalance(null), null)
  assert.equal(lastRebalance([]), null)
})

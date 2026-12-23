import { test } from 'node:test'
import assert from 'node:assert/strict'
import { previewSummary } from './preview.ts'
import type { PreviewRow } from '../types.ts'

const row = (coin: string, action: string, currentWeight: number, targetWeight: number, tradeUsd: number | null): PreviewRow =>
  ({ coin, action, currentWeight, targetWeight, tradeUsd, estFeeUsd: Math.abs(tradeUsd ?? 0) / 100 })
const rows = [row('OLD', 'exit', 0.3, 0, -30), row('NEW', 'enter', 0, 0.4, 40), row('BIG', 'Hold', 0.5, 0.6, 0), row('USD', 'hold', 0.2, 0, 0)]

test('summary of planned trades', () => {
  const s = previewSummary({ date: '2026-12-01', startValue: 200, rows })
  assert.deepEqual(s.coins.map((r) => r.coin), ['BIG', 'NEW', 'OLD']) // by target, leaving coins last, no cash row
  assert.equal(s.cashWeight, 0.2)
  assert.equal(s.cashUsd, 40)
  assert.deepEqual([s.buys, s.sells, s.bought, s.net], [1, 1, 40, 10])
  assert.equal(s.fees, 0.7)
  assert.equal(s.feeShare, 0.7 / 40)
  assert.deepEqual([s.entering, s.staying, s.leaving], [1, 1, 1])
})

test('no buys, no cash row and no start value give no NaN', () => {
  const s = previewSummary({ date: null, startValue: null, rows: [row('BIG', 'hold', 1, 1, null)] })
  assert.equal(s.feeShare, null)
  assert.equal(s.cashWeight, 0)
  assert.equal(s.cashUsd, null)
  assert.equal(s.net, 0)
})

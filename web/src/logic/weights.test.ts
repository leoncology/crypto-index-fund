import { test } from 'node:test'
import assert from 'node:assert/strict'
import { barWidth, fullBar, fullBarText } from './weights.ts'

test('a full bar is 24% unless a weight or target is larger', () => {
  assert.equal(fullBar([]), 0.24)
  assert.equal(fullBar([{ weight: 0.1 }, { weight: null, target: null }]), 0.24)
  assert.equal(fullBar([{ weight: 0.314 }, { weight: 0.1 }]), 0.314)
  assert.equal(fullBar([{ weight: 0.1, target: 0.5 }]), 0.5)
})

test('the caption states the real scale', () => {
  assert.equal(fullBarText(0.24), '24%')
  assert.equal(fullBarText(0.314), '31.4%')
})

test('bar widths stay between 0 and 100%, and different weights above 24% look different', () => {
  assert.equal(barWidth(0.12, 0.24), '50.0%')
  assert.equal(barWidth(null, 0.24), '0.0%')
  assert.equal(barWidth(-0.1, 0.24), '0.0%')
  assert.equal(barWidth(0.5, 0.5), '100.0%')
  assert.equal(barWidth(0.25, 0.5), '50.0%')
})

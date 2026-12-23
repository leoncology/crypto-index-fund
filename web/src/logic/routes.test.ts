import { test } from 'node:test'
import assert from 'node:assert/strict'
import { pageFromPath } from './routes.ts'

test('pageFromPath', () => {
  assert.equal(pageFromPath('/'), 'overview')
  assert.equal(pageFromPath(''), 'overview')
  assert.equal(pageFromPath('/overview'), 'overview')
  assert.equal(pageFromPath('/holdings'), 'holdings')
  assert.equal(pageFromPath('/performance'), 'performance')
  assert.equal(pageFromPath('/trade-log'), 'trade-log')
  assert.equal(pageFromPath('/next-rebalance'), 'next-rebalance')
  assert.equal(pageFromPath('/trade-log/'), 'trade-log') // a trailing slash is the same page
  assert.equal(pageFromPath('/nope'), 'overview')
  assert.equal(pageFromPath('/holdings/extra'), 'overview')
  assert.equal(pageFromPath('/toString'), 'overview')
})

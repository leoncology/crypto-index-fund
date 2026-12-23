import { test } from 'node:test'
import assert from 'node:assert/strict'
import { nextRebalance, budgetUsed, isStale, monthsBefore } from './dates.ts'

const day = (iso: string) => new Date(iso) // a date-only string means midnight UTC

test('monthsBefore clamps to the month end like pandas.DateOffset', () => {
  assert.equal(monthsBefore('2025-10-31', 6), '2025-04-30')
  assert.equal(monthsBefore('2025-08-31', 6), '2025-02-28')
  assert.equal(monthsBefore('2024-08-31', 6), '2024-02-29')
  assert.equal(monthsBefore('2024-02-29', 12), '2023-02-28')
  assert.equal(monthsBefore('2025-02-28', 12), '2024-02-28')
  assert.equal(monthsBefore('2025-03-15', 6), '2024-09-15')
  assert.equal(monthsBefore('2025-10-31', 36), '2022-10-31')
})

test('nextRebalance', () => {
  assert.equal(nextRebalance(day('2026-12-23'), 1), '2027-01-01')
  assert.equal(nextRebalance(day('2026-11-30'), 1), '2026-12-01')
  assert.equal(nextRebalance(day('2026-12-01'), 1), '2027-01-01') // today does not count
  assert.equal(nextRebalance(day('2026-12-04'), 5), '2026-12-05') // still to come this month
  assert.equal(nextRebalance(day('2026-01-28'), 28), '2026-02-28')
  // late evening UTC is still the same day, whatever the viewer's time zone
  assert.equal(nextRebalance(day('2026-11-30T23:59:59Z'), 1), '2026-12-01')
})

test('budgetUsed counts only the current UTC month', () => {
  const status = { lastRefresh: null, budgetUsed: 55, budgetMonth: '2026-12' }
  assert.equal(budgetUsed(status, day('2026-12-23')), 55)
  assert.equal(budgetUsed(status, day('2026-12-31T23:59:59Z')), 55)
  assert.equal(budgetUsed(status, day('2027-01-01T00:00:00Z')), 0)
  assert.equal(budgetUsed(status, day('2027-12-23')), 0) // same month number, other year
})

test('isStale', () => {
  const last = '2026-12-01T18:02:07.123456+00:00' // the form Python writes
  assert.equal(isStale(null, day('2026-12-23'), 36), false)
  assert.equal(isStale(last, day('2026-12-02T18:00:00Z'), 36), false)
  assert.equal(isStale(last, day('2026-12-23'), 36), true)
  // exactly the limit is not stale yet
  assert.equal(isStale('2026-12-01T00:00:00+00:00', day('2026-12-02T12:00:00Z'), 36), false)
  assert.equal(isStale('2026-12-01T00:00:00+00:00', day('2026-12-02T12:00:01Z'), 36), true)
})

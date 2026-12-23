// The expected strings are what dashboard/fmt.py prints for the same numbers.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { money, signedMoney, pct, pp, units, price, count } from './format.ts'

test('money', () => {
  assert.equal(money(1174.68), '$1,174.68')
  assert.equal(money(-3), '−$3.00')
  assert.equal(money(null), '—')
  assert.equal(money(0), '$0.00')
  assert.equal(money(NaN), '—')
  assert.equal(money(-0.001), '−$0.00') // Python keeps the sign of a tiny loss
  assert.equal(money(1234567.891, 0), '$1,234,568')
  assert.equal(money(0.125), '$0.12') // exact ties round to the even digit, as Python does
  assert.equal(money(0.375), '$0.38')
  assert.equal(money(2.5, 0), '$2')
  assert.equal(money(1.005), '$1.00') // 1.005 is stored as slightly less than 1.005
})

test('signedMoney', () => {
  assert.equal(signedMoney(19.1), '+$19.10')
  assert.equal(signedMoney(-4.02), '−$4.02')
  assert.equal(signedMoney(0), '+$0.00')
  assert.equal(signedMoney(null), '—')
})

test('pct', () => {
  assert.equal(pct(0.25), '25.0%')
  assert.equal(pct(-0.0001, 1, true), '+0.0%')
  assert.equal(pct(-0.93), '−93.0%')
  assert.equal(pct(0, 1, true), '+0.0%')
  assert.equal(pct(0.1, 2, true), '+10.00%')
  assert.equal(pct(10.746751323098659, 2, true), '+1,074.68%')
  assert.equal(pct(0.5, 0), '50%')
  assert.equal(pct(null), '—')
})

test('pp', () => {
  assert.equal(pp(2.3), '+2.3 pp')
  assert.equal(pp(-0.5), '−0.5 pp')
  assert.equal(pp(-0.01), '+0.0 pp')
  assert.equal(pp(-930.1, 2), '−930.10 pp')
  assert.equal(pp(null), '—')
})

test('units', () => {
  assert.equal(units(12345), '12,345')
  assert.equal(units(12.5), '12.500')
  assert.equal(units(0.5), '0.5')
  assert.equal(units(0), '0.00')
  assert.equal(units(2512120.2363908305), '2,512,120')
  assert.equal(units(0.03164866767522582), '0.03165')
  assert.equal(units(0.0001), '0.0001')
  assert.equal(units(0.99999), '1') // rounds up into the next power of ten
  assert.equal(units(0.0000123456), '1.235e-05')
  assert.equal(units(-12.5), '-12.500') // fmt.py uses a plain hyphen here
  assert.equal(units(null), '—')
})

test('price', () => {
  assert.equal(price(209.4), '$209.40')
  assert.equal(price(0.2421), '$0.2421')
  assert.equal(price(0.00000894), '$0.00000894')
  assert.equal(price(9245.672968565194), '$9,245.67')
  assert.equal(price(1), '$1.00')
  assert.equal(price(0.5), '$0.5')
  assert.equal(price(0), '$0.') // fmt.py prints exactly this for a zero price
  assert.equal(price(null), '—')
})

test('count', () => {
  assert.equal(count(690), '690')
  assert.equal(count(12345), '12,345')
  assert.equal(count(0), '0')
  assert.equal(count(null), '—')
})

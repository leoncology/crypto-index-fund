// Draws the pages to HTML from a small made-up data.json and checks that each label shows the right
// figure. Node cannot read TSX by itself, so Vite (already installed) translates it while loading.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { runnerImport } from 'vite'

const load = async (name) =>
  (await runnerImport(`./src/pages/${name}.tsx`, { configFile: false, logLevel: 'error' })).module[name]
const draw = async (name, data) => renderToStaticMarkup(createElement(await load(name), { data }))

// The text under each label of the white figure panel, in page order (notes and colours left out)
const figures = (html) => [...html.matchAll(/<span class="k">([^<]*)<\/span><span class="v [^"]*">([^<]*)/g)]
  .map((m) => [m[1].replaceAll('&amp;', '&'), m[2]])

// Every number is different, so a figure under the wrong label cannot pass by chance
const data = {
  mode: 'BACKTEST', dataTo: '2025-10-31',
  config: { backtestStart: '2020-07-01', paperStartCash: 100, driftDefault: 5, rebalanceDay: 1 },
  values: [['2025-09-30', 111, 112, 113], ['2025-10-31', 222, 333, 444]],
  firstValue: { portfolio: 101, btc: 102, sp500: 103 },
  lastValue: { portfolio: 222, btc: 333, sp500: 444 },
  metrics: {
    portfolio: { totalReturn: 0.5, cagr: 0.11, maxDrawdown: -0.21 },
    btc: { totalReturn: 0.3, cagr: 0.12, maxDrawdown: -0.22 },
    sp500: { totalReturn: 0.1, cagr: 0.13, maxDrawdown: -0.23 },
  },
  paperDrawdown: null, paperTotalReturn: null, feesPaid: 7.5, monthly: null, trades: null, preview: null,
  holdings: { asOf: '2025-10-31', targetDate: '2025-10-01', rows: [
    { coin: 'AAA', units: 1, valueUsd: 150, weight: 0.75, targetWeight: 0.2, driftPp: 55, isCash: false },
    { coin: 'USD', units: 50, valueUsd: 50, weight: 0.25, targetWeight: 0, driftPp: 25, isCash: true },
  ] },
}

test('Overview puts each figure under its own label', async () => {
  const html = await draw('Overview', data)
  assert.deepEqual(figures(html), [
    ['Start value', '$101.00'], ['Total return', '+50.00%'], ['CAGR', '+11.0%'],
    ['Return vs BTC', '+20.00 pp'], ['Return vs S&P 500', '+40.00 pp'], ['Max drawdown', '−21.0%'],
    ['Fees paid', '$7.50'], ['Cash', '$50.00 (25.0%)'], ['Coins held', '1'],
  ])
  // the biggest weight is 75%, so that is what a full bar means here
  assert.ok(html.includes('full bar = 75%'))
})

test('Performance puts each figure in its own column', async () => {
  assert.deepEqual(figures(await draw('Performance', data)), [
    ['Value', '$222.00'], ['Total return', '+50.00%'], ['CAGR', '+11.0%'], ['Max drawdown', '−21.0%'],
    ['Value', '$333.00'], ['Total return', '+30.00%'], ['CAGR', '+12.0%'], ['Max drawdown', '−22.0%'],
    ['Value', '$444.00'], ['Total return', '+10.00%'], ['CAGR', '+13.0%'], ['Max drawdown', '−23.0%'],
  ])
})

const preview = (date) => ({ ...data, mode: 'PAPER', preview: { date, startValue: 200, rows: [
  { coin: 'AAA', action: 'enter', currentWeight: 0, targetWeight: 0.2, tradeUsd: 40, estFeeUsd: 0.4 },
  { coin: 'USD', action: 'hold', currentWeight: 1, targetWeight: 0.8, tradeUsd: 0, estFeeUsd: 0 },
] } })

test('a preview without a date says so, and still names the starting cash', async () => {
  const html = await draw('NextRebalance', preview(null))
  assert.ok(html.includes('<span class="big">Date not recorded</span>'))
  assert.ok(!html.includes('No preview'))
  assert.ok(html.includes('starts from $200.00 cash'))
  assert.ok(!html.includes('past rebalance date'))
})

test('a preview from a past date is labelled as one', async () => {
  const html = await draw('NextRebalance', preview('2020-01-01'))
  assert.ok(html.includes('<span class="big">2020-01-01</span>'))
  assert.ok(html.includes('past rebalance date'))
})

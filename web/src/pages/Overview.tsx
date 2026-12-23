import { ChartHeadline } from '../components/ChartHeadline.tsx'
import { Empty, Section } from '../components/Section.tsx'
import { StatPanel, toneOf, type Stat } from '../components/StatPanel.tsx'
import { TradesTable } from '../components/TradesTable.tsx'
import { WeightBars } from '../components/WeightBars.tsx'
import { money, pct, pp } from '../format.ts'
import { holdingsSummary, sortHoldings } from '../logic/holdings.ts'
import { lastRebalance } from '../logic/orders.ts'
import { noDataText, noTradesText } from '../logic/texts.ts'
import { fullBar, fullBarText } from '../logic/weights.ts'
import type { DashboardData } from '../types.ts'

export function Overview({ data }: { data: DashboardData }) {
  const { metrics, mode, holdings } = data
  const now = new Date()
  const paper = mode === 'PAPER' && data.lastValue !== null
  // why a figure is missing: paper has no benchmarks; otherwise nothing has been loaded
  const none = (reason: string): Partial<Stat> => ({ note: paper ? reason : 'No data yet' })

  const total = metrics ? metrics.portfolio.totalReturn : data.paperTotalReturn
  const drawdown = metrics ? metrics.portfolio.maxDrawdown : data.paperDrawdown
  const start = paper ? data.config.paperStartCash : (data.firstValue?.portfolio ?? null)
  const versus = (label: string, other: number | null | undefined): Stat => {
    const gap = total === null || other == null ? null : total - other
    return gap === null ? { label, value: '—', ...none('No benchmark for paper') }
      : { label, value: pp(gap * 100, 2), tone: toneOf(gap) }
  }
  const held = holdings && holdingsSummary(holdings.rows, data.config.driftDefault)
  const last = lastRebalance(data.trades)

  return (
    <>
      <ChartHeadline data={data}>
        <StatPanel columns={[
          { rows: [
            { label: 'Start value', value: money(start) },
            { label: 'Total return', value: pct(total, 2, true), tone: toneOf(total) },
            metrics ? { label: 'CAGR', value: pct(metrics.portfolio.cagr, 1, true), tone: toneOf(metrics.portfolio.cagr) }
              : { label: 'CAGR', value: '—', ...none('Too few months') },
          ] },
          { rows: [
            versus('Return vs BTC', metrics?.btc.totalReturn),
            versus('Return vs S&P 500', metrics?.sp500.totalReturn),
            { label: 'Max drawdown', value: pct(drawdown), tone: toneOf(drawdown) },
          ] },
          { rows: [
            { label: 'Fees paid', value: money(data.feesPaid), note: paper ? 'Estimated, to date' : undefined },
            { label: 'Cash', value: held ? `${money(held.cashUsd)} (${pct(held.cashWeight)})` : '—' },
            { label: 'Coins held', value: String(held?.coins.length ?? 0) },
          ] },
        ]} />
      </ChartHeadline>
      <Section n={1} label={last ? `Last rebalance · ${last.date}` : 'Last rebalance'}>
        {last ? <TradesTable label="Last rebalance" trades={last.orders} mode={mode} />
          : <Empty title="No trades yet" sub={noTradesText(data, now)} />}
      </Section>
      <Section n={2} label="Current allocation">
        {held && held.coins.length > 0 ? (
          <>
            <WeightBars rows={sortHoldings(held.coins, 'Current weight').map((r) => ({ coin: r.coin, weight: r.weight }))} />
            <span className="lbl">Weight per coin, {holdings?.asOf} · full bar = {fullBarText(fullBar(held.coins))}</span>
          </>
        ) : <Empty title="No data yet" sub={noDataText(data, now)} />}
      </Section>
    </>
  )
}

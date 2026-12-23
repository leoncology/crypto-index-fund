import { ChartHeadline } from '../components/ChartHeadline.tsx'
import { Empty, Section } from '../components/Section.tsx'
import { StatPanel, toneOf, type Stat } from '../components/StatPanel.tsx'
import { Table, type Row } from '../components/Table.tsx'
import { money, pct } from '../format.ts'
import { monthlyNote, noDataText } from '../logic/texts.ts'
import type { DashboardData, Metrics } from '../types.ts'

const HEAD = ['Year', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Year']

export function Performance({ data }: { data: DashboardData }) {
  const { metrics, lastValue, monthly } = data
  const paper = data.mode === 'PAPER' && lastValue !== null

  // One column of the panel. `why` explains a missing value and is shown once, under the value.
  const column = (title: string, value: number | null, m: Metrics, why?: string, whyCagr?: string) => {
    const rows: Stat[] = [
      { label: 'Value', value: money(value), note: value === null ? why : undefined },
      { label: 'Total return', value: pct(m.totalReturn, 2, true), tone: toneOf(m.totalReturn) },
      { label: 'CAGR', value: pct(m.cagr, 1, true), tone: toneOf(m.cagr), note: m.cagr === null ? whyCagr : undefined },
      { label: 'Max drawdown', value: pct(m.maxDrawdown), tone: toneOf(m.maxDrawdown) },
    ]
    return { title, rows }
  }
  const empty: Metrics = { totalReturn: null, cagr: null, maxDrawdown: null }
  // Outside BACKTEST there is no metrics block; paper has its own return and drawdown
  const own = metrics?.portfolio ?? { ...empty, totalReturn: data.paperTotalReturn, maxDrawdown: data.paperDrawdown }
  const why = paper ? 'No benchmark for paper' : 'No data yet'

  const rows = (monthly ?? []).map((y): Row => ({
    cells: [
      { v: String(y.year), k: 't' },
      ...[...y.months, y.total].map((x) => (x === null ? { v: '—', k: 'mut' } : { v: pct(x, 1, true), k: toneOf(x) })),
    ],
  }))

  return (
    <>
      <ChartHeadline data={data}>
        <StatPanel columns={[
          column('Portfolio', lastValue?.portfolio ?? null, own, 'No data yet', paper ? 'Too few months' : undefined),
          column('BTC', lastValue?.btc ?? null, metrics?.btc ?? empty, why),
          column('S&P 500', lastValue?.sp500 ?? null, metrics?.sp500 ?? empty, why),
        ]} />
      </ChartHeadline>
      <Section n={1} label="Monthly returns">
        {monthly && monthly.length > 0
          ? <Table label="Monthly returns" head={HEAD} rows={rows} minWidth="980px" cols="84px repeat(13,minmax(52px,1fr))"
              foot={`Portfolio return per calendar month. ${monthlyNote(monthly)}`} />
          : <Empty title="No data yet" sub={paper ? 'Monthly returns are worked out for the backtest only.'
              : noDataText(data, new Date())} />}
      </Section>
    </>
  )
}

import { useState } from 'react'
import { Headline } from '../components/Headline.tsx'
import { Empty, Section } from '../components/Section.tsx'
import { StatPanel } from '../components/StatPanel.tsx'
import { Table, type Row } from '../components/Table.tsx'
import { WeightBars } from '../components/WeightBars.tsx'
import { money, pct, pp, units } from '../format.ts'
import { holdingsSummary, isOver, SORTS, sortHoldings, type Sort } from '../logic/holdings.ts'
import { noDataText } from '../logic/texts.ts'
import type { DashboardData } from '../types.ts'

// A weight total; the star points to the footnote about rounding
const sumText = (x: number) => pct(x) + (pct(x) === '100.0%' ? '' : '*')

export function Holdings({ data }: { data: DashboardData }) {
  const { holdings, config } = data
  const [threshold, setThreshold] = useState(config.driftDefault)
  const [sort, setSort] = useState<Sort>('Current weight')
  const limit = `±${threshold.toFixed(1)} pp`
  const meta = `${data.mode} · USD`
  const s = holdings && holdingsSummary(holdings.rows, threshold)

  const stats = (
    <StatPanel columns={[
      { rows: [{ label: 'Coins held', value: String(s?.coins.length ?? 0) }, { label: 'Target coins', value: String(config.portfolioSize) }] },
      { rows: [{ label: 'Cash', value: s ? money(s.cashUsd) : '—' }, { label: 'Cash weight', value: s ? pct(s.cashShare) : '—' }] },
      { rows: [
        { label: s?.largest ? `Largest drift · ${s.largest.coin}` : 'Largest drift', value: pp(s?.largest?.driftPp ?? null),
          tone: s?.largest && isOver(s.largest, threshold) ? 'amb' : undefined },
        { label: `Over ${limit}`, value: String(s?.over ?? 0), tone: s?.over ? 'amb' : undefined },
      ] },
    ]} />
  )

  if (!holdings || !s) {
    const empty = <Empty title="No data yet" sub={noDataText(data, new Date())} />
    return (
      <>
        <Headline big="—" period="No data yet" meta={meta} />
        {stats}
        <Section n={1} label="Holdings">{empty}</Section>
        <Section n={2} label="Current vs target weight">{empty}</Section>
      </>
    )
  }

  const rows: Row[] = sortHoldings(s.coins, sort).map((r) => {
    const over = isOver(r, threshold)
    return {
      kind: over ? 'hi' : undefined,
      cells: [
        { v: r.coin, k: 't' }, { v: units(r.units) }, { v: money(r.valueUsd) }, { v: pct(r.weight) }, { v: pct(r.targetWeight) },
        { v: pp(r.driftPp) + (over ? ` OVER ${threshold.toFixed(1)}` : ''), k: over ? 'amb' : '' },
      ],
    }
  })
  rows.push({ cells: [
    // cash "units" are dollars, so they read as an amount without the $ sign
    { v: 'USD cash', k: 't' }, { v: money(s.cashUsd).replace('$', '') }, { v: money(s.cashUsd) },
    { v: pct(s.cashWeight) }, { v: pct(s.cashTarget) }, { v: pp((s.cashWeight - s.cashTarget) * 100) },
  ] })
  rows.push({ kind: 'total', cells: [
    { v: 'Total' }, { v: '' }, { v: money(s.total) }, { v: sumText(s.sumWeight) }, { v: sumText(s.sumTarget) }, { v: '' },
  ] })

  // On a rebalance day the targets carry the same date as the holdings, so there is nothing to add
  const targets = holdings.targetDate && holdings.targetDate !== holdings.asOf ? ` · targets from ${holdings.targetDate}` : ''
  return (
    <>
      <Headline big={money(s.total)} period={`Holdings on ${holdings.asOf}`} meta={meta} />
      {stats}
      <Section n={1} label={`Holdings on ${holdings.asOf}${targets}`}>
        <div className="filters">
          <label className="lbl">Drift threshold
            <select className="fld" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))}>
              {config.driftOptions.map((o) => <option key={o} value={o}>±{o.toFixed(1)} pp</option>)}
            </select>
          </label>
          <label className="lbl">Sort by
            <select className="fld" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
              {SORTS.map((o) => <option key={o}>{o}</option>)}
            </select>
          </label>
        </div>
        <Table label="Holdings" head={['Coin', 'Units', 'USD value', 'Current weight', 'Target weight', 'Drift']} rows={rows}
          cols="minmax(120px,1.4fr) repeat(4,minmax(90px,1fr)) minmax(130px,1.2fr)" minWidth="740px"
          foot="Drift = current weight minus target weight. *Weights shown rounded; sum to 100% before rounding. Highlighted rows exceed the drift threshold." />
      </Section>
      <Section n={2} label="Current vs target weight">
        <WeightBars rows={sortHoldings(s.coins, 'Current weight').map((r) => ({
          coin: r.coin, weight: r.weight, target: r.targetWeight, tone: isOver(r, threshold) ? 'over' : undefined,
        }))} />
        <span className="lbl">Blue current · amber over threshold · grey target</span>
      </Section>
    </>
  )
}

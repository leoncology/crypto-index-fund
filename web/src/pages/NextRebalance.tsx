import { Headline } from '../components/Headline.tsx'
import { Empty, Section } from '../components/Section.tsx'
import { StatPanel, toneOf } from '../components/StatPanel.tsx'
import { Table, type Row } from '../components/Table.tsx'
import { WeightBars } from '../components/WeightBars.tsx'
import { money, pct, signedMoney } from '../format.ts'
import { nextRebalance } from '../logic/dates.ts'
import { actionOf, previewSummary } from '../logic/preview.ts'
import { cashNote, noDataText, previewPeriod } from '../logic/texts.ts'
import type { DashboardData, PreviewRow } from '../types.ts'

const LABELS: Record<string, string> = { enter: 'ENTERING', hold: 'STAYING', exit: 'LEAVING' }

// The planned trade in dollars; a coin that is not traded says why
function tradeCell(r: PreviewRow) {
  if (r.tradeUsd === 0) return { v: `$0.00 · ${r.currentWeight === 0 ? 'not held' : 'no trade'}`, k: 'mut' }
  return { v: signedMoney(r.tradeUsd), k: toneOf(r.tradeUsd) }
}

export function NextRebalance({ data }: { data: DashboardData }) {
  const { preview } = data
  const meta = `${data.mode} · USD`

  if (!preview) {
    const empty = <Empty title="No data yet" sub={noDataText(data, new Date())} />
    return (
      <>
        <Headline big={nextRebalance(new Date(), data.config.rebalanceDay)} period="Rebalance date · no preview yet" meta={meta} />
        <StatPanel columns={[
          { rows: [{ label: 'Starting cash', value: '—' }, { label: 'Cash weight', value: '—' }] },
          { rows: [{ label: 'Planned buys', value: '$0.00' }, { label: 'Orders', value: '0' }, { label: 'Estimated fees', value: '$0.00' }] },
          { rows: ['Entering', 'Staying', 'Leaving'].map((label) => ({ label, value: '—' })) },
        ]} />
        <Section n={1} label="Planned trades">
          <Empty title="No data yet" sub="Run paper\run_rebalance.py to write a preview." />
        </Section>
        <Section n={2} label="New target weights">{empty}</Section>
      </>
    )
  }

  const s = previewSummary(preview)
  const rows: Row[] = s.coins.map((r) => ({
    cells: [
      { v: r.coin, k: 't' }, { v: LABELS[actionOf(r)] ?? (r.action ?? '—').toUpperCase() },
      { v: pct(r.currentWeight, 2) }, { v: pct(r.targetWeight, 2) },
      tradeCell(r), { v: r.tradeUsd ? money(r.estFeeUsd) : '—' },
    ],
  }))
  rows.push({ kind: 'total', cells: [
    { v: 'Total' }, { v: '' }, { v: pct(s.sumCurrent, 2) }, { v: pct(s.sumTarget, 2) }, { v: signedMoney(s.net) }, { v: money(s.fees) },
  ] })
  const now = new Date()
  const foot = cashNote(s.cashWeight, preview.startValue)

  return (
    <>
      <Headline big={preview.date ?? 'Date not recorded'} period={previewPeriod(preview.date, now)} meta={meta} />
      <StatPanel columns={[
        { rows: [{ label: 'Starting cash', value: money(s.cashUsd) }, { label: 'Cash weight', value: pct(s.cashWeight, 0) }] },
        { rows: [
          { label: 'Planned buys', value: money(s.bought) },
          { label: 'Orders', value: `${s.buys} buys, ${s.sells} sells` },
          { label: 'Estimated fees', value: money(s.fees), note: s.feeShare === null ? undefined : `${pct(s.feeShare)} of buys` },
        ] },
        { rows: [
          { label: 'Entering', value: String(s.entering) }, { label: 'Staying', value: String(s.staying) },
          { label: 'Leaving', value: String(s.leaving) },
        ] },
      ]} />
      <Section n={1} label="Planned trades">
        <Table label="Planned trades" head={['Coin', 'Change', 'Current weight', 'New target', 'Planned trade', 'Est. fee']}
          rows={rows} cols="minmax(120px,1.4fr) repeat(3,minmax(90px,1fr)) minmax(130px,1.2fr) minmax(80px,1fr)" minWidth="740px"
          foot={foot} />
      </Section>
      <Section n={2} label="New target weights">
        <WeightBars rows={s.coins.filter((r) => (r.targetWeight ?? 0) > 0)
          // by target alone, as pages.py does (the table also groups by action)
          .sort((a, b) => (b.targetWeight ?? 0) - (a.targetWeight ?? 0))
          .map((r) => ({ coin: r.coin, weight: r.targetWeight, tone: actionOf(r) === 'enter' ? 'enter' : undefined }))} />
        <span className="lbl">Score-weighted, capped at 20% per coin · light blue entering · blue staying</span>
      </Section>
    </>
  )
}

import { useEffect, useRef, useState } from 'react'
import { Headline } from '../components/Headline.tsx'
import { Empty, Section } from '../components/Section.tsx'
import { StatPanel } from '../components/StatPanel.tsx'
import { TradesTable } from '../components/TradesTable.tsx'
import { count, money, pct } from '../format.ts'
import { orderStats } from '../logic/orders.ts'
import { noTradesText } from '../logic/texts.ts'
import { filterTrades, type TradeFilter } from '../logic/trades.ts'
import type { DashboardData } from '../types.ts'

export function TradeLog({ data }: { data: DashboardData }) {
  const trades = data.trades ?? []
  const dates = trades.map((t) => t.date).sort()
  // the widest filter: the first to the last order date, every coin, every status
  const all: TradeFilter = { from: dates[0] ?? '', to: dates[dates.length - 1] ?? '', coins: [], status: 'All' }
  const [filter, setFilter] = useState(all)
  const change = (part: Partial<TradeFilter>) => setFilter({ ...filter, ...part })

  const shown = filterTrades(trades, filter)
  const s = orderStats(shown)
  const coins = [...new Set(trades.map((t) => t.coin))].sort()
  const clear = <button type="button" className="chip" onClick={() => setFilter(all)}>Clear filters</button>

  return (
    <>
      <Headline big={`${count(s.count)} ${s.count === 1 ? 'order' : 'orders'}`} meta={`${data.mode} · USD`}
        period={s.count === trades.length ? 'All time' : 'In current filter'} />
      <StatPanel columns={[
        { rows: [{ label: 'Filled', value: count(s.filled) }, { label: 'Fill rate', value: pct(s.fillRate, 0) }] },
        { rows: [{ label: 'Skipped', value: count(s.skipped) }, { label: 'Skip reason', value: 'Under $2 or venue minimum' }] },
        { rows: [{ label: 'Fees in filter', value: money(s.fees) }, { label: 'Fees, all time', value: money(data.feesPaid) }] },
      ]} />
      <Section n={1} label="Orders, newest first" raised>
        {trades.length === 0 ? <Empty title="No trades yet" sub={noTradesText(data, new Date())} /> : (
          <>
            <div className="filters">
              <label className="lbl">From
                <input type="date" className="fld" value={filter.from} min={all.from} max={all.to}
                  onChange={(e) => change({ from: e.target.value })} />
              </label>
              <label className="lbl">To
                <input type="date" className="fld" value={filter.to} min={all.from} max={all.to}
                  onChange={(e) => change({ to: e.target.value })} />
              </label>
              <CoinPicker coins={coins} picked={filter.coins} onChange={(picked) => change({ coins: picked })} />
              <label className="lbl">Status
                <select className="fld" value={filter.status}
                  onChange={(e) => change({ status: e.target.value as TradeFilter['status'] })}>
                  <option>All</option><option>Filled</option><option>Skipped</option>
                </select>
              </label>
              {clear}
            </div>
            {shown.length === 0 ? <Empty title="No orders match these filters.">{clear}</Empty>
              // the file is oldest first, so turn a copy around
              : <TradesTable label="Orders" trades={[...shown].reverse()} mode={data.mode} full />}
          </>
        )}
      </Section>
    </>
  )
}

/** A drop-down with a tick box per coin. Nothing ticked means all coins. */
function CoinPicker({ coins, picked, onChange }: { coins: string[]; picked: string[]; onChange: (picked: string[]) => void }) {
  const box = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    // close on a click anywhere else, or on Escape
    const onDown = (e: PointerEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) box.current.open = false
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || !box.current?.open) return
      box.current.open = false
      box.current.querySelector('summary')?.focus() // the focused tick box is now hidden
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [])
  const label = picked.length === 0 ? 'All coins' : picked.length <= 3 ? picked.join(', ') : `${picked.length} coins`
  return (
    <details className="pick" ref={box}>
      <summary className="lbl">Coin <span className="fld">{label} <span aria-hidden="true">▾</span></span></summary>
      <div className="list" role="group" aria-label="Coins">
        {coins.map((c) => (
          <label key={c}>
            <input type="checkbox" checked={picked.includes(c)}
              onChange={(e) => onChange(e.target.checked ? [...picked, c].sort() : picked.filter((p) => p !== c))} />
            {c}
          </label>
        ))}
      </div>
    </details>
  )
}

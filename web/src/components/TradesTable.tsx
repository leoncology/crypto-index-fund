import { money, price, units } from '../format.ts'
import type { Mode, Trade } from '../types.ts'
import { Table, type Row } from './Table.tsx'

const HEAD = ['Timestamp (UTC)', 'Coin', 'Side', 'Quantity', 'Fill price', 'Fee', 'Status']

/** Orders in the given order. `full` adds the Skip reason and Mode columns; without it, a skip
 *  reason is written next to the status (as pages.py does on Overview). */
export function TradesTable({ label, trades, mode, full = false }: {
  label: string
  trades: Trade[]
  mode: Mode
  full?: boolean
}) {
  const rows = trades.map((t): Row => {
    const side = (t.side ?? '—').toUpperCase()
    const status = t.skipped ? 'SKIPPED' : (t.status ?? '—').toUpperCase()
    const muted = t.skipped ? 'mut' : ''
    // a skipped order was never sent, so it has no quantity, price or fee
    const number = (text: string) => ({ v: t.skipped ? '—' : text, k: muted })
    const cells = [
      { v: t.date, k: muted },
      { v: t.coin, k: 't' },
      { v: side, k: t.skipped ? 'mut' : side === 'BUY' ? 'gain' : side === 'SELL' ? 'loss' : '' },
      number(units(t.qty)), number(price(t.price)), number(money(t.fee)),
      { v: !full && t.skipReason ? <>{status} <em>{t.skipReason}</em></> : status, k: muted },
    ]
    if (full) cells.push({ v: t.skipReason ?? '—', k: 'mut' }, { v: mode, k: 'mut' })
    return { cells }
  })
  return full
    ? <Table label={label} head={[...HEAD, 'Skip reason', 'Mode']} rows={rows} minWidth="980px"
        cols="120px minmax(100px,1.4fr) repeat(5,minmax(76px,1fr)) minmax(90px,1fr) 80px" />
    : <Table label={label} head={HEAD} rows={rows} minWidth="820px"
        cols="120px minmax(120px,1.4fr) repeat(4,minmax(80px,1fr)) minmax(140px,1.4fr)" />
}

import { pct } from '../format.ts'
import { barWidth, fullBar } from '../logic/weights.ts'

export interface Bar {
  coin: string
  weight: number | null // fraction
  target?: number | null // fraction; draws a thin grey bar underneath
  tone?: 'over' | 'enter' // amber or light blue instead of blue
}


/** One horizontal bar per coin. */
export function WeightBars({ rows }: { rows: Bar[] }) {
  const full = fullBar(rows) // one scale for every bar in the list, so they can be compared
  return rows.map((b) => (
    <div className="bar" key={b.coin}>
      <span>{b.coin}</span>
      <span className="tracks" title={b.target === undefined ? undefined : `Target ${pct(b.target)}`}>
        <span className={`now ${b.tone ?? ''}`} style={{ width: barWidth(b.weight, full) }} />
        {b.target !== undefined && <span className="target" style={{ width: barWidth(b.target, full) }} />}
      </span>
      <span className="w">{pct(b.weight)}</span>
    </div>
  ))
}

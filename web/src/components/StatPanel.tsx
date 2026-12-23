import { Reveal } from './Reveal.tsx'

export type Tone = 'gain' | 'loss' | 'amb'
export interface Stat {
  label: string
  value: string
  tone?: Tone
  note?: string // small text under the value, e.g. why there is no value
}

/** Green for a gain, red for a loss, no colour for zero or a missing value. */
export const toneOf = (x: number | null): Tone | undefined => (!x ? undefined : x > 0 ? 'gain' : 'loss')

/** The white panel with columns of label/value figures. */
export function StatPanel({ columns }: { columns: { title?: string; rows: Stat[] }[] }) {
  return (
    <Reveal className="panel">
      {columns.map((col, i) => (
        <div className="col" key={i}>
          {col.title && <span className="mono">{col.title}</span>}
          {col.rows.map((r) => (
            <div className="kv" key={r.label}>
              <span className="k">{r.label}</span>
              <span className={`v ${r.tone ?? ''}`}>{r.value}{r.note && <span className="note">{r.note}</span>}</span>
            </div>
          ))}
        </div>
      ))}
    </Reveal>
  )
}

import type { ReactNode } from 'react'
import { Reveal } from './Reveal.tsx'

/** A block headed "{01} LABEL". `raised` lets a drop-down in it cover the blocks below. */
export function Section({ n, label, raised, children }: { n: number; label: string; raised?: boolean; children: ReactNode }) {
  return (
    <Reveal className={`section ${raised ? 'raised' : ''}`}>
      <div className="sec-head">
        <span className="mono n" aria-hidden="true">{`{${String(n).padStart(2, '0')}}`}</span>
        <h2 className="mono">{label}</h2>
      </div>
      {children}
    </Reveal>
  )
}

/** What a section shows when it has nothing to list. */
export function Empty({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <span>{title}</span>
      {sub && <span className="sub">{sub}</span>}
      {children}
    </div>
  )
}

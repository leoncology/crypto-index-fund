import type { ReactNode } from 'react'

export interface Cell {
  v: ReactNode
  k?: string // CSS class, e.g. "gain", "mut" or "t" (a row's title)
}
export interface Row {
  cells: Cell[]
  kind?: 'hi' | 'total' // highlighted, or the totals row
}

/** A table that scrolls sideways in its own box on a narrow screen.
 *  Text aligns right, except in the first column and the columns listed in `left`. */
export function Table({ label, head, rows, cols, minWidth, left = [], foot }: {
  label: string // read aloud by screen readers
  head: string[]
  rows: Row[]
  cols: string // CSS grid column widths
  minWidth: string
  left?: number[]
  foot?: string
}) {
  const side = (i: number) => (i === 0 || left.includes(i) ? 'left' : '')
  const grid = { gridTemplateColumns: cols }
  return (
    <>
      {/* tabIndex lets keyboard users scroll the box with the arrow keys */}
      <div className="scroll" tabIndex={0} role="region" aria-label={label}>
        <div role="table" aria-label={label} style={{ minWidth }}>
          <div className="row hd" role="row" style={grid}>
            {head.map((h, i) => <span key={i} role="columnheader" className={side(i)}>{h}</span>)}
          </div>
          {rows.map((r, j) => (
            <div key={j} className={`row ${r.kind ?? ''}`} role="row" style={grid}>
              {r.cells.map((c, i) => <span key={i} role="cell" className={`${side(i)} ${c.k ?? ''}`}>{c.v}</span>)}
            </div>
          ))}
        </div>
      </div>
      {foot && <span className="foot-note">{foot}</span>}
    </>
  )
}

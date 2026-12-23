// The scale of the weight bars. No drawing happens here.

const USUAL_FULL = 0.24 // the weight that fills the whole width, as in the mockup

/** The weight a full bar stands for: 24%, or the largest weight or target when one is bigger. */
export function fullBar(rows: { weight: number | null; target?: number | null }[]): number {
  return Math.max(USUAL_FULL, ...rows.flatMap((r) => [r.weight ?? 0, r.target ?? 0]))
}

/** That scale as written in a caption: "24%", or "31.4%" when it is not a whole number. */
export const fullBarText = (full: number) => `${Number((full * 100).toFixed(1))}%` // Number() drops ".0"

/** A bar's width as CSS, kept between 0 and 100%. A missing weight draws nothing. */
export const barWidth = (x: number | null, full: number) =>
  `${Math.min(100, Math.max(0, ((x ?? 0) / full) * 100)).toFixed(1)}%`

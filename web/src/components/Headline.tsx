import { Reveal } from './Reveal.tsx'

/** The large figure at the top of every page. */
export function Headline({ big, change, changeClass = '', period, meta }: {
  big: string
  change?: string
  changeClass?: string // "gain" or "loss"
  period: string
  meta: string
}) {
  return (
    <Reveal className="headline">
      <div className="top">
        <span className="big">{big}</span>
        {change && <span className={`chg ${changeClass}`}>{change}</span>}
      </div>
      <span className="period">{period}</span>
      <span className="meta">{meta}</span>
    </Reveal>
  )
}

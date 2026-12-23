import { useState, type PointerEvent } from 'react'
import { money } from '../format.ts'
import { series, xTicks, type Range } from '../logic/chart.ts'
import { chartPoint, chartRange, HEIGHT, indexAt, plot, WIDTH, type ChartPoint, type Scale } from '../logic/plot.ts'
import { noDataText } from '../logic/texts.ts'
import type { DashboardData } from '../types.ts'
import { Reveal } from './Reveal.tsx'
import { Empty } from './Section.tsx'

const RANGES: Range[] = ['6M', 'YTD', '1Y', '3Y', 'All']
const SCALES: Scale[] = ['Linear', 'Log']
const BTC = '#f7931a'
const SP500 = '#6f86ff'
const GRID = 'rgba(228,233,240,.1)'

/** The value chart. It owns the range, scale and hovered point, and tells the page's headline what
 *  to show through onPoint. */
export function ValueChart({ data, onPoint }: { data: DashboardData; onPoint: (point: ChartPoint) => void }) {
  const [range, setRange] = useState<Range>('All')
  const [scale, setScale] = useState<Scale>('Log')
  const [hover, setHover] = useState<number | null>(null)

  const show = (nextRange: Range, nextHover: number | null) => {
    setRange(nextRange)
    setHover(nextHover)
    onPoint(chartPoint(data, nextRange, nextHover))
  }

  const noData = <Empty title="No data yet" sub={noDataText(data, new Date())} />
  if ((data.values?.length ?? 0) < 2) return <Reveal className="chart">{noData}</Reveal>

  const { rows, base } = chartRange(data, range)
  return (
    <Reveal className="chart">
      <div className="controls">
        <div className="ranges" role="group" aria-label="Range">
          {RANGES.map((r) => (
            <button key={r} type="button" className={`rng ${r === range ? 'on' : ''}`} aria-pressed={r === range}
              onClick={() => show(r, null)}>{r}</button>
          ))}
        </div>
        <div role="group" aria-label="Scale">
          {SCALES.map((s) => (
            <button key={s} type="button" className={`chip ${s === scale ? 'on' : ''}`} aria-pressed={s === scale}
              onClick={() => setScale(s)}>{s}</button>
          ))}
        </div>
      </div>
      {/* a range can hold a single point when months are missing; one point makes no line */}
      {rows.length < 2 ? noData
        : <Plot rows={series(rows, base)} base={base} scale={scale} hover={hover} onHover={(i) => show(range, i)} />}
    </Reveal>
  )
}

function Plot({ rows, base, scale, hover, onHover }: {
  rows: ReturnType<typeof series>
  base: number
  scale: Scale
  hover: number | null
  onHover: (i: number | null) => void
}) {
  const { x, y, ticks } = plot(rows, scale)
  const labels = xTicks(rows.map((r) => r.date))
  const last = rows.length - 1
  const at = rows[hover ?? last]
  const up = rows[last].portfolio >= base // the whole range's change sets the colour, not the hovered point
  const color = up ? '#3dd68c' : '#ff6b6b'
  // "x,y x,y ..." for one line; months without a value are left out
  const line = (key: 'portfolio' | 'btc' | 'sp500') => rows
    .flatMap((r, i) => (r[key] === null ? [] : [`${x(i).toFixed(1)},${y(r[key]).toFixed(1)}`])).join(' ')
  const portfolio = line('portfolio')
  const btc = line('btc') // empty in PAPER, which has no benchmarks
  const sp500 = line('sp500')

  const move = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    const i = indexAt(e.clientX - box.left, box.width, rows.length)
    if (i !== hover) onHover(i) // redraw only when the nearest point changes
  }
  const leave = () => onHover(null)

  return (
    <>
      <div className="plot">
        {/* the box stretches to the page width; non-scaling-stroke keeps the lines from stretching too */}
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img"
          aria-label={btc || sp500 ? 'Portfolio value over time against BTC and S&P 500' : 'Portfolio value over time'}
          onPointerMove={move} onPointerDown={move} onPointerLeave={leave} onPointerCancel={leave}>
          <defs>
            <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={color} stopOpacity=".42" />
              <stop offset="1" stopColor={color} stopOpacity=".02" />
            </linearGradient>
          </defs>
          {ticks.map((t) => <line key={t.label} x1="0" x2={WIDTH} y1={t.y} y2={t.y} stroke={GRID} vectorEffect="non-scaling-stroke" />)}
          {labels.map((t) => <line key={t.i} x1={x(t.i)} x2={x(t.i)} y1="0" y2={HEIGHT} stroke={GRID} vectorEffect="non-scaling-stroke" />)}
          {/* the portfolio line, closed along the bottom edge, makes the filled area */}
          <polygon points={`${portfolio} ${WIDTH},${HEIGHT} 0,${HEIGHT}`} fill="url(#area)" />
          {sp500 && <polyline points={sp500} fill="none" stroke={SP500} strokeWidth="1.25" vectorEffect="non-scaling-stroke" />}
          {btc && <polyline points={btc} fill="none" stroke={BTC} strokeWidth="1.25" vectorEffect="non-scaling-stroke" />}
          <polyline points={portfolio} fill="none" stroke={color} strokeWidth="3.5" strokeLinejoin="round"
            strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1="0" y2={HEIGHT} stroke="#e4e9f0" vectorEffect="non-scaling-stroke" />}
        </svg>
        {/* labels are HTML because text inside the stretched box would be stretched too */}
        {ticks.map((t) => <span key={t.label} className="ylab" style={{ top: Math.max(0, t.y - 10) }}>{t.label}</span>)}
        <div className="xlabs">
          {labels.map((t) => <span key={t.i} style={{ left: `${x(t.i) / 10}%` }}>{t.label}</span>)}
        </div>
      </div>
      <div className="legend">
        <span className={up ? 'gain' : 'loss'}>— Portfolio {money(at.portfolio)}</span>
        {btc && <span style={{ color: BTC }}>— BTC {money(at.btc)}</span>}
        {sp500 && <span style={{ color: SP500 }}>— S&P 500 {money(at.sp500)}</span>}
        {(btc || sp500) && <span className="mut">BTC and S&P 500 start at the portfolio's value</span>}
      </div>
    </>
  )
}

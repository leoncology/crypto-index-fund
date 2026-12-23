import { useState } from 'react'
import { money, pct, signedMoney } from '../format.ts'
import { chartPoint } from '../logic/plot.ts'
import type { DashboardData } from '../types.ts'
import { Headline } from './Headline.tsx'
import { toneOf } from './StatPanel.tsx'
import { ValueChart } from './ValueChart.tsx'

/** The headline and chart that open both Overview and Performance. */
export function ChartHeadline({ data }: { data: DashboardData }) {
  // the chart starts on "All" with nothing hovered, so the headline starts there too
  const [point, setPoint] = useState(() => chartPoint(data, 'All', null))
  const share = point.changePct === null ? '' : ` (${pct(point.changePct, 2, true)})`
  return (
    <>
      <Headline big={money(point.value)} change={point.change === null ? undefined : signedMoney(point.change) + share}
        changeClass={toneOf(point.change)} period={point.period} meta={`${data.mode} · USD`} />
      <ValueChart data={data} onPoint={setPoint} />
    </>
  )
}

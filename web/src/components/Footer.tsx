import { count } from '../format.ts'
import { budgetUsed, isStale, nextRebalance } from '../logic/dates.ts'
import type { Page } from '../logic/routes.ts'
import { disclosure, refreshText } from '../logic/texts.ts'
import { COPYRIGHT, EMAIL, GITHUB_URL, LINKEDIN_URL, OWNER, SCHOOL } from '../owner.ts'
import type { DashboardData } from '../types.ts'

/** Disclosure line, status bar and owner details. Without data only the owner details are shown. */
export function Footer({ data, page }: { data: DashboardData | null; page: Page }) {
  return (
    <>
      {data && (
        <div className="disclosure">
          <span className="lbl">{data.mode}</span>
          <span className="lbl">{disclosure(data, page)}</span>
        </div>
      )}
      <div className="foot">
        {data && <StatusBar data={data} />}
        <div className="owner">
          <div><span className="mono">{OWNER}</span><span>{SCHOOL}</span></div>
          <div>
            <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
            <a href={GITHUB_URL}>GitHub repository</a>
            {LINKEDIN_URL && <a href={LINKEDIN_URL}>LinkedIn</a>}
          </div>
          <span>{COPYRIGHT}</span>
        </div>
      </div>
    </>
  )
}

function StatusBar({ data }: { data: DashboardData }) {
  const { config, status, mode } = data
  const now = new Date()
  const stale = isStale(status.lastRefresh, now, config.staleHours)
  const used = budgetUsed(status, now)
  const over = config.budgetLimit > 0 && used / config.budgetLimit >= config.budgetWarnShare
  return (
    <footer>
      <span className="lbl">Status · <span className={mode === 'LIVE' ? 'loss' : ''}>{mode}</span></span>
      <span className="lbl">Last refresh: <span className={stale ? 'amb' : ''}>
        {refreshText(status.lastRefresh)}{stale && ' (stale)'}</span></span>
      <span className="lbl">Next rebalance {nextRebalance(now, config.rebalanceDay)}</span>
      <span className="lbl push">API budget <span className={over ? 'loss' : ''}>
        {count(used)} / {count(config.budgetLimit)} requests</span></span>
    </footer>
  )
}

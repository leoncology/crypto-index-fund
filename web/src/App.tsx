import { useEffect, useState, type ComponentType } from 'react'
import { Footer } from './components/Footer.tsx'
import { Header } from './components/Header.tsx'
import { Nav } from './components/Nav.tsx'
import { Empty } from './components/Section.tsx'
import { pageFromPath, type Page } from './logic/routes.ts'
import { Holdings } from './pages/Holdings.tsx'
import { NextRebalance } from './pages/NextRebalance.tsx'
import { Overview } from './pages/Overview.tsx'
import { Performance } from './pages/Performance.tsx'
import { TradeLog } from './pages/TradeLog.tsx'
import { TABS } from './tabs.ts'
import type { DashboardData } from './types.ts'

const PAGES: Record<Page, ComponentType<{ data: DashboardData }>> = {
  overview: Overview, holdings: Holdings, performance: Performance, 'trade-log': TradeLog, 'next-rebalance': NextRebalance,
}

/** The site's only network call. */
async function loadData(): Promise<DashboardData> {
  // no-cache: ask the server whether the file changed, so a new deploy shows up at once.
  // The timeout turns a server that never answers into an error message.
  const reply = await fetch('/data.json', { cache: 'no-cache', signal: AbortSignal.timeout(30_000) })
  if (!reply.ok) throw new Error(`data.json: HTTP ${reply.status}`)
  return reply.json()
}

export function App() {
  const [page, setPage] = useState<Page>(() => pageFromPath(location.pathname))
  const [data, setData] = useState<DashboardData | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    loadData().then(setData, () => setFailed(true))
  }, [])

  useEffect(() => {
    // The browser's Back and Forward buttons change the address without loading a page
    const onBack = () => setPage(pageFromPath(location.pathname))
    window.addEventListener('popstate', onBack)
    return () => window.removeEventListener('popstate', onBack)
  }, [])

  const tab = TABS.find((t) => t.page === page)!
  useEffect(() => {
    document.title = `${tab.title} · Crypto Trading Strategy`
  }, [tab])

  const go = (next: Page) => {
    // clicking the current page adds no extra step to the Back button
    if (location.pathname !== `/${next}`) history.pushState(null, '', `/${next}`)
    setPage(next)
    window.scrollTo(0, 0)
  }

  return <Frame page={page} go={go} data={data} failed={failed} />
}

/** Everything on screen for one page. Kept apart from App so it can be drawn without a browser. */
export function Frame({ page, go, data, failed }: {
  page: Page
  go: (page: Page) => void
  data: DashboardData | null
  failed: boolean
}) {
  const tab = TABS.find((t) => t.page === page)!
  const Body = PAGES[page]
  return (
    <div className="r">
      <Nav page={page} go={go} />
      <Header title={tab.title} about={tab.about}
        notice={page === 'next-rebalance' ? 'Preview. Nothing has been traded. This dashboard cannot place orders.' : undefined} />
      <main>
        {/* the key makes React start every page fresh, so filters and the rise-in do not carry over */}
        {data ? <Body key={page} data={data} />
          : <div role="status"><Empty title={failed ? 'The dashboard data could not be loaded.' : 'Loading'} /></div>}
        <Footer data={data} page={page} />
      </main>
    </div>
  )
}

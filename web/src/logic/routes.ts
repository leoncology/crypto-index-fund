// Which page an address shows.

const PAGES = ['overview', 'holdings', 'performance', 'trade-log', 'next-rebalance'] as const

export type Page = (typeof PAGES)[number]

/** "/trade-log" opens the trade log; "/" and any unknown address open the overview. */
export function pageFromPath(path: string): Page {
  const name = path.replace(/^\/|\/$/g, '') // drop the leading and trailing slash
  return PAGES.find((p) => p === name) ?? 'overview'
}

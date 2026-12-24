// The five pages in menu order, with the line under each title (wording from the approved mockup).
import type { Page } from './logic/routes.ts'

export const TABS: { page: Page; title: string; about: string }[] = [
  { page: 'overview', title: 'Overview', about: 'How the monthly 10-coin strategy has done since it started with $100, and what it holds now.' },
  { page: 'holdings', title: 'Holdings', about: 'The 10 coins picked on trading turnover and market cap, none above 20% at rebalance, and how far each has drifted from target.' },
  { page: 'performance', title: 'Performance', about: 'Tests whether picking and weighting coins beats just holding Bitcoin or the S&P 500.' },
  { page: 'trade-log', title: 'Trade log', about: 'Every order from the monthly rebalances, including those skipped for being under $2 or the venue minimum.' },
  { page: 'next-rebalance', title: 'Next rebalance', about: 'What the rules would trade on the 1st: 10 of the 30 largest eligible coins, keeping a current one while it ranks 15th or better.' },
]

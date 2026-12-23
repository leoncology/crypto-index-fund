// The shape of web/public/data.json, written by dashboard/export.py. Dates are "YYYY-MM-DD" text
// and every missing value is null.

export type Mode = 'BACKTEST' | 'PAPER' | 'LIVE'

export interface DashboardConfig {
  backtestStart: string
  paperStartCash: number
  portfolioSize: number
  driftDefault: number // percentage points
  driftOptions: number[]
  rebalanceDay: number
  budgetLimit: number
  budgetWarnShare: number // 0.9 = warn at 90% of the budget
  staleHours: number
}

export interface Status {
  lastRefresh: string | null // full timestamp, e.g. "2026-12-01T18:02:07+00:00"
  budgetUsed: number
  budgetMonth: string // "YYYY-MM" the count belongs to
}

// One month-end row exactly as stored in the file: [date, portfolio, btc, sp500]
export type ValueTuple = [date: string, portfolio: number, btc: number | null, sp500: number | null]

// The same row with names, which the chart functions use (see toValueRows in logic/chart.ts)
export interface ValueRow {
  date: string
  portfolio: number
  btc: number | null // null in PAPER
  sp500: number | null // null in PAPER
}

export interface SeriesValues {
  portfolio: number
  btc: number | null
  sp500: number | null
}

export interface Metrics {
  totalReturn: number | null // fraction: 0.25 = 25%
  cagr: number | null
  maxDrawdown: number | null // negative fraction
}

export interface MonthlyYear {
  year: number
  months: (number | null)[] // 12 entries, January first; null = month not covered
  total: number | null
}

export interface HoldingRow {
  coin: string
  units: number | null
  valueUsd: number | null
  weight: number | null // fraction
  targetWeight: number | null // fraction
  driftPp: number | null // percentage points
  isCash: boolean
}

export interface Holdings {
  asOf: string | null
  targetDate: string | null // rebalance the targets came from
  rows: HoldingRow[] // file order
}

export interface Trade {
  date: string
  coin: string
  side: string | null // raw file text, e.g. "buy"
  qty: number | null
  price: number | null
  fee: number | null
  status: string | null // raw file text, e.g. "filled" or "intended"
  skipReason: string | null
  skipped: boolean
  executed: boolean // counts toward fees paid
}

export interface PreviewRow {
  coin: string
  action: string | null
  currentWeight: number | null
  targetWeight: number | null
  tradeUsd: number | null
  estFeeUsd: number | null
}

export interface Preview {
  date: string | null // null on a build without the paper universe files
  startValue: number | null
  rows: PreviewRow[]
}

export interface DashboardData {
  mode: Mode
  dataTo: string | null
  config: DashboardConfig
  status: Status
  values: ValueTuple[] | null // values, firstValue and lastValue are null together
  firstValue: SeriesValues | null
  lastValue: SeriesValues | null
  metrics: Record<'portfolio' | 'btc' | 'sp500', Metrics> | null // BACKTEST only
  paperDrawdown: number | null // PAPER only
  paperTotalReturn: number | null // PAPER only: last value / starting cash - 1
  feesPaid: number
  monthly: MonthlyYear[] | null // BACKTEST only
  holdings: Holdings | null
  trades: Trade[] | null // file order (oldest first)
  preview: Preview | null
}

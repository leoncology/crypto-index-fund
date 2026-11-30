# Backtest Rules

## Period
Start date = earliest date the coverage test supports (`02_data_sources.md`). Data begins 12 months earlier for seasoning. Monthly rebalance, $100 starting capital.

## Holdout
- Last 12 months are untouched out-of-sample. Never tune on them.
- Tuning and regime sub-periods use data before the holdout: 2020-21, 2022, 2023 to Oct 2025 (only where data exists).
- Run the holdout once, at the end.

## Biases to control
- **Lookahead:** decisions use the prior-day close (UTC). Trades execute on the 1st at that day's price.
- **Survivorship:** include coins later delisted or collapsed (LUNA, FTT). Use point-in-time rankings, not today's list.
- **Venue availability:** only coins with a Coinbase USD pair on that date. Otherwise results are fiction.
- **Data snooping:** each added factor or threshold raises overfitting risk. Log everything in `results_log.md`.

## Costs
- Fees (Coinbase Advanced entry tier; verify in the order preview): maker 0.50%, taker 0.90%.
- Base case: taker 0.90% on all traded notional. Sensitivity: maker 0.50%.
- Slippage placeholder: 0.10% large coins, 0.30% smaller. Unverified.
- Costs apply to traded notional only.
- Apply the $2 minimum-trade rule. Skipped dollars stay in cash.

## Metrics
CAGR, annualized volatility, Sharpe, Sortino, max drawdown and recovery time, monthly turnover, % months beating BTC, beta to BTC and the S&P 500.

## Required comparisons
BTC buy-and-hold, equal-weight top 10, S&P 500.

## Sanity checks before trusting results
- Does the edge vanish at 2x costs?
- Does it depend on 1 or 2 coins?
- Does it hold in the holdout?
- Too good? Assume a bug first.

# MVP Dashboard (FINAL STEP: build only after the algorithm, backtest, and paper trading work)

## Purpose
One local page to monitor holdings, returns, trades, and the next rebalance. Read-only monitoring. It never places orders.

## Form
- Local Streamlit app (`streamlit run app.py`). Runs on your computer only. Do not expose it to the internet.
- `streamlit` is allowed for this step only. Install it then. Check it supports Python 3.12 first.
- Data comes from CSV files the pipeline already writes. The app reads CSVs; it does not call exchanges on every page click.

## Refresh
- Manual. A "Refresh data" button in the app runs the same data pull and scoring scripts as the command line.
- Respect `DRY_RUN` and `MAX_API_CALLS` from `config.py`. Show planned call count and ask for confirmation before any real pull.
- Cache loaded CSVs. Re-read only after a refresh.
- Show API budget used this month from `logs/api_calls.csv` (Blockworks limit: 2,500 requests/month).

## Pages
1. **Overview.** Portfolio value, total return, return vs BTC and vs S&P 500, max drawdown, fees paid to date, cash %, mode badge (BACKTEST / PAPER / LIVE), last refresh time, next rebalance date.
2. **Holdings.** Coin, units, USD value, current weight, target weight, drift. Highlight drift above a threshold (set in config).
3. **Performance.** Portfolio value vs BTC buy-and-hold vs S&P 500, rebased to $100. Monthly return table.
4. **Trade log.** Every order, fill price, fee, and skipped trade (with reason: under $2, below venue minimum). Filter by date and coin.
5. **Next rebalance preview.** Coins entering and leaving, new target weights, planned trades and estimated fees. Display only. Execution stays in the `execution/` module with manual approval.

## Input files (schema fixed before building; created by earlier steps)
| File | Contents |
|---|---|
| `results/portfolio_value.csv` | date, portfolio_value_usd, btc_value_usd, sp500_value_usd |
| `results/holdings.csv` | date, coin, units, price_usd, value_usd, weight, target_weight |
| `results/trades.csv` | timestamp, coin, side, qty, price_usd, fee_usd, status, skip_reason, mode |
| `results/rebalance_preview.csv` | coin, action (enter/exit/hold), current_weight, target_weight, trade_usd |
| `logs/api_calls.csv` | time, endpoint, cached, source |

## Safety rules
- Never display, log, or store API keys in the app.
- Any key used to read balances is read-only or trade-only with withdrawals disabled. Confirm which Coinbase permission level supplies balance reads.
- Always show the mode badge so paper and live are never confused.
- No "place orders" button in the MVP.

## Build order (one module per chat)
11a. Overview page from a sample `portfolio_value.csv`.
11b. Holdings page.
11c. Performance chart with benchmarks.
11d. Trade log page.
11e. Rebalance preview page.
11f. Refresh button wired to the existing scripts, with the call-count confirmation.

## Deferred (not in MVP)
Daily scheduled refresh, alerts, an approve-and-trade button, and a deployed or multi-user version.

## Done means
You run one command, see current holdings, returns vs benchmarks, every trade with fees, and next month's planned trades, with no code edits.

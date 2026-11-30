# Decisions Log

## Decided (2026-11-10)
| Decision | Answer |
|---|---|
| Capital | $100 trading capital only |
| Portfolio size | Top 10 |
| Rebalance | Monthly |
| Venue | Coinbase Advanced only |
| Frequency metric | Turnover (30-day avg volume / market cap) |
| Exclusions | Stablecoins and wrapped/staked. BTC and ETH stay in |
| Weighting | Score-weighted, rescaled (score minus lowest in top 10, plus FLOOR 5), 20% cap |
| Holdout | Last 12 months untouched; no 2025+ sub-period test |
| Buffer | Hold incumbents if rank <= 15 |
| Claude plan | Pro |
| Deferred | Correlation filter, vol-adjusted weighting, active addresses |
| MVP | Local Streamlit dashboard, final step. Manual refresh (button inside the app). Views: holdings vs target, value vs BTC and S&P 500, trade log + fees, next rebalance preview |

## Still open
| # | Question | Working default |
|---|---|---|
| 1 | Backtest start date | Set by the Blockworks/Allium coverage test. Not 2020 or 2022 until tested |
| 2 | Blockworks depth and fields | Untested |
| 3 | Allium coverage | Untested |
| 4 | Minimum volume threshold | Set after first data pull |
| 5 | FLOOR = 5 in score-weighting | My assumption. Change in config |
| 6 | $2 minimum trade | My assumption. Compare against Coinbase `quote_min_size` |
| 7 | Entry-tier fees 0.50% / 0.90% | From secondary sources. Verify in order preview |
| 8 | S&P 500 benchmark source | FRED CSV or manual download. Untested |
| 9 | Historical top-100 lists | May need rebuilding from daily market caps |
| 10 | Does "defer the filter" cover all 3 modules? | Treated as yes: correlation filter, vol-adjusted weighting, active addresses |
| 11 | MVP refresh button scope | Pulls data and recomputes only. No order placement |
| 12 | Coinbase key permission for balance reads | Unverified. Must keep withdrawals disabled |
| 13 | Streamlit support for Python 3.12 | Verify at install time |

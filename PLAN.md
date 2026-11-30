# Plan to finish the crypto index fund (written 2026-11-13)

This file is the full plan. Each task below is done by one worker who has seen nothing else. Read "Background" and "Rules for every worker" first, then only your own task.

## Background

Leon is building a rules-based crypto index fund in Python with $100 of his own money. It holds the 10 highest-scoring eligible coins, rebalances monthly, and would trade on Coinbase Advanced only. The flow is: data, backtest, paper trade, dashboard. Leon is new to Python and crypto, so code must be heavily commented in plain English.

The spec lives in `.md/` (read the files your task names; never edit them). `HANDOFF.md` holds the current state. The project root is `C:\Crypto_Trader`.

Done so far (2026-11-10): the data coverage test.
- `config.py`: DRY_RUN, MAX_API_CALLS, SLEEP_SECONDS, folder paths.
- `data/api_helper.py`: `ApiClient(source, max_calls, dry_run)` with cached GET/POST, call cap, 429 backoff, logging to `logs/api_calls.csv`. Use it for every API call.
- `data/test_coinbase.py`, `data/test_blockworks.py`: working examples of both APIs. Copy their request shapes.
- `results/coverage_report.md`: what the test found.

Facts found by the coverage test:
- Blockworks base URL is `https://api.blockworks.com/query/...`, header `X-Blockworks-API-Key`. The old `/v1` API returns 401. Do not use it.
- Daily history models: `asset-price` (OHLC plus USD volume), `asset-marketcap` (circulating market cap and FDV), `asset-supply` (circulating and total). URL shape: `/query/timeseries/<model>/1d`.
- Limits: 10 coins per batch, 9,000 points per request. `bounds=true` returns only the first and last point. How a request over 9,000 points pages is untested, so never plan a request over 9,000 points.
- `/query/tabular/assets` has current rank and the stablecoin and wrapped flags (`isStablecoin`, `isWrappedAsset`). It has no historical ranks, so historical rankings are rebuilt from daily market caps.
- Crashed coins are kept: LUNC and FTT have full history.
- Market cap starts around 2019-06-22 across coins.
- Coinbase: `quote_min_size` is $1. Use the first candle date as the listing date (`new_at` is unreliable). Coinbase only lists current products, so whether a delisted coin had a Coinbase pair in the past is unknown. This is a known survivorship gap; state it in reports.
- The existing Coinbase test walks backward and stops at the first empty window, which gave a wrong first date for XRP (2023-07-13, because XRP was suspended 2021-23). The new listing pull must not stop at a gap.
- The Blockworks account is shared with Leon's team. 429s are possible. 7 Blockworks requests were used in November 2026. Count only rows with an HTTP status in `logs/api_calls.csv`, not `dry_run` rows.

Decisions that differ from the spec files (these win):
1. **Decision B:** on each rebalance date, after all screens, keep only the top 30 coins by market cap. Scoring ranks within those coins (N ≤ 30). This departs from `01_strategy_scoring_model.md`.
2. **Dates:** backtest start 2020-07-01. Data starts 2019-07-01 for 12 months of seasoning. Backtest end 2026-10-31. The holdout is the last 12 months: 2025-11-01 to 2026-10-31.
3. `.gitignore` ignores `data/raw/` and `data/clean/`, not `data/`.
4. Allium is skipped.

## Rules for every worker

- Python: `.\.venv\Scripts\python.exe`. Python 3.12. Libraries: pandas, numpy, requests, python-dotenv, matplotlib only. CSV files only. Do not install anything (Task 10 alone may install `streamlit`).
- Comment every non-obvious line in plain English.
- All weights, caps, thresholds, dates and toggles live in `config.py`, never in logic.
- Keys: never print, log or ask for API keys. Load them with `os.getenv` from `.env`. Never read or show `.env`.
- No trading code. No authenticated Coinbase calls. Public Coinbase market endpoints are fine.
- **Blockworks: dry run only.** Run scripts that touch Blockworks with DRY_RUN on, report the planned call count, and stop. Make real Blockworks calls only if your task brief says Leon has already said yes, and then only up to the count stated.
- Never edit files in `.md/`. If the spec conflicts with this plan, this plan wins; if something else conflicts, stop and report it.
- State assumptions at the top of any backtest code. Flag lookahead bias, survivorship bias and missing fees wherever they could apply.
- Point-in-time only: a decision on a date uses only data up to the prior-day close (UTC).
- Do only your task. Do not start the next one.
- When done, update `HANDOFF.md` (State, Files, Next) and report back: files made, the command to run each, the last lines of real output, any open problem, and anything you assumed.

## Tasks

### Task 1: config and data pull scripts
1. Add to `config.py`: `DATA_START = "2019-07-01"`, `BACKTEST_START = "2020-07-01"`, `BACKTEST_END = "2026-10-31"` as fixed dates so cache keys never change. Also add every setting listed in `.md/03_engineering_architecture.md` under "config.py holds": score weights 50/50, universe pool size 100, scoring pool size 30 (Decision B), portfolio size 10, buffer rank 15, weight FLOOR 5, cap 20%, min trade $2, rebalance day 1, fees maker 0.50% and taker 0.90%, slippage 0.10% large coins and 0.30% smaller, holdout months 12, seasoning months 12, volume window 30 days, starting capital $100, minimum 30-day average daily USD volume (set to `None` for now; Leon sets it after the data pull), module toggles all OFF.
2. Write `data/pull_coinbase_listings.py`: for every Coinbase USD product (public endpoints), get the first candle date and `quote_min_size`. Check every window back to 2015 instead of stopping at the first empty one. Save `data/clean/coinbase_listings.csv`. These calls are public and free: run it for real.
3. Write `data/pull_blockworks_history.py`. It pulls, for 2019-07-01 to 2026-10-31:
   - daily market cap (`asset-marketcap`) for a broad candidate set: today's top 400 by rank from `/query/tabular/assets`, plus LUNC and FTT if they are not already in it;
   - daily price and USD volume (`asset-price`) and supply (`asset-supply`) only for candidates that are not stablecoins, not wrapped, and have a Coinbase USD pair in `coinbase_listings.csv`.
   Size each batch so no request exceeds 9,000 points. Fetch one small request first, then the full history. Run it in DRY RUN only and report the exact planned call count per model. Then stop.

### Task 2: real pull, clean tables, quality checks (only after Leon's yes)
Run the Task 1 Blockworks pull for real. Build long-format CSVs in `data/clean/`: `marketcap_daily.csv`, `prices_daily.csv`, `supply_daily.csv`, and `assets.csv` (asset ID, symbol, name, flags). Run the quality checks from `.md/02_data_sources.md`: no missing days, no zero or negative prices, market cap approximately equals price times circulating supply, extreme one-day moves flagged. Write `results/data_quality_report.md`. Check that market-cap coverage is broad from 2019-07, which the 2020-07-01 start depends on.

### Task 3: monthly universe
Write `universe/build_universe.py`. For the 1st of each month from 2020-07-01 to 2026-10-01, using the prior-day close, apply the screens from `.md/01_strategy_fund_spec.md` in order:
1. top 100 by circulating market cap;
2. drop stablecoins and wrapped/staked tokens (BTC and ETH stay);
3. keep coins whose Coinbase first candle date is on or before that date;
4. keep coins with 12+ months of history in the Blockworks data;
5. keep coins above the minimum 30-day average daily USD volume from config (skip this screen while it is `None`);
6. keep the top 30 by market cap (Decision B).
Save `data/clean/universe_monthly.csv` with one row per date and coin and a column per screen. Also save a table of how 30-day average volume is distributed across coins that pass screens 1 to 4, so Leon can choose the threshold.

### Task 4: scoring, selection, weights
Pure functions, no API calls, driven by config.
- `scoring/score.py`: per `.md/01_strategy_scoring_model.md`. Turnover = 30-day average daily USD volume / market cap. `factor_score = 1 + 99 * (N - rank) / (N - 1)`. `composite = 0.50 * turnover_score + 0.50 * mcap_score`. Ties broken by higher market cap. N is the coins in the universe on that date (≤ 30).
- `weights/weights.py`: selection with buffer and score-weighting per `.md/01_strategy_fund_spec.md`: incumbents with rank ≤ 15 are kept; more than 10 qualifying incumbents, keep the 10 highest scores; fewer than 10, fill with the highest-ranked non-incumbents; if N < 10 hold N and leave the rest in USD. `raw_i = (score_i - lowest_score_in_top10) + FLOOR`, `w_i = raw_i / sum(raw)`, cap 20%, redistribute the excess pro rata to uncapped coins, repeat until none exceeds the cap.
- Tests as plain Python scripts with `assert` (no pytest): scoring on a tiny hand-made table; weights sum to 100%, none above 20%, floor respected; buffer cases.

### Task 5: backtest engine
Write `backtest/run_backtest.py` per `.md/04_backtest_rules.md`. Monthly loop, $100 start. Decide on the 1st using the prior-day close; execute on the 1st at that day's price. Base case costs: taker 0.90% on all traded notional plus slippage, on traded notional only. Skip any trade under $2 or under the venue minimum (`quote_min_size`); skipped dollars stay in USD cash. A held coin that leaves the universe is sold at the next rebalance. Benchmarks: BTC buy-and-hold, equal-weight top 10 (the 10 largest coins by market cap in the same eligible pool on each rebalance date, equally weighted), S&P 500 (FRED series SP500 via `requests` CSV download; index level, not total return; untested, so test it). Write the output files with the exact columns in `.md/06_mvp_dashboard.md`: `results/portfolio_value.csv`, `results/holdings.csv`, `results/trades.csv` (mode BACKTEST). The script takes an end date and by default stops at 2025-10-31. **Do not run it on the holdout (2025-11-01 onward).**

### Task 6: metrics, charts, sanity checks
Write `backtest/metrics.py` and a report script. Metrics: CAGR, annualized volatility, Sharpe, Sortino, max drawdown and recovery time, monthly turnover, % months beating BTC, beta to BTC and the S&P 500. Sub-periods: 2020-21, 2022, 2023 to Oct 2025. Sensitivity: maker 0.50%. Sanity checks: does the edge vanish at 2x costs; does it depend on 1 or 2 coins. Charts with matplotlib into `results/`. Log the run in `results_log.md`. Holdout stays untouched.

### Task 7: research modules (only if Leon says so after Task 6)
Per `.md/01_strategy_research_modules.md`: momentum, volatility-adjusted weighting, correlation filter. Each a toggle in `config.py`, OFF by default, tested one at a time against baseline, on data before the holdout only, logged in `results_log.md`. Active addresses is skipped (no data).

### Task 8: holdout run (once, at the end)
Run the final configuration on 2025-11-01 to 2026-10-31 once. Report the same metrics. No tuning after.

### Task 9: paper trading
Write `paper/run_rebalance.py`. On the 1st of a month it uses the latest cached data to score, pick and weight, then writes `results/rebalance_preview.csv` and appends intended trades to `results/trades.csv` with mode PAPER. It places no orders and makes no authenticated calls. Any fresh Blockworks pull it needs goes through DRY_RUN and a printed call count first.

### Task 10: dashboard
Build the local Streamlit app per `.md/06_mvp_dashboard.md`, steps 11a to 11f. Read-only. No "place orders" button. Check that `streamlit` supports Python 3.12 before installing it.

### Not in this plan
Live trading (spec build step 10). The project rules forbid trading code and authenticated Coinbase calls.

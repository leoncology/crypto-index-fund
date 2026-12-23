# Handoff (updated 2026-11-14)

## State
Tasks 1 and 2 of `PLAN.md` are DONE.
- The real Blockworks pull is finished and fully cached.
- The clean tables are built and `results/data_quality_report.md` is written.

Task 3 (monthly universe) is DONE on real data, rerun 2026-11-14 with the $10M volume floor and the four staked tokens excluded.
Task 4 (scoring, selection, weights) is DONE and has now run on real data inside the backtest.
Task 5 (backtest engine) is DONE. The baseline ran on real data for 2020-07-01 to 2025-10-31. It needed no engine fixes.
Task 6 is DONE except the charts. `backtest/report.py` writes the metrics tables, both sensitivity runs, the coin-dependence check and `results/backtest_report.md`. The charts are skipped because **matplotlib is not installed in `.venv`**, and workers may not install packages.
The baseline is logged in `results_log.md`.
Task 8 (holdout) is DONE (2026-11-14): run ONCE, on Leon's instruction, for the baseline and inverse-vol weights (60d), each as one continuous run 2020-07-01 to 2026-10-31. Both match their pre-holdout runs exactly to 2025-10-31. Holdout year (2025-11-01 to 2026-10-31, $100 at 2025-10-31): baseline $68.19, inverse-vol $56.23, equal-weight $63.18, BTC $70.70, S&P 500 $110.82. **Neither shows an edge**; inverse-vol fails the holdout test. Full period: baseline $167.10, inverse-vol $188.59, equal-weight $202.74, BTC $830.53. Do not run the holdout again or tune on it. Details: `results/holdout_report.md`, runs 11-12 in `results_log.md`.
Task 7 (research modules) is DONE on pre-holdout data (2026-11-14). Nine variants, one module each, against the baseline; all modules stay OFF in `config.py`. Only inverse-volatility weights (60d) beat the baseline in all three sub-periods ($335.37 vs $245.05), within noise (t = 0.56) and not clearly above equal-weight ($320.86). Momentum as a factor hurt 2022; the momentum filter cut 2022 losses but lost in 2023-25; the correlation filter lost overall. Details: `results/modules_report.md`, runs 2-10 in `results_log.md`.
Task 9 (paper trading) is DONE as code and tested offline. No paper rebalance has been logged yet; the paper portfolio is still $100 cash. One real preview ran for 2026-11-01 (no `--log`); it picked NEAR, HYPE, ZEC, SOL, SUI, UNI, ETH, PEPE, ADA, DOGE (19.3% down to 4.1%), est. fees $0.89. This is a preview of the rules' picks, not a holdout backtest. The data update script ran in DRY RUN only: 55 calls (40 market cap + 15 price) through 2026-11-13, about 2.2 hours at 25 calls/hour. Zero real Blockworks calls.
Task 10 (dashboard) is DONE (2026-11-14): local, read-only Streamlit app built to the design in `dashboard_design/`. Run `.\.venv\Scripts\python.exe -m streamlit run app.py` (binds to localhost). All five pages were checked in a browser in BACKTEST, PAPER and LIVE mode with no errors in the Streamlit log. The Refresh dialog was tested on the dry-run and Cancel paths only; no real pull was made. Real pulls from the app are blocked while `DRY_RUN = True` and while the plan (55 calls) is over `MAX_API_CALLS = 20` (see Open questions).
Dashboard React redesign (2026-12-23, branch `dashboard-react`): the hosted site is now a static React site (`web/`) fed by `dashboard/export.py`; see "React dashboard" under Files. The Streamlit app stays as the local tool, including "Refresh data". Merged into main and deployed on 2026-12-23 after the preview passed a browser check.
Baseline result: the strategy turned $100 into $245.05. Equal-weight top 10 reached $320.86, BTC buy-and-hold $1,174.68 and the S&P 500 $220.63. The strategy shows no edge over the simple crypto benchmarks.
- 2026-11-14: Blockworks data update run for real (55 calls, data now through 2026-11-13; 274 successful Blockworks requests in November 2026). Clean tables rebuilt. First paper month logged: 2026-11-01, 10 intended buys, mode PAPER, state in results/paper/. Next paper rebalance: 2026-12-01 (needs another data update, about 55 calls).

2026-11-14: Leon allowed trading code and authenticated Coinbase calls (see CLAUDE.md: Leon runs live orders himself, Claude never does). Installed `coinbase-advanced-py` 1.8.4 (Leon's yes). Chosen: post-only limit orders. New `live/check_connection.py` (read-only key and balance check, env vars `COINBASE_API_KEY`, `COINBASE_API_SECRET`); not yet run. Next: Leon creates a View + Trade key (no Transfer), puts it in `.env`, runs the check; then build `live/run_live_rebalance.py` (dry run by default, typed approval before orders, cancel unfilled after a set time, log fills as LIVE).

2026-11-17: Live fund size is now any amount: the fund's cash = all USD available in Coinbase on each run (deposits join the fund, logged as `cash_added_usd` in `results/live/rebalance_log.csv`). `LIVE_STARTING_CASH_USD` removed; `LIVE_MAX_ORDER_USD = 30` replaced by `LIVE_MAX_ORDER_SHARE = 0.35` (of fund value). Fake-exchange test with $20: 5 coins bought, $6.40 stays USD (weights under $2 skipped). Leon plans to deposit about $20 first.

2026-11-14: Key check passed for Leon (`CONNECTION OK`, ECDSA key). New `live/run_live_rebalance.py` (dry run by default; `--live` needs the typed words PLACE ORDERS; post-only limit orders, sells then buys, cancels unfilled after `LIVE_ORDER_WAIT_MINUTES = 10`, logs real fills as mode LIVE, state in `results/live/`, safety stop `LIVE_MAX_ORDER_USD = 30`). `tests/test_live_rebalance.py` passes with a fake exchange. NOT yet run against Coinbase, not even as a dry run. Claude must never run it with `--live`. Next: Leon runs the dry run and checks the list; then wire the dashboard's LIVE mode to `results/live/` (it shows nothing for LIVE today).

2026-11-14: `DASHBOARD_MODE = "PAPER"`. New `paper/monthly_run.py` chains data update, clean rebuild and `run_rebalance.py --log` in one command (dry run by default; `--real` pulls; stops over `AUTO_REBALANCE_MAX_CALLS = 80` or the monthly budget; skips a month already logged). Scheduled task `monthly-paper-rebalance` runs it with `--real` on the 1st at 9:00 AM local time; Leon gave a standing yes for that script only. Tested with 0 planned calls in scratch folders; the real-pull path through this script is untested until 2026-12-01.

## Files
- `config.py`: DRY_RUN, MAX_API_CALLS, SLEEP_SECONDS, folder paths. It also holds the fixed dates (DATA_START 2019-07-01, BACKTEST_START 2020-07-01, BACKTEST_END 2026-10-31), the universe, scoring, weight, fee, slippage and toggle settings, and the data-pull settings. Added 2026-11-14:
  - Backtest: SLIPPAGE_LARGE_MAX_RANK 10, PRE_HOLDOUT_END 2025-10-31, COST_MULTIPLIER 1.0, EXECUTION_PRICE_FIELD "close", EQUAL_WEIGHT_SIZE 10, BTC_SYMBOL, SP500_FRED_URL, SP500_FILE.
  - Metrics: RISK_FREE_RATE 0.0, SP500_TRADING_DAYS_PER_YEAR 252, SUB_PERIODS.
  - Universe: UNIVERSE_ALWAYS_KEEP_SYMBOLS ["BTC", "ETH"], UNIVERSE_EXCLUDE_SYMBOLS ["MSOL", "cbeth", "jitosol", "lseth"] (compared in upper case), VOLUME_DIST_THRESHOLDS.
  - MIN_AVG_DAILY_VOLUME_USD = 10_000_000 (Leon's choice).
- `data/api_helper.py`: `ApiClient(source, max_calls, dry_run)` with cached GET/POST, a call cap, 429 backoff, and logging to `logs/api_calls.csv`.
- `data/pull_coinbase_listings.py`: first candle date and `quote_min_size` for every Coinbase USD product. It walks forward from 2015-01-01 in 350-day windows, so trading gaps can't fool it. Writes `data/clean/coinbase_listings.csv`.
- `data/pull_blockworks_history.py`: daily market cap (top 400 plus LUNC and FTT), and price and supply (non-stable, non-wrapped coins with a Coinbase pair), for 2019-07-01 to 2026-10-31. Batches are 10 coins by 900 days, at most 9,000 points each.
- `data/build_clean_tables.py`: reads the cache only (its call cap is 0, so it can never make a call). It writes `data/clean/assets.csv`, `marketcap_daily.csv`, `prices_daily.csv` and `supply_daily.csv` in long format, keyed by asset ID, with a symbol column.
- `data/quality_checks.py`: checks missing days, zero or negative prices, market cap against price times supply (5% tolerance), one-day moves over 50%, and coverage on 2019-07-01 and 2020-06-30. Writes `results/data_quality_report.md`. Its thresholds live in `config.py` (`QC_*`).
- `data/test_coinbase.py`, `data/blockworks_ping.py`, `data/test_blockworks.py`: the coverage test.
- `data/clean/sp500_fred.csv`: FRED SP500, downloaded once on 2026-11-14. It has 2,514 trading days from 2016-11-14 to 2026-11-13. This is the index level, not total return.
- `results/coverage_report.md`, `results/coinbase_coverage.csv`, `results/blockworks_coverage.csv`
- `universe/build_universe.py`: applies screens 1-6 on the 1st of each month using prior-day data. Writes `data/clean/universe_monthly.csv`, with one row per date and coin, one column per screen, and an `in_universe` flag. It also writes `universe_volume_distribution.csv`. Options: `--clean-dir`, `--out-dir`, `--start`, `--end`, `--min-volume`.
- `scoring/score.py`: `score_universe(universe)` takes `asset_id, market_cap, avg_volume_30d` for one date; adds turnover, factor ranks/scores, `composite`, `rank`. Test: `.\.venv\Scripts\python.exe scoring\test_score.py`.
- `weights/weights.py`: `select_holdings(scored, incumbents)`, `score_weights(selected)` -> `(weights_table, cash_weight)`, `cap_weights(raw, cap)`, `target_weights(scored, incumbents)`. Under 5 coins each sits at 20% and the rest is USD cash. Test: `.\.venv\Scripts\python.exe weights\test_weights.py`.
- `backtest/run_backtest.py`: the monthly loop.
  - Decides on the 1st with data up to the prior day's close, and trades at the close of the 1st.
  - Costs: taker 0.90% plus slippage on traded notional. Slippage is 0.10% when the coin's market-cap rank is 10 or better, 0.30% otherwise.
  - Trades under $2 or under the venue minimum are skipped.
  - Benchmarks: BTC buy-and-hold, equal-weight top 10, and the S&P 500.
  - Writes `portfolio_value.csv`, `holdings.csv`, `trades.csv` (mode BACKTEST) and `equal_weight_value.csv`.
  - The value files start with a $100 row dated the day before the start.
  - It refuses to run past 2025-10-31 without `--holdout`.
  - Its assumptions (A1-A13) are at the top of the file, and the input column names are in one block below them.
- `backtest/metrics.py`: CAGR, volatility, Sharpe, Sortino, max drawdown and recovery, monthly turnover, % months beating BTC, beta to BTC and the S&P 500, and sub-periods. Test: `.\.venv\Scripts\python.exe backtest\test_metrics.py`.
- `backtest/report.py`: what it does, in order:
  - Calls `compute_all_metrics` with `start=config.BACKTEST_START` for the four lines, over the full period and each sub-period.
  - Reruns the engine into `results/maker` (fee 0.50%) and `results/costs_2x`.
  - Attributes profit to each coin, then reruns without the top 1 and top 2 coins (`results/coin_dependence/`).
  - Draws the charts, if matplotlib exists.
  - Writes `results/backtest_report.md`, `metrics_table.csv` and `coin_contributions.csv`.
  - Run: `.\.venv\Scripts\python.exe backtest\report.py`. `--skip-reruns` reuses the existing rerun folders.
- `paper/run_rebalance.py` (Task 9): `--date YYYY-MM-01` previews one paper rebalance from data up to the prior-day close; `--log` also appends the intended trades to `results/trades.csv` (mode PAPER, status `intended`/`skipped`) and updates the paper portfolio. It reuses `build_universe.screen_one_date`, `run_backtest.decision_table/slippage_rates/execute_rebalance/holdings_rows`, `score_universe` and `target_weights`. Intended trades are priced at the prior-day close plus slippage; fees are estimates. No orders, no API calls. Assumptions P1-P9 at the top.
  - Writes `results/rebalance_preview.csv` (coin, action, current_weight, target_weight, trade_usd; plus a USD cash row with trade_usd 0).
  - Paper state lives in `results/paper/`: `portfolio.csv` (asset_id, coin, units; missing = $100 cash), `holdings.csv` (dashboard holdings columns), `rebalance_log.csv` (stops double logging), `universe_<date>.csv`. The backtest's `results/holdings.csv` is never touched.
  - Run: `.\.venv\Scripts\python.exe paper\run_rebalance.py --date 2026-11-01` (add `--log` to record).
- `data/pull_blockworks_update.py` (Task 9): pulls only the days after each coin's last cached day, through `--through` (default yesterday UTC), for alive coins (data within 30 days), market cap and price (`--with-supply` adds supply). DRY RUN by default; `--real` only after Leon's yes. Each successful request is listed in `data/blockworks_update_requests.csv`, which `data/build_clean_tables.py` now reads to add those days. No list = the old rebuild; checked byte-identical on the real cache 2026-11-14.
- New config (Task 9): `BLOCKWORKS_UPDATE_MANIFEST`, `UPDATE_MODELS`, `UPDATE_ACTIVE_DAYS` 30, `BLOCKWORKS_CALLS_PER_HOUR` 25, `PAPER_MODE`, `PAPER_STATUS`, `PAPER_DIR`, `PAPER_STARTING_CASH_USD` 100.
- New tests: `tests/test_paper_rebalance.py`, `tests/test_data_update.py` (both passed 2026-11-14, as did the four older ones). `tests/fake_cache_test.py` now points the update list at its temp folder.
- Task 8 holdout: `results/holdout/baseline/` and `results/holdout/vol_weight_60/` (engine output of the one holdout run), `results/holdout/holdout_metrics.csv`, `results/holdout_report.md`. `backtest/holdout_report.py` reads those folders only (never runs the engine): match check, holdout-window metrics with `allow_holdout=True`, sanity checks, report tables (prose around the TABLES markers is kept).
- Task 7 research modules:
  - `research/signals.py`: momentum (trailing return, third factor, negative-momentum filter), 60-day inverse-volatility weights, 90-day correlation filter (to the OTHER picks only). Assumptions M1-M3, V1-V2, C1-C3 at the top.
  - `backtest/run_backtest.py`: new flags `--momentum off|factor|filter`, `--momentum-days`, `--vol-weights`, `--corr-filter`, `--corr-threshold` (defaults from config, all off). New functions `scored_table`, `module_settings`, `modules_on`, `make_module_targets`; `strategy_targets` is unchanged in inputs and outputs. Writes `module_log.csv` only when a module is on.
  - `backtest/run_modules.py`: runs all variants into `results/modules/<variant>/`, checks the all-off run equals the baseline exactly, writes `results/modules/comparison.csv`, `verdict.csv` and the tables in `results/modules_report.md` (prose kept). Run: `.\.venv\Scripts\python.exe backtest\run_modules.py` (`--skip-runs` to reuse).
  - New config: `MOMENTUM_MODE`, `MOMENTUM_LOOKBACK_DAYS` 90, `MOMENTUM_SCORE_WEIGHTS` (1/3 each, unconfirmed assumption), `VOL_LOOKBACK_DAYS` 60, `VOL_MIN_RETURNS` 45, `CORR_LOOKBACK_DAYS` 90, `CORR_THRESHOLD` 0.85, `CORR_MIN_RETURNS` 60.
  - Test: `tests/test_research_modules.py`.
- Task 10 dashboard:
  - `app.py`: entry point (page setup, top navigation, bottom status bar). Run: `.\.venv\Scripts\python.exe -m streamlit run app.py`.
  - `dashboard/data.py`: reads the CSVs (no Streamlit, no API). Assumptions D1-D8 at the top: BACKTEST cut at 2025-10-31, Holdings targets come from the last rebalance block, preview date from the newest `results/paper/universe_<date>.csv`, estimated fee = taker fee on the planned trade, budget = Blockworks HTTP-status rows this UTC month.
  - `dashboard/pages.py`: the five pages. `dashboard/shell.py`: cached loads (`st.cache_data`, cleared after a refresh), status bar, refresh dialog. `dashboard/theme.py`: colors and CSS. `dashboard/charts.py`: Plotly settings. `dashboard/fmt.py`: number formats.
  - `dashboard/refresh.py`: runs `data/pull_blockworks_update.py` WITHOUT `--real` for the plan, and checks blockers (DRY_RUN on, over MAX_API_CALLS, over the monthly budget, nothing to pull). `dashboard/refresh_job.py`: the background job started only by the dialog's "Pull N calls" button. It runs the update with `--real`, then `data/build_clean_tables.py`, then `paper/run_rebalance.py --date <next 1st>` (preview only, never `--log`, and only when the data reaches the day before). It writes `logs/dashboard_refresh_status.json` and `logs/dashboard_refresh.log`.
  - `.streamlit/config.toml`: the design's theme, plus `server.address = "localhost"`, static serving and no usage stats. `static/ascii-fuji.png`: copy of the background. `.claude/launch.json`: entry `dashboard` (port 8501, headless, localhost).
  - New config: `DASHBOARD_MODE` ("BACKTEST" by default; change it to "PAPER" or "LIVE" and reload the page), `DASHBOARD_DRIFT_THRESHOLD_PP` 2.0, `DASHBOARD_DRIFT_THRESHOLD_OPTIONS`, `BLOCKWORKS_MONTHLY_REQUEST_LIMIT` 2500, `DASHBOARD_BUDGET_WARN_SHARE` 0.90, `DASHBOARD_STALE_HOURS` 36, `DASHBOARD_DRY_RUN_TIMEOUT_SECONDS`, `DASHBOARD_REFRESH_STATUS_FILE`, `DASHBOARD_REFRESH_LOG_FILE`.
  - Installed: streamlit 1.56.0 (pinned; the CSS depends on its page structure) and plotly 6.3.0, plus their dependencies. pandas stays 3.1.1. pillow went from 13.0.0 to 12.3.0 (streamlit needs <13); matplotlib still works.
  - Test: `.\.venv\Scripts\python.exe tests\test_dashboard_data.py`.
- React dashboard (hosted site; same numbers as the Streamlit app, which is still the local tool for "Refresh data"):
  - `dashboard/export.py` writes `web/public/data.json` (not in git) from the result files, for `config.DASHBOARD_MODE`. No API calls. Run it again after results change: `.\.venv\Scripts\python.exe -m dashboard.export`.
  - Dev server (run the export first): `cd web`, `npm ci` once, then `npm run dev` (http://localhost:5173).
  - Tests: `.\.venv\Scripts\python.exe tests\test_dashboard_export.py`, and in `web/` `npm test` and `npm run build` (the build also type-checks).
  - `Dockerfile.vercel` runs the export, builds the site and serves it with nginx (`web/nginx.conf.template`). It copies `web/` items one by one, so a new top-level file or folder the build needs must be added there.
  - The hosted site shows what is committed: commit updated `results/` before deploying. It has no `logs/`, so no "last refresh" time and a request count of 0. The preview date comes from `results/paper/universe_<date>.csv`, which git ignores, so a build from git has no preview date.
  - `paper/publish_results.py` (dry run; `--push` sends) commits only `results/` on `main` and pushes, which redeploys. It also writes `results/paper/preview_date.txt` so the hosted build knows the preview date. Since 2026-12-23 the monthly run happens in GitHub Actions, in the private repo `leoncology/crypto-index-fund-data` (cron 13:00 UTC on the 1st, then `--push`). The local `monthly-paper-rebalance` task is turned off. That private repo now holds the current Blockworks cache and call log, so copy them back and `git pull` here before any local monthly run.
- `results_log.md` (project root): one dated entry per run that has been looked at.
- Baseline outputs: `results/portfolio_value.csv`, `holdings.csv`, `trades.csv`, `equal_weight_value.csv`, `backtest_report.md`, `metrics_table.csv`, `coin_contributions.csv`, `maker/`, `costs_2x/`, `coin_dependence/`.
- `tests/`: offline tests on made-up data. Each writes only to `<system temp>\crypto_trader_tests\`, never to the real `data/`, `results/` or `logs/`. Run each with `.\.venv\Scripts\python.exe tests\<file>`. All four passed on 2026-11-14.
  - `test_build_universe.py`
  - `test_backtest.py`
  - `test_end_to_end.py` (universe, then backtest, then metrics)
  - `fake_cache_test.py` (clean-table build and quality checks)
- Real outputs (2026-11-14):
  - `data/clean/assets.csv` (400 assets)
  - `marketcap_daily.csv` (468,492 rows)
  - `prices_daily.csv` (236,060 rows, 145 coins)
  - `supply_daily.csv` (229,933 rows)
  - `universe_monthly.csv` (13,897 rows)
  - `universe_volume_distribution.csv`
  - `results/data_quality_report.md`

## Key findings
- **Blockworks works.** Base URL `https://api.blockworks.com/query/...`, header `X-Blockworks-API-Key`. Don't use the old `/v1` API, which returns 401.
- **Time window:** `start` (inclusive) and `end` (exclusive), as `YYYY-MM-DD`. The docs cap it at "9000 points of the requested granularity". They don't say whether that is per coin or per request, so we assume per request.
- **Asset list:** `pageSize` goes up to 1000, with a `page` parameter. Filters use suffixes such as `Gte`, `Lte` and `IsOneOf`.
- **Coinbase:** there are 407 USD products (403 online, 4 delisted), and all 407 have candles. The XRP-USD first candle is **2019-02-26**; the old test's 2023-07-13 was wrong. `quote_min_size` is $1 for 405 products and $5 for 2.
- **Survivorship:** Coinbase lists current products only, and the Blockworks candidates are today's top 400 plus LUNC and FTT.
- **Blockworks rate limit:** this account gets about 25 of these timeseries calls per hour, resetting on the hour. That is why the 214-call pull took about 8 hours. It replaces the earlier belief that the plan allows 600 a minute and speed isn't a constraint. Plan any future pull in hourly blocks of about 25. `api_helper.py` now really sleeps for the server's Retry-After wait after a 429.
- **Pull size:** LUNC and FTT were already in today's top 400, so there are 400 candidates. 145 got price and supply pulled.
- **Coverage is thin early on:** coins with a positive market cap number 50 on 2019-07-01, 65 on 2020-06-30, 92 on 2021-01-01 and 118 on 2022-01-01. This is mostly survivorship, because the candidates are today's top 400.
- **Universe size ($10M floor, staked tokens excluded):**
  - 15 of 76 rebalance dates have fewer than 30 coins: 2020-07 to 2021-09, with a minimum of 12 (2020-11). The first full 30 is 2021-10-01.
  - None has fewer than 10.
  - The four staked tokens now fail screen 2 on every date.
- **Baseline checks on real data:**
  - No held coin ever had a missing price, and cash never went negative.
  - Every month held 10 coins. 2020-11 held 11, because a $1.63 ZRX sale was under $2 and skipped.
  - The engine printed no warnings.
  - Held coins had six one-day moves over 50% (XLM, XRP twice, ZRX, DASH, BCH; 2021 and the July 2023 XRP ruling). All look like real market moves.
  - The biggest daily portfolio moves (-33% on 2021-05-19, +31% on 2021-05-24) match the real altcoin crash and rebound.
- **Data quality:**
  - No zero or negative prices.
  - Market cap matches price × supply within 5% on 225,695 of 225,714 coin-days.
  - Zero market caps and long gaps sit almost entirely in pegged, bridged and wrapped duplicates.
  - DOT has its 2020 redenomination in the price history (one of 330 flagged moves over 50%).
- **FRED SP500** only serves the last 10 years (from 2016-11), which is enough for a 2020-07 start.

## Decisions changed since spec
See "Decisions that differ from the spec files" in `PLAN.md`: Decision B (top 30 after screens), the fixed dates, `.gitignore`, and Allium skipped. Leon also decided two things for Task 5:
- The equal-weight benchmark holds the 10 largest coins by market cap in the eligible pool.
- "Large" for slippage means a market-cap rank of 10 or better among all coins on the prior day.

Decisions made 2026-11-14:
- The minimum 30-day average daily USD volume is **$10M**.
- The staked tokens **MSOL, cbETH, JitoSOL and LsETH are excluded** in screen 2. The spec excludes staked tokens, and Blockworks has no staked flag.

## Next
0. **Start here (Leon, 2026-11-30): Alpaca experiment, verify minimum order sizes.** Leon creates an Alpaca key with trading OFF (read-only if offered), puts it in `.env`; Claude writes a read-only script that lists `GET /v2/assets?asset_class=crypto` (`min_order_size`, `min_trade_increment`) for the coins in `alpaca_venue/alpaca_usd_pairs.csv`, converts to USD at recent prices, replaces the $10 placeholder (`ALPACA_MIN_ORDER_USD`) with per-coin minimums, and reruns `alpaca_venue\run_backtest_alpaca.py`. Ask before adding `alpaca-py` (plain `requests` is enough). Then Leon decides on Alpaca paper trading.
1. Leon reads `results/backtest_report.md` and `results_log.md`.
2. Charts: Leon approves installing matplotlib into `.venv`. It is an allowed library but isn't installed. Then run `.\.venv\Scripts\python.exe backtest\report.py --skip-reruns`.
3. Leon reads `results/holdout_report.md` and decides what the fund does next. The holdout is spent: neither tested configuration showed an edge over equal-weight or BTC. All module toggles stay OFF until Leon decides; any rule change now would be tuned on the holdout and needs fresh out-of-sample data (for example, paper trading) to judge.
4. DONE 2026-11-14: `metrics.pct_months_beating` now leaves out the base row's month (it takes an optional `start`, which `compute_all_metrics` passes). `backtest_report.md`, `modules_report.md`, `metrics_table.csv` and `comparison.csv` were regenerated from the existing folders (for example, baseline 35.4% -> 35.9%). No other metric changed, and the holdout figures are unchanged. Correction note in `results_log.md`; test case in `backtest\test_metrics.py`.
5. Paper trading: Leon decides whether to log 2026-11-01 as the first paper month (`paper\run_rebalance.py --date 2026-11-01 --log`). For 2026-12-01: on or after Dec 1, dry-run `data\pull_blockworks_update.py --through 2026-11-30`, get Leon's yes on the count (about 55 calls, about 3 hourly blocks), run with `--real`, then `data\build_clean_tables.py`, then the paper preview and `--log`.
6. DONE 2026-11-14: Task 10 (dashboard). Leon opens it with `.\.venv\Scripts\python.exe -m streamlit run app.py` and looks through the five pages.
7. To refresh from the app, Leon must first decide two config values: set `DRY_RUN = False` and raise `MAX_API_CALLS` to at least the planned count (55 today), or keep refreshing from the command line. Then the app's Pull button works only after his own click in the confirmation dialog.

## Open questions
- **Paging:** how a request over 9,000 points pages is untested. If the cap turns out to be per coin, each model could be pulled with one call per 10 coins.
- **Blockworks plan:** Enterprise (Legacy), shared with Leon's team, at about 25 timeseries calls an hour.
- **Early-period universe:** because candidates are today's top 400, the 2020-21 universe is small (12 to 28 coins) and survivor-biased. Consider this before trusting results from 2020 to mid-2021.
- **Extreme moves:**
  - 330 moves over 50% were flagged. 81 of them fall in a coin's first 30 days of prices.
  - Others are price-unit artifacts, such as DOT's 2020 redenomination and SHIB's early thin data.
  - They are not cleaned yet. The backtest uses closes as they are.
  - None of the artifact moves fell in a stretch where the baseline held the coin; seasoning and the Coinbase-listing screen keep a coin's first months out.
  - This isn't guaranteed for other configurations, so recheck it after any rule change.
- **matplotlib missing** from `.venv`, so no charts yet.
- **Coin dependence:** in the dollar attribution, XRP (+$166) and ETC (+$129) are the top contributors and SHIB (-$164) the worst. Rerunning without XRP gives $254.20; without XRP and ETC, $231.29 (base $245.05). The result does not hinge on 1 or 2 coins.
- **Test change:** `tests/test_build_universe.py` run 1 assumed the volume screen was off in `config.py`. It now sets the value to None in memory for that run only.
- **Budget counting:** count only rows with an HTTP status in `logs/api_calls.csv`, not `dry_run` rows.
- **Dust:** a coin that leaves the universe while worth under $2 can't be sold (the $2 rule), so it stays held and the sale is retried each month.
- **S&P 500** is the index level without dividends, so it slightly understates that benchmark.
- **Paper prices:** intended trades use the prior-day close, the backtest uses the trade day's close. A real order would fill at a different price.
- **Update and the rate limit:** a 55-call update takes about 3 hourly blocks. `api_helper.py` retries a 429 only 3 times, so a long wait may stop the run; rerunning continues from where the update list stopped.
- **Update supply:** supply is not updated by default, so the market cap vs price x supply quality check has no data after 2026-10-31 unless `--with-supply` is used (+15 calls).

- **Dashboard refresh vs config:** spec 06 says the app respects `DRY_RUN` and `MAX_API_CALLS`. Both block a real pull today (`DRY_RUN = True`; 55 planned > 20). The update script itself passes its own call cap and ignores MAX_API_CALLS. Leon decides.
- **Dashboard dry runs log rows:** every time the Refresh dialog opens, the update script's dry run adds about 55 `dry_run` rows to `logs/api_calls.csv` (they are not counted in the budget).
- **Dashboard real pull is untested:** only the dry-run and cancel paths, and the job runner in `--dry-run` mode, were exercised.
- **Monthly limit:** 2,500 requests/month is spec 06's figure, unconfirmed; the known limit is about 25 history calls an hour.
- **Fonts:** the app loads Open Sans and Arimo from Google Fonts in the browser (a font download, not an API call). Offline it falls back to Helvetica/Arial.

## Budget
- Blockworks requests in November 2026, from the HTTP-status rows in `logs/api_calls.csv`: 219 successful, plus 2 with 401 and 2 with 429. The real pull accounts for 214 of the successful ones. Tasks 2 and 3 made no calls after the pull.
- Coinbase public calls made on 2026-11-13: 3,967 (free).
- One FRED download on 2026-11-14 (free, not logged in `api_calls.csv`).

2026-11-30: Alpaca experiment (side by side; spec still says Coinbase only, spec files not edited; nothing Coinbase-side changed). New folder `alpaca_venue/`: `settings.py` (paths, fee 0.25% taker tier 1, $10 min order UNVERIFIED placeholder), `alpaca_usd_pairs.csv` (Alpaca support page dated March 2026), `build_universe_alpaca.py` (same screens; screen 3 also needs the coin on Alpaca's list; today's list used for all past months = hindsight, AL2), `run_backtest_alpaca.py` (engine unchanged, via its options; writes `results/alpaca/` and `results/alpaca/min_1usd/`). `app_alpaca.py` = dashboard copy on port 8502 reading `results/alpaca/` (no Refresh button). Results 2020-07-01 to 2025-10-31: Alpaca $297.60 ($10 min) / $407.50 ($1 min); equal-weight $503.88; BTC $1,182.29. Check run, Coinbase coins with Alpaca costs: $262.12 (`results/alpaca/check_coinbase_coins_alpaca_costs/`). Next: verify Alpaca's real per-coin minimums (needs an Alpaca key), then decide on Alpaca paper trading.

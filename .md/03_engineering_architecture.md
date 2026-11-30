# Engineering Architecture

## Tooling
VS Code, Python 3.12, a virtual environment (`python -m venv .venv`), git. Libraries: pandas, numpy, requests, python-dotenv, matplotlib. CSV only.

## Folder layout
    crypto_fund/
      .env                  # secrets, never commit
      .gitignore            # include .env, data/, logs/
      config.py             # ALL tunable settings
      data/                 # fetch + cache (raw/ and clean/)
      universe/             # screens
      scoring/              # composite score
      weights/              # score-weighting and cap
      backtest/             # simulation, fees, metrics
      execution/            # LATER: Coinbase orders
      logs/                 # api_calls.csv
      results/              # backtest outputs

## config.py holds
Score weights (50/50), universe pool size (100), portfolio size (10), buffer rank (15), weight FLOOR (5) and cap (20%), min trade ($2), rebalance day, fees (maker/taker), slippage, backtest dates, holdout months (12), module toggles (all OFF), DRY_RUN, MAX_API_CALLS, SLEEP_SECONDS.

## Code guardrails (protect the free API budget)
- `DRY_RUN = True` by default: prints planned calls and count, makes none.
- `MAX_API_CALLS` per run. Raise `RuntimeError` when hit.
- Disk cache keyed by endpoint plus params. If the file exists, skip the call.
- Sleep between calls. Back off on HTTP 429, max 3 retries.
- Log every call to `logs/api_calls.csv` (time, endpoint, cached or not). Print totals at the end.
- Fetch one date first, then the full history.

## Build order (one module per chat)
0. Coverage test: Blockworks, then Allium (`02_data_sources.md`).
1. Fetch top-100 market data for one date and print `head()`.
2. Apply screens.
3. Score, rank, pick top 10 with buffer.
4. Score-weighted capped weights.
5. Historical pull and cache.
6. Monthly rebalance loop at $100 with the $2 rule.
7. Fees, metrics, charts, holdout.
8. Deferred modules, one at a time.
9. Paper trade.
10. Live with manual approval.
11. MVP dashboard (Streamlit), per `06_mvp_dashboard.md`. Build last.

## Testing
- Unit test scoring with a tiny hand-made table.
- Unit test weights: sum to 100%, none above 20%, floor respected.

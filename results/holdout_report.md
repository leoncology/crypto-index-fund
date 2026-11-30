# Holdout report (Task 8)

The one holdout run, 2026-11-14. Leon chose two configurations, both exactly as tested in Task 7 with no parameter changed. The plan was logged in `results_log.md` before the run.
1. **Baseline**: v1 score, score-weighted, 20% cap.
2. **Inverse-volatility weights, 60 days**: same coins as the baseline, weight proportional to 1 / 60-day volatility, same 20% cap.

Each is one continuous backtest from 2020-07-01 to 2026-10-31, so holdings carried into the holdout as a real fund's would. Both have the same costs as before: taker 0.90% plus slippage 0.10%/0.30%, 1x, with the $2 and venue-minimum rules. The coordinator ran each command once, on Leon's instruction. This report reads the output folders only, and nothing will be tuned or rerun after it.

## Verdict
- **Neither configuration shows an edge in the holdout.**
- Crypto fell over the holdout year: BTC -29.3%, equal-weight top 10 -36.8%. Every crypto line lost money; the S&P 500 rose 10.8%.
- **Baseline: -31.8% ($100 became $68.19).**
  - Against equal-weight: it did better, by 5.0 points.
  - Against BTC: it did worse, by 2.5 points.
  - One 12-month window is not evidence of an edge. Before the holdout it trailed equal-weight by 6.1 points of CAGR a year.
- **Inverse-vol: -43.8% ($56.23).**
  - Against equal-weight and BTC: it lost to both.
  - Against the baseline: it lost by 12.0 points, beating it in only 5 of 12 months (mean -2.18% a month, t = -1.41).
  - It held across the pre-holdout sub-periods but **fails the spec's holdout test** ("adopt only if it holds across sub-periods and in the holdout window"). The Task 7 warning that its pre-holdout margin was within noise was borne out.
- **Full period 2020-07-01 to 2026-10-31:**

  | line | value |
  |---|---|
  | Baseline | $167.10 |
  | Inverse-vol | $188.59 |
  | Equal-weight top 10 | $202.74 |
  | BTC | $830.53 |
  | S&P 500 | $244.50 |

  Over six years and four months, neither rule set beat the simple crypto benchmarks or the S&P 500.

## Limits
- **Short sample:** 12 monthly rebalances in one falling market. A single year can't confirm or rule out a small edge, in either direction.
- **Survivorship bias:** the coin list is today's top 400 by market cap (plus LUNC and FTT). This matters less in the holdout, which is recent, than in 2020-22, but it still flatters every crypto line.
- **Today's Coinbase list:** only coins with a Coinbase USD pair today can enter. Coins delisted before 2026 are missing.
- **Placeholder costs:** the fee tier and slippage are unverified.
- **Flags applied backward:** stablecoin, wrapped and staked flags are today's values applied to the past.
- **S&P 500 is the price index**, without dividends.
- **The holdout has now been used.** Any rule change made after reading this report would be tuned on it, so these figures would no longer be out-of-sample.

## Assumptions
- **Holdout table:** each line is rebased to $100 at its own 2025-10-31 close. The window is exactly 365 days, so CAGR equals total return.
- **Turnover** counts executed trades from 2025-11-01 to 2026-10-31.
- **% months beating BTC** covers the 12 calendar months Nov 2025 to Oct 2026.
  - The base row's month (Oct 2025) is not counted. See "Found while checking" below.
- **The equal-weight, BTC and S&P 500 lines** come from the baseline holdout run. They are identical in the inverse-vol run.
- **Sanity checks:** a held coin is one with units > 0 in the holdings snapshot after a rebalance. It is checked from the day after that trade up to the next snapshot. Every coin on a holdout rebalance is also checked for a close on the trade day.
- **Script:** `backtest/holdout_report.py` (assumptions H1-H5). It never runs the engine.

## Found while checking
`backtest/metrics.py` `pct_months_beating` treats the month of the base row (the last row before a period starts) as an extra month with 0% for both lines, which can never count as beating. Earlier reports therefore slightly understate "% months beating BTC":
- full period: out of 65 months instead of 64;
- sub-periods: out of 19 / 13 / 35 months instead of 18 / 12 / 34.

For example, the baseline's full-period 35.4% (23 of 65) would be 35.9% (23 of 64). No other metric is affected.

**Fixed 2026-11-14 (after this report was first written):** `compute_all_metrics` now passes the period start to `pct_months_beating`, which leaves out the base row's month. The S&P 500 line was only affected where its base row fell on a trading day. `backtest_report.md`, `modules_report.md` and their CSV files were regenerated from the existing output folders. The holdout figures in this report did not change, because they already used the 12 holdout months. The correction is noted in `results_log.md`.

## Results
<!-- TABLES START -->
### Holdout window 2025-11-01 to 2026-10-31 ($100 at the 2025-10-31 close)

| line | final_value | total_return | cagr | ann_volatility | sharpe | sortino | max_drawdown | avg_monthly_turnover | pct_months_beating_btc |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | $68.19 | -31.8% | -31.8% | 69.8% | -0.20 | -0.29 | -56.7% | 16.6% | 33.3% |
| Inverse-vol weights, 60d | $56.23 | -43.8% | -43.8% | 62.4% | -0.61 | -0.87 | -58.7% | 11.0% | 16.7% |
| Equal-weight top 10 | $63.18 | -36.8% | -36.8% | 56.3% | -0.54 | -0.77 | -56.4% | n/a | 33.3% |
| BTC buy-and-hold | $70.70 | -29.3% | -29.3% | 44.1% | -0.57 | -0.80 | -47.1% | n/a | 0.0% |
| S&P 500 (price index) | $110.82 | 10.8% | 10.8% | 12.8% | 0.87 | 1.27 | -9.1% | n/a | 58.3% |

Inverse-vol minus baseline, monthly returns in the holdout: beats the baseline in 5 of 12 months, mean difference -2.18% a month, t = -1.41.

### Full period 2020-07-01 to 2026-10-31 (one continuous run, $100 start)

| line | value on 2025-10-31 | value on 2026-10-31 |
|---|---|---|
| Baseline | $245.05 | $167.10 |
| Inverse-vol weights, 60d | $335.37 | $188.59 |
| Equal-weight top 10 | $320.86 | $202.74 |
| BTC buy-and-hold | $1,174.68 | $830.53 |
| S&P 500 (price index) | $220.63 | $244.50 |

### Match check (holdout run vs pre-holdout run, up to 2025-10-31)

- baseline: 1950 days compared, largest value difference $0, trades identical: yes, value on 2025-10-31 $245.05.
- vol_weight_60: 1950 days compared, largest value difference $0, trades identical: yes, value on 2025-10-31 $335.37.

### Sanity checks on the holdout stretch

- **baseline**: 12 rebalances. Lowest cash $0.0000 (never negative). Rebalances with fewer than 10 coins: none; with more (dust that could not be sold): none. Held coins with a missing close: none. One-day moves over 50% in held coins: none.
- **vol_weight_60**: 12 rebalances. Lowest cash $0.0000 (never negative). Rebalances with fewer than 10 coins: none; with more (dust that could not be sold): none. Held coins with a missing close: none. One-day moves over 50% in held coins: none.
<!-- TABLES END -->

## Commands
- The two holdout runs, made once each and not to be repeated:
  - `.\.venv\Scripts\python.exe backtest\run_backtest.py --holdout --end 2026-10-31 --no-download --results-dir results\holdout\baseline`
  - `.\.venv\Scripts\python.exe backtest\run_backtest.py --holdout --end 2026-10-31 --no-download --vol-weights --results-dir results\holdout\vol_weight_60`
- Checks and tables, which read the folders only: `.\.venv\Scripts\python.exe backtest\holdout_report.py`
- Outputs: `results/holdout/baseline/`, `results/holdout/vol_weight_60/`, `results/holdout/holdout_metrics.csv`.

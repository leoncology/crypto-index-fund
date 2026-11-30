# Results log

Every backtest run that is looked at gets an entry here (spec: `.md/04_backtest_rules.md`, "Data snooping").
Newest at the bottom. The holdout (2025-11-01 to 2026-10-31) has not been run.

## 2026-11-14: baseline (run 1)

**Configuration**
- Universe: screens 1-6 from `universe/build_universe.py`.
  - Top 100 by circulating market cap.
  - Stablecoins, wrapped tokens and the staked tokens MSOL, cbeth, jitosol, lseth excluded.
  - Coinbase USD pair listed on or before the date.
  - 12+ months of history.
  - 30-day average daily USD volume of at least $10,000,000.
  - Top 30 survivors by market cap.
- Scoring: 50% turnover score, 50% market-cap score.
- Holdings: 10 coins, with the buffer rule at rank 15.
- Weights: score-weighted, FLOOR 5, cap 20%.
- Rebalancing: monthly on the 1st, deciding on the prior-day close and trading at the close of the 1st.
- Costs: taker 0.90% plus slippage (0.10% for market-cap rank 10 or better, 0.30% otherwise), on traded notional. Trades under $2 or under the venue minimum are skipped.
- No research modules.

**Period:** 2020-07-01 to 2025-10-31 (64 rebalances), $100 start.

**Headline (full period)**

| line | final value | CAGR | volatility | Sharpe | max drawdown |
|---|---|---|---|---|---|
| Strategy | $245.05 | 18.3% | 84.7% | 0.63 | -93.0% |
| BTC buy-and-hold | $1,174.68 | 58.6% | 58.9% | 1.08 | -76.7% |
| Equal-weight top 10 | $320.86 | 24.4% | 79.6% | 0.68 | -85.3% |
| S&P 500 (price index) | $220.63 | 16.0% | 17.1% | 0.96 | -25.4% |

**Other results**
- Fees paid: $73.55 over 575 executed trades; 115 trades were skipped as under $2.
- Cost sensitivity (final value of the strategy):
  - Maker 0.50%: $271.33
  - 2x costs: $188.22
- The strategy trails the equal-weight benchmark in every cost case, by 5.2 to 8.1 percentage points of CAGR.
- Coin dependence:
  - XRP and ETC are the top contributors.
  - A rerun without XRP ends at $254.20; a rerun without XRP and ETC ends at $231.29.
  - SHIB is the worst contributor at -$164.

**Reading:** this rule set showed no edge over the simple benchmarks before the holdout. Survivorship bias flatters every crypto line here. Full tables are in `results/backtest_report.md`.

## 2026-11-14: research modules (Task 7), runs 2-10

All nine runs below are the baseline with exactly ONE change, switched on from the command line (config.py modules stay OFF). Same period 2020-07-01 to 2025-10-31, same fees (taker 0.90% plus slippage, 1x), same rebalance dates, same $100 start, same universe. Holdout not run. An all-off rerun (`results/modules/baseline_check`) matched the baseline exactly ($245.05).

**Data snooping count:** with the baseline this makes 10 configurations looked at on the same pre-holdout history (plus the 3 cost/coin-dependence reruns from Task 6, which changed no rule). The best of these is expected to look better than it is. No variant's monthly return difference against the baseline has a t-statistic above 0.56 or below -1.83.

Sub-period columns give the value of $100 at the end of each sub-period (2020-21 / 2022 / 2023 to Oct 2025); baseline $486.48 / $19.86 / $253.59. "Wins" = higher total return than the baseline in that sub-period.

### Run 2: momentum as third factor, 30-day lookback
- Command: `run_backtest.py --momentum factor --momentum-days 30 --results-dir results\modules\mom_factor_30`
- Weights 1/3 turnover, 1/3 market cap, 1/3 momentum (assumption; not confirmed by Leon).
- Final $136.83, CAGR 6.0%, vol 85.4%, Sharpe 0.50, max DD -95.3%, turnover 41.9%, months beating BTC 33.8%.
- Sub-periods $580.41 / $13.79 / $171.00. Wins 2020-21 only.

### Run 3: momentum as third factor, 90-day lookback
- Command: `run_backtest.py --momentum factor --momentum-days 90 --results-dir results\modules\mom_factor_90`
- Final $210.66, CAGR 15.0%, vol 84.7%, Sharpe 0.59, max DD -92.7%, turnover 25.7%, months beating BTC 38.5%.
- Sub-periods $622.62 / $16.65 / $203.18. Wins 2020-21 only.

### Run 4: momentum as third factor, 180-day lookback
- Command: `run_backtest.py --momentum factor --momentum-days 180 --results-dir results\modules\mom_factor_180`
- Final $193.43, CAGR 13.2%, vol 83.4%, Sharpe 0.57, max DD -92.2%, turnover 19.5%, months beating BTC 38.5%.
- Sub-periods $509.72 / $17.59 / $215.79. Wins 2020-21 only.

### Run 5: momentum filter (drop momentum < 0), 30-day lookback
- Command: `run_backtest.py --momentum filter --momentum-days 30 --results-dir results\modules\mom_filter_30`
- Final $121.92, CAGR 3.8%, vol 76.9%, Sharpe 0.44, max DD -88.9%, turnover 50.7%, months beating BTC 30.8%. Average cash 22.8% (45.0% in 2022).
- Sub-periods $697.33 / $40.91 / $42.74. Wins 2020-21 and 2022; loses 2023 to Oct 2025 badly.

### Run 6: momentum filter, 90-day lookback
- Command: `run_backtest.py --momentum filter --momentum-days 90 --results-dir results\modules\mom_filter_90`
- Final $94.32, CAGR -1.1%, vol 75.4%, Sharpe 0.37, max DD -94.1%, turnover 36.7%, months beating BTC 29.2%. Average cash 18.4% (46.7% in 2022).
- Sub-periods $312.98 / $30.38 / $99.20. Wins 2022 only.

### Run 7: momentum filter, 180-day lookback
- Command: `run_backtest.py --momentum filter --momentum-days 180 --results-dir results\modules\mom_filter_180`
- Final $378.75, CAGR 28.3%, vol 79.5%, Sharpe 0.71, max DD -82.5%, turnover 32.4%, months beating BTC 35.4%. Fees $177.57 (baseline $73.55). Average cash 12.8% (48.3% in 2022).
- Sub-periods $736.17 / $34.64 / $148.54. Wins 2020-21 and 2022; loses 2023 to Oct 2025.
- Highest final value of all runs, but the 90-day version of the same rule ends at $94.32: treat as luck until the holdout says otherwise.

### Run 8: inverse-volatility weights, 60-day window
- Command: `run_backtest.py --vol-weights --results-dir results\modules\vol_weight_60`
- Final $335.37, CAGR 25.4%, vol 80.7%, Sharpe 0.69, max DD -91.4%, turnover 15.5%, months beating BTC 36.9%. Fees $68.59.
- Sub-periods $537.99 / $20.71 / $300.98. **Wins all three sub-periods, on return and on Sharpe.** Margin within noise (t = 0.56).
- Close to the equal-weight top 10 ($320.86): it trails equal-weight in 2020-21 and 2022. Its weights are flatter than score weights and lean more on BTC and ETH.

### Run 9: correlation filter, threshold 0.85
- Command: `run_backtest.py --corr-filter --corr-threshold 0.85 --results-dir results\modules\corr_085`
- Final $161.60, CAGR 9.4%, vol 84.5%, Sharpe 0.53, max DD -94.1%, turnover 30.9%, months beating BTC 36.9%. 127 swaps in 38 months.
- Sub-periods $511.82 / $14.33 / $220.30. Wins 2020-21 only.

### Run 10: correlation filter, threshold 0.90
- Command: `run_backtest.py --corr-filter --corr-threshold 0.90 --results-dir results\modules\corr_090`
- Final $181.14, CAGR 11.8%, vol 85.5%, Sharpe 0.56, max DD -94.3%, turnover 25.7%, months beating BTC 35.4%. 48 swaps in 24 months.
- Sub-periods $508.66 / $15.86 / $224.54. Wins 2020-21 only.

**Reading:** only inverse-volatility weights beat the baseline in every pre-holdout sub-period, and only by a margin that is within noise; it does not clearly beat the equal-weight benchmark. Momentum (factor) hurt in 2022 as the spec warned. Nothing is switched on. Full tables: `results/modules_report.md`.

## 2026-11-14: holdout plan (Task 8), written BEFORE the holdout run

Leon chose these two configurations for the one holdout run. Both are exactly as tested in Task 7, with no parameter changed:
1. **Baseline**: v1 score (50% turnover, 50% market cap), 10 coins, buffer rank 15, score-weighted with FLOOR 5, 20% cap; universe screens 1-6 with the $10M volume floor and top 30. Command: `run_backtest.py --holdout --end 2026-10-31 --no-download --results-dir results\holdout\baseline`.
2. **Inverse-volatility weights, 60 days**: the same as the baseline except weights are proportional to 1 / annualized volatility of the last 60 daily returns (min 45 returns), then the 20% cap. Command: `run_backtest.py --holdout --end 2026-10-31 --no-download --vol-weights --results-dir results\holdout\vol_weight_60`.

Both use the same costs as the baseline: taker 0.90% plus slippage 0.10%/0.30%, 1x, with the $2 and venue-minimum rules and a $100 start. Each is one continuous run from 2020-07-01 to 2026-10-31, so holdings carry into the holdout as a real fund's would.

**Holdout window:** 2025-11-01 to 2026-10-31 (12 monthly rebalances). It is run once. Each run must match its pre-holdout run day by day up to 2025-10-31 ($245.05 and $335.37); if not, stop and report, with no rerun. **No tuning follows:** no parameter changes, no extra variants and no reruns with different settings after the result is seen. Module toggles stay OFF in `config.py`.

## 2026-11-14: holdout result (Task 8, runs 11-12)

The coordinator ran the two commands above once each, on Leon's instruction. Both runs match their pre-holdout runs exactly up to 2025-10-31: 1,950 days, a $0 gap and identical trades, ending at $245.05 and $335.37. No file in `results/` or `results/modules/` changed (checksums compared).

**Holdout window, 2025-11-01 to 2026-10-31** ($100 at the 2025-10-31 close):

| line | final | return | volatility | Sharpe | Sortino | max drawdown | turnover | months beating BTC |
|---|---|---|---|---|---|---|---|---|
| Baseline | $68.19 | -31.8% | 69.8% | -0.20 | -0.29 | -56.7% | 16.6% | 33.3% |
| Inverse-vol 60d | $56.23 | -43.8% | 62.4% | -0.61 | -0.87 | -58.7% | 11.0% | 16.7% |
| Equal-weight top 10 | $63.18 | -36.8% | 56.3% | -0.54 | -0.77 | -56.4% | n/a | 33.3% |
| BTC buy-and-hold | $70.70 | -29.3% | 44.1% | -0.57 | -0.80 | -47.1% | n/a | 0.0% |
| S&P 500 (price index) | $110.82 | 10.8% | 12.8% | 0.87 | 1.27 | -9.1% | n/a | 58.3% |

**Full period, 2020-07-01 to 2026-10-31:** baseline $167.10, inverse-vol $188.59, equal-weight $202.74, BTC $830.53, S&P 500 $244.50.

**Sanity checks (holdout stretch, both runs):**
- every rebalance held 10 coins;
- cash never went negative;
- no held coin was missing a close;
- no held coin moved more than 50% in one day.

**Reading:** neither configuration shows an edge.
- The baseline beat equal-weight by 5.0 points in this one falling year but trailed BTC. Before the holdout it trailed equal-weight, so one year proves nothing.
- Inverse-vol lost to the baseline, equal-weight and BTC, so it fails the spec's holdout test.
- Nothing is switched on, and no tuning follows. Full report: `results/holdout_report.md`.

## 2026-11-14: correction, "% months beating BTC"

**What was wrong:** `metrics.pct_months_beating` counted the month of the base row (the last row before a period starts, such as 2020-06-30) as an extra month with 0% for both lines, which could never count as beating. Every "% months beating BTC" figure for a dated period was therefore slightly too low:
- full period: out of 65 months instead of 64;
- sub-periods: out of 19 / 13 / 35 months instead of 18 / 12 / 34.

The S&P 500 line was affected only where its base row fell on a trading day.

**The fix:** `compute_all_metrics` now passes the period start, and that month is left out. `backtest\test_metrics.py` has a new case for it.

**What was regenerated:** `backtest\report.py --skip-reruns` and `backtest\run_modules.py --skip-runs`, from the existing output folders only, with no engine runs. No other metric changed (checked column by column). The holdout figures did not change, because they already used the 12 holdout months.

**Figures that changed.** The entries above are left as written; these are the corrected values.

| entry | line | full period | 2020-21 | 2022 | 2023 to Oct 2025 |
|---|---|---|---|---|---|
| Run 1 | Baseline | 35.4% -> 35.9% | 36.8% -> 38.9% | 30.8% -> 33.3% | 34.3% -> 35.3% |
| Run 1 | Equal-weight top 10 | 40.0% -> 40.6% | 42.1% -> 44.4% | 46.2% -> 50.0% | 34.3% -> 35.3% |
| Run 1 | S&P 500 | 43.1% -> 43.8% | 42.1% -> 44.4% | 53.8% -> 58.3% | 38.2% (unchanged) |

Task 7, full period:
- Run 2 (momentum factor 30d): 33.8% -> 34.4%
- Runs 3-4 (momentum factor 90d and 180d): 38.5% -> 39.1%
- Run 5 (momentum filter 30d): 30.8% -> 31.3%
- Run 6 (momentum filter 90d): 29.2% -> 29.7%
- Run 7 (momentum filter 180d): 35.4% -> 35.9%
- Runs 8-9 (inverse-vol 60d, correlation filter 0.85): 36.9% -> 37.5%
- Run 10 (correlation filter 0.90): 35.4% -> 35.9%

Sub-period values for runs 2-10 are in `results/modules/comparison.csv`. No verdict, win count or decision changes; the sub-period "wins" in Task 7 use total return and Sharpe only.

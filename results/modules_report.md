# Research modules report (Task 7)

Run 2026-11-14, pre-holdout data only (2020-07-01 to 2025-10-31). The holdout (2025-11-01 to 2026-10-31) was not run or looked at. No API calls. Every module stays OFF in `config.py`; adoption is Leon's decision.

## Read this first: data snooping
- Nine variants were tested on **one** price history of a **survivor-biased** universe (today's top 400 coins, Coinbase pairs that exist today). The best of nine will look better than it really is, by luck alone.
- No variant's monthly edge over the baseline is statistically clear: every t-statistic is between -1.83 and +0.56 (64 months). Under about 2 is noise.
- The spec's bar is: adopt only if it holds across sub-periods **and** in the holdout. Nothing below has passed the holdout part, because the holdout has not been run.
- 2020-21 is the weakest sub-period: the universe had only 12 to 28 coins until 2021-10, so picking 10 of them is close to holding almost everything that survived.

## Verdict
- **Holds in every sub-period:** only **inverse-volatility weights (60 days)**. It beats the baseline on total return and Sharpe in 2020-21, 2022 and 2023 to Oct 2025. It ends at $335.37 against $245.05, with lower turnover (15.5% against 19.9% a month) and lower fees ($68.59 against $73.55).
  - The margin is small and within noise (t = 0.56). Its max drawdown is still -91.4%.
  - It does **not** clearly beat the equal-weight top 10 ($320.86). It trails equal-weight in 2020-21 and 2022 and beats it only in 2023 to Oct 2025.
  - Likely reason: inverse-vol weights are flatter than score weights (smallest weight 6.2% on average against 2.9%) and put more on BTC and ETH (19.3% together against 13.5%). The baseline already trailed equal-weight, so a flatter weighting helping is no surprise. It is not evidence of a new edge.
- **Wins in two sub-periods, not all:**
  - Momentum filter 30d: wins 2020-21 and 2022, then loses badly in 2023 to Oct 2025 ($42.74 against $253.59). It ends at $121.92.
  - Momentum filter 180d: wins 2020-21 and 2022 (return), loses 2023 to Oct 2025. It ends at $378.75, the highest final value, but the 90d filter ends at $94.32. A result that flips that much between 90 and 180 days is a sign of luck, not a signal. Its fees are $177.57, more than twice the baseline's, because it keeps moving in and out of cash.
- **Wins only in 2020-21:** momentum factor 30/90/180d and the correlation filter at 0.85 and 0.90. All lose in 2022 and in 2023 to Oct 2025 and end below the baseline.
- **Momentum filter 90d** wins only 2022 (return) and ends below $100.

## Momentum in 2022 (spec: "check 2022")
- As a **third factor**, momentum made 2022 worse at every lookback: $13.79 (30d), $16.65 (90d), $17.59 (180d) from $100, against $19.86 for the baseline. The fund stays fully invested in 10 coins, so ranking on recent winners only rotated into coins that then fell.
- As a **filter**, momentum cut the 2022 loss (-59% to -70% against -80%), because on average about 45 to 48% of the money sat in USD that year. The cost came at the reversal: the filter missed much of the 2023 rebound and kept whipsawing in and out afterwards. That is the "momentum crashes at reversals" risk the spec names, seen from the other side.

## How each module works (assumptions)
The code is in `research/signals.py` (assumptions M1-M3, V1-V2, C1-C3 at the top) and the module rule in `backtest/run_backtest.py` (`make_module_targets`). All signals use closes up to the prior-day close (D-1) only. A test changes every trade-day close and checks the decision does not move.
- **Momentum** = close(D-1) / close(D-1-L) - 1, with L = 30, 90 or 180 days. Short gaps are bridged with the last known close.
  - (a) Factor: composite = 1/3 turnover score + 1/3 market-cap score + 1/3 momentum score, each 1 to 100 by rank. **The one-third weights are an assumption; the spec gives none and Leon has not confirmed them.**
  - (b) Filter: coins with momentum below 0 are removed after scoring, so the other coins' scores and ranks stay as in the baseline. A held coin that is removed is sold. With fewer than 10 coins left the fund holds fewer (the existing N < 10 rule; under 5 coins each gets 20% and the rest is USD cash).
- **Inverse-volatility weights**: the same 10 coins as the baseline (same score, same buffer). Weight is proportional to 1 / annualized volatility of the last 60 daily returns (sample std x sqrt(365)), then the same 20% cap.
- **Correlation filter**: correlation of the coin's last 90 daily returns with the equal-weighted average return of the OTHER picks. A coin is never in its own average.
  - A pick above the threshold is swapped for the best-ranked unpicked coin in the scored universe whose correlation to the same other picks is at or below the threshold.
  - Offenders are handled worst rank first. If no candidate qualifies the coin stays. Buffer incumbents are not exempt.
  - Weights are the baseline score weights of the final 10.
  - At 0.85 it made 127 swaps in 38 of 64 months, which raised turnover to 30.9%.
- **Not enough history**: every coin in the universe had at least 180 days of prices before every rebalance date (checked), so no signal was ever missing. The code still handles it:
  - momentum factor: a missing value gets the worst momentum score;
  - momentum filter: the coin is kept;
  - volatility: needs 45 of 60 returns, else the coin gets the median raw weight of the others;
  - correlation: needs 60 shared days, else the coin is never an offender and never a replacement.
- **Unchanged from the baseline**: dates, fees (taker 0.90% plus slippage, 1x), the $2 and venue-minimum rules, the $100 start and the universe. The equal-weight and BTC benchmarks are the same runs as the baseline.
- **Baseline check**: with all modules off the engine still ends at exactly $245.05, identical day by day to `results/portfolio_value.csv`.

## Extreme moves
HANDOFF asked for a recheck of one-day moves over 50% after any rule change. The extra ones the variants hold (listed at the end of the tables) are SHIB in October 2021, XLM on 2023-07-13 (the XRP ruling day), BCH in March 2024, ADA on 2025-03-02 (the US crypto-reserve announcement) and ZEC on 2025-10-01. All look like real market moves, not data artifacts. None is a DOT redenomination or a first-30-days move.

## Results
<!-- TABLES START -->
Final value = value of $100 invested at the start of that period. Turnover = average one-way monthly turnover (first all-cash month left out). Benchmarks come from the baseline run (they do not change with the modules).

### Full period (2020-07-01 to 2025-10-31)

| label | final_value | cagr | ann_volatility | sharpe | max_drawdown | avg_monthly_turnover | pct_months_beating_btc |
|---|---|---|---|---|---|---|---|
| Baseline (all modules off) | $245.05 | 18.3% | 84.7% | 0.63 | -93.0% | 19.9% | 35.9% |
| Momentum factor, 30d | $136.83 | 6.0% | 85.4% | 0.50 | -95.3% | 41.9% | 34.4% |
| Momentum factor, 90d | $210.66 | 15.0% | 84.7% | 0.59 | -92.7% | 25.7% | 39.1% |
| Momentum factor, 180d | $193.43 | 13.2% | 83.4% | 0.57 | -92.2% | 19.5% | 39.1% |
| Momentum filter, 30d | $121.92 | 3.8% | 76.9% | 0.44 | -88.9% | 50.7% | 31.2% |
| Momentum filter, 90d | $94.32 | -1.1% | 75.4% | 0.37 | -94.1% | 36.7% | 29.7% |
| Momentum filter, 180d | $378.75 | 28.3% | 79.5% | 0.71 | -82.5% | 32.4% | 35.9% |
| Inverse-vol weights, 60d | $335.37 | 25.4% | 80.7% | 0.69 | -91.4% | 15.5% | 37.5% |
| Correlation filter, 0.85 | $161.60 | 9.4% | 84.5% | 0.53 | -94.1% | 30.9% | 37.5% |
| Correlation filter, 0.90 | $181.14 | 11.8% | 85.5% | 0.56 | -94.3% | 25.7% | 35.9% |
| Equal-weight top 10 | $320.86 | 24.4% | 79.6% | 0.68 | -85.3% | n/a | 40.6% |
| BTC buy-and-hold | $1,174.68 | 58.6% | 58.9% | 1.08 | -76.7% | n/a | 0.0% |

### 2020-21 (2020-07-01 to 2021-12-31)

| label | final_value | cagr | ann_volatility | sharpe | max_drawdown | avg_monthly_turnover | pct_months_beating_btc |
|---|---|---|---|---|---|---|---|
| Baseline (all modules off) | $486.48 | 186.3% | 104.2% | 1.54 | -68.6% | 21.9% | 38.9% |
| Momentum factor, 30d | $580.41 | 221.9% | 106.8% | 1.64 | -69.3% | 31.6% | 50.0% |
| Momentum factor, 90d | $622.62 | 237.3% | 105.2% | 1.69 | -69.5% | 20.7% | 50.0% |
| Momentum factor, 180d | $509.72 | 195.3% | 101.2% | 1.59 | -65.6% | 20.7% | 44.4% |
| Momentum filter, 30d | $697.33 | 263.7% | 105.4% | 1.76 | -58.0% | 42.5% | 44.4% |
| Momentum filter, 90d | $312.98 | 113.5% | 103.5% | 1.26 | -72.0% | 37.2% | 33.3% |
| Momentum filter, 180d | $736.17 | 277.1% | 107.5% | 1.78 | -69.7% | 29.0% | 50.0% |
| Inverse-vol weights, 60d | $537.99 | 206.1% | 98.4% | 1.64 | -65.4% | 18.0% | 38.9% |
| Correlation filter, 0.85 | $511.82 | 196.1% | 105.2% | 1.57 | -69.0% | 29.9% | 38.9% |
| Correlation filter, 0.90 | $508.66 | 194.9% | 106.0% | 1.56 | -69.5% | 26.2% | 38.9% |
| Equal-weight top 10 | $543.14 | 208.0% | 98.1% | 1.65 | -65.2% | n/a | 44.4% |
| BTC buy-and-hold | $495.24 | 189.7% | 73.3% | 1.82 | -53.1% | n/a | 0.0% |

### 2022 (2022-01-01 to 2022-12-31)

| label | final_value | cagr | ann_volatility | sharpe | max_drawdown | avg_monthly_turnover | pct_months_beating_btc |
|---|---|---|---|---|---|---|---|
| Baseline (all modules off) | $19.86 | -80.1% | 88.7% | -1.36 | -81.0% | 24.1% | 33.3% |
| Momentum factor, 30d | $13.79 | -86.2% | 85.9% | -1.86 | -86.8% | 53.7% | 16.7% |
| Momentum factor, 90d | $16.65 | -83.3% | 85.1% | -1.67 | -84.1% | 31.1% | 33.3% |
| Momentum factor, 180d | $17.59 | -82.4% | 88.0% | -1.52 | -83.4% | 21.1% | 41.7% |
| Momentum filter, 30d | $40.91 | -59.1% | 57.8% | -1.25 | -66.1% | 44.7% | 41.7% |
| Momentum filter, 90d | $30.38 | -69.6% | 56.8% | -1.80 | -70.6% | 34.6% | 41.7% |
| Momentum filter, 180d | $34.64 | -65.4% | 53.7% | -1.70 | -67.4% | 30.9% | 41.7% |
| Inverse-vol weights, 60d | $20.71 | -79.3% | 86.9% | -1.36 | -80.2% | 15.6% | 41.7% |
| Correlation filter, 0.85 | $14.33 | -85.7% | 86.4% | -1.80 | -86.4% | 35.7% | 33.3% |
| Correlation filter, 0.90 | $15.86 | -84.1% | 87.8% | -1.64 | -84.8% | 36.9% | 33.3% |
| Equal-weight top 10 | $23.36 | -76.6% | 83.4% | -1.31 | -77.8% | n/a | 50.0% |
| BTC buy-and-hold | $35.80 | -64.2% | 64.1% | -1.28 | -67.0% | n/a | 0.0% |

### 2023 to Oct 2025 (2023-01-01 to 2025-10-31)

| label | final_value | cagr | ann_volatility | sharpe | max_drawdown | avg_monthly_turnover | pct_months_beating_btc |
|---|---|---|---|---|---|---|---|
| Baseline (all modules off) | $253.59 | 38.8% | 70.4% | 0.82 | -62.7% | 17.4% | 35.3% |
| Momentum factor, 30d | $171.00 | 20.8% | 70.8% | 0.62 | -62.0% | 42.9% | 32.4% |
| Momentum factor, 90d | $203.18 | 28.4% | 71.1% | 0.71 | -60.6% | 26.2% | 35.3% |
| Momentum factor, 180d | $215.79 | 31.2% | 70.0% | 0.74 | -57.9% | 18.3% | 35.3% |
| Momentum filter, 30d | $42.74 | -25.9% | 63.6% | -0.15 | -64.3% | 56.9% | 20.6% |
| Momentum filter, 90d | $99.20 | -0.3% | 62.3% | 0.31 | -60.0% | 37.2% | 23.5% |
| Momentum filter, 180d | $148.54 | 15.0% | 68.8% | 0.55 | -60.7% | 34.7% | 26.5% |
| Inverse-vol weights, 60d | $300.98 | 47.5% | 66.7% | 0.92 | -61.0% | 14.2% | 35.3% |
| Correlation filter, 0.85 | $220.30 | 32.1% | 70.1% | 0.75 | -62.5% | 29.7% | 38.2% |
| Correlation filter, 0.90 | $224.54 | 33.0% | 71.0% | 0.76 | -62.7% | 21.5% | 35.3% |
| Equal-weight top 10 | $252.92 | 38.7% | 66.0% | 0.83 | -60.0% | n/a | 35.3% |
| BTC buy-and-hold | $662.55 | 94.8% | 46.9% | 1.65 | -28.2% | n/a | 0.0% |

### Does it beat the baseline in each sub-period?

Y = higher total return (or higher Sharpe) than the baseline in that sub-period. t = t-statistic of the mean monthly return difference versus the baseline (64 months; under about 2 the difference is within noise).

| variant | 2020-21 | 2022 | 2023 to Oct 2025 | full period return better | sub-periods won (return) | sub-periods won (Sharpe) | mean monthly diff | t |
|---|---|---|---|---|---|---|---|---|
| Momentum factor, 30d | return Y, Sharpe Y | return N, Sharpe N | return N, Sharpe N | N | 1 of 3 | 1 of 3 | -0.9% | -1.19 |
| Momentum factor, 90d | return Y, Sharpe Y | return N, Sharpe N | return N, Sharpe N | N | 1 of 3 | 1 of 3 | -0.4% | -0.50 |
| Momentum factor, 180d | return Y, Sharpe Y | return N, Sharpe N | return N, Sharpe N | N | 1 of 3 | 1 of 3 | -0.6% | -0.70 |
| Momentum filter, 30d | return Y, Sharpe Y | return Y, Sharpe Y | return N, Sharpe N | N | 2 of 3 | 2 of 3 | -1.3% | -0.66 |
| Momentum filter, 90d | return N, Sharpe N | return Y, Sharpe N | return N, Sharpe N | N | 1 of 3 | 0 of 3 | -2.3% | -1.83 |
| Momentum filter, 180d | return Y, Sharpe Y | return Y, Sharpe N | return N, Sharpe N | Y | 2 of 3 | 1 of 3 | 0.5% | 0.40 |
| Inverse-vol weights, 60d | return Y, Sharpe Y | return Y, Sharpe Y | return Y, Sharpe Y | Y | 3 of 3 | 3 of 3 | 0.3% | 0.56 |
| Correlation filter, 0.85 | return Y, Sharpe Y | return N, Sharpe N | return N, Sharpe N | N | 1 of 3 | 1 of 3 | -0.6% | -1.14 |
| Correlation filter, 0.90 | return Y, Sharpe Y | return N, Sharpe N | return N, Sharpe N | N | 1 of 3 | 1 of 3 | -0.4% | -1.41 |

### What each module did

| variant | avg coins held | avg cash weight | avg coins held 2022 | avg cash 2022 | swaps (months with swaps) | missing signal values |
|---|---|---|---|---|---|---|
| Momentum factor, 30d | 10.00 | 0.0% | 10.00 | 0.0% | - | momentum 0 |
| Momentum factor, 90d | 10.00 | 0.0% | 10.00 | 0.0% | - | momentum 0 |
| Momentum factor, 180d | 10.00 | 0.0% | 10.00 | 0.0% | - | momentum 0 |
| Momentum filter, 30d | 6.77 | 22.8% | 4.83 | 45.0% | - | momentum 0 |
| Momentum filter, 90d | 7.06 | 18.4% | 3.50 | 46.7% | - | momentum 0 |
| Momentum filter, 180d | 7.75 | 12.8% | 3.75 | 48.3% | - | momentum 0 |
| Inverse-vol weights, 60d | 10.00 | 0.0% | 10.00 | 0.0% | - | vol 0 |
| Correlation filter, 0.85 | 10.00 | 0.0% | 10.00 | 0.0% | 127 (38) | - |
| Correlation filter, 0.90 | 10.00 | 0.0% | 10.00 | 0.0% | 48 (24) | - |

### Extreme one-day moves (over 50%) in held coins

Baseline: 6 held coin-days (XLM 2021-01-06 +76%, XRP 2021-01-30 +57%, ZRX 2021-02-05 +54%, DASH 2021-02-13 +58%, BCH 2021-05-05 +53%, XRP 2023-07-13 +74%).

Extra ones each variant holds that the baseline did not:

- Momentum factor, 30d: SHIB 2024-03-04 +60%
- Momentum factor, 90d: ADA 2025-03-02 +73%
- Momentum factor, 180d: ADA 2025-03-02 +73%
- Momentum filter, 30d: SHIB 2021-10-04 +58%, SHIB 2021-10-06 +61%, SHIB 2021-10-27 +67%, XLM 2023-07-13 +62%, BCH 2024-03-02 +58%
- Momentum filter, 90d: none
- Momentum filter, 180d: SHIB 2021-10-04 +58%, SHIB 2021-10-06 +61%, SHIB 2021-10-27 +67%, ADA 2025-03-02 +73%
- Inverse-vol weights, 60d: none
- Correlation filter, 0.85: ZEC 2025-10-01 +61%
- Correlation filter, 0.90: none
<!-- TABLES END -->

## Commands
- All variants plus this report's tables: `.\.venv\Scripts\python.exe backtest\run_modules.py` (`--skip-runs` reuses the folders). The prose above and below the tables is kept on a rerun.
- One variant, for example: `.\.venv\Scripts\python.exe backtest\run_backtest.py --vol-weights --results-dir results\modules\vol_weight_60`
- Other flags: `--momentum factor|filter --momentum-days 30|90|180`, `--corr-filter --corr-threshold 0.85|0.90`.
- Tests: `.\.venv\Scripts\python.exe tests\test_research_modules.py`
- Outputs: `results/modules/<variant>/` (engine files plus `module_log.csv`), `results/modules/comparison.csv`, `results/modules/verdict.csv`.

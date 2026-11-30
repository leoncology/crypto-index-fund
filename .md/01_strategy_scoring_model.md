# Scoring Model (CHANGEABLE: edit this file when criteria change)

## Current version: v1
Composite score = 50% trading frequency + 50% market cap. Range 1 to 100.

## Factors
| Factor | Weight | Metric | Direction |
|---|---|---|---|
| Trading frequency | 50% | Turnover = 30-day avg daily USD volume / market cap | Higher = better |
| Market cap | 50% | Circulating market cap in USD at the prior-day close | Higher = better |

## Point assignment (1 to 100)
Across the N eligible coins after all screens:

    factor_score = 1 + 99 * (N - rank) / (N - 1)

Rank 1 (best) gets 100. Rank N gets 1. Percentile-style, so outliers do not crush other scores.

    composite = 0.50 * turnover_score + 0.50 * mcap_score

Ties broken by higher market cap. Hold the top 10 (selection and buffer rules in `01_strategy_fund_spec.md`).

## Known weaknesses
- Turnover favors small, hot coins, while market cap favors large ones. Expect mid-cap coins to win.
- Reported exchange volume can include wash trading. Treat turnover as noisy.
- If N < 10, hold N coins and leave the rest in USD.

## Change log
| Version | Date | Change |
|---|---|---|
| v1 | 2026-11-10 | 50/50 turnover and market cap (replaces draft that used raw volume) |

## How to change criteria later
1. Edit the factor table (weights must sum to 100%).
2. Update `config.py` to match.
3. Re-run the backtest and compare against v1 before going live.
4. Add a row to the change log.

## Candidate future factors
Momentum, volatility, active addresses, protocol revenue, holder concentration, unlock schedule. See `01_strategy_research_modules.md`.

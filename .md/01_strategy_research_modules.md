# Research Modules (DEFERRED until the v1 baseline works end to end)

Each module is a toggle in `config.py`, OFF by default. Test one at a time against baseline. Adopt only if it holds across sub-periods and in the holdout window.

## 1. Momentum (test first after baseline)
- Hypothesis: recent winners keep winning over 1 to 3 months.
- Metric: trailing 90-day return (also 30 and 180).
- Use: (a) a third scored factor, or (b) drop coins with negative momentum.
- Risk: momentum crashes at reversals. Check 2022.

## 2. Volatility-adjusted weighting (deferred)
- Replaces score-weighting with weight proportional to 1 / 60-day annualized volatility, then the same 20% cap.
- Compare Sharpe, max drawdown, turnover against baseline.

## 3. Correlation filter (deferred)
- Hypothesis: coins that move with BTC add little diversification.
- Metric: 90-day correlation to the equal-weighted average of the OTHER holdings. Never compute a coin's correlation to itself (BTC vs BTC = 1.0 would drop BTC).
- Use: skip a coin if correlation > 0.85 or 0.90 and a lower-correlated candidate is available.
- Caveat: correlations rise in selloffs.

## 4. Active addresses / on-chain usage (deferred)
- Hypothesis: rising usage signals adoption.
- Metric: 30-day average active addresses and its 90-day growth, scored within each coin.
- Data: Blockworks has no confirmed active-address endpoint. Allium coverage unconfirmed. Test before planning around it.
- Caveat: not comparable across chains. Sybil activity inflates counts.

## Test protocol
1. Baseline = v1 score, score-weighted, 20% cap.
2. Change one thing.
3. Same period, same fees, same rebalance dates, same $100 start.
4. Report CAGR, volatility, Sharpe, max drawdown, turnover, vs BTC.
5. Log results in `results_log.md`.
6. Tune only on data before the holdout window (see `04_backtest_rules.md`).

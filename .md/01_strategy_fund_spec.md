# Fund Spec (stable rules; change rarely)

## Objective
Rules-based, S&P-style crypto index. Hold the 10 highest-scoring eligible coins. Rebalance monthly. $100 own capital. Coinbase Advanced only.

## Screen order (applied at each rebalance, using prior-day close data)
1. Start with top 100 coins by circulating market cap.
2. Exclude stablecoins and wrapped/staked tokens (WBTC, stETH, etc.). BTC and ETH stay in.
3. Keep only coins with a Coinbase USD trading pair.
4. Keep only coins with 12+ months of trading history (seasoning).
5. Keep only coins above the minimum 30-day average daily USD volume (threshold set after first data pull; lives in config).
6. Score and rank the survivors (see `01_strategy_scoring_model.md`).

## Float
Use circulating supply, never fully diluted.

## Selection with buffer
- Incumbents with rank <= 15 are kept.
- If more than 10 incumbents qualify, keep the 10 with the highest scores.
- If fewer than 10, fill with the highest-ranked non-incumbents.
- No committee. Written rules only.

## Weighting (score-weighted)
1. `raw_i = (score_i - lowest_score_in_top10) + FLOOR`. FLOOR = 5, so the lowest coin keeps a nonzero weight.
2. `w_i = raw_i / sum(raw)`.
3. Cap any coin at 20%. Redistribute the excess pro rata to uncapped coins. Repeat until no coin exceeds the cap.
4. Target dollars = `w_i x portfolio value`.

## Trade rules at $100
- Skip any trade under $2 or under the venue minimum (read `quote_min_size` from the Coinbase API).
- Skipped dollars stay in USD cash.

## Rebalance mechanics
1. Data is the prior-day close (UTC). Never use same-day data.
2. Decide on the 1st of the month. Execute the same day.
3. Backtest: simulate with fees and the $2 rule. Live: manual approval before orders.

## Benchmarks
BTC buy-and-hold, equal-weight top 10 from the same eligible pool, S&P 500.
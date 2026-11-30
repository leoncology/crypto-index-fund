"""Score the coins in the universe on one rebalance date.

Spec: .md/01_strategy_scoring_model.md (v1), with Decision B from PLAN.md
(N is the coins left after all screens, at most config.SCORING_POOL_SIZE = 30).

Pure function: no files, no API calls. The caller (the backtest) builds the
input table from prior-day-close data only, so this file adds no lookahead.

INPUT of score_universe(universe), one row per coin, for ONE rebalance date:
    asset_id        str    coin identifier (unique per row)
    market_cap      float  circulating market cap in USD at the prior-day close (> 0)
    avg_volume_30d  float  30-day average daily USD volume up to the prior-day close (>= 0)
Extra columns are kept and passed through unchanged.

OUTPUT: a copy of the table, sorted best first, with these columns added:
    turnover        avg_volume_30d / market_cap
    turnover_rank   1 = highest turnover
    mcap_rank       1 = highest market cap
    turnover_score  1 to 100 (100 = best)
    mcap_score      1 to 100 (100 = best)
    composite       SCORE_WEIGHT_TURNOVER * turnover_score + SCORE_WEIGHT_MCAP * mcap_score
    rank            1 = highest composite; ties broken by higher market cap
"""

import sys
from pathlib import Path

import pandas as pd

# Let this file find config.py in the project root when run from anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

REQUIRED_COLUMNS = ["asset_id", "market_cap", "avg_volume_30d"]


def rank_descending(values: pd.Series, tiebreak: pd.Series) -> pd.Series:
    """Rank values so the largest gets 1. Equal values are ordered by the
    larger tiebreak (market cap), so every coin gets a different whole rank."""
    # Sort by the value first, then by the tiebreak, both largest first.
    # kind="mergesort" is a stable sort, so the result never depends on luck.
    order = pd.DataFrame({"v": values, "t": tiebreak}).sort_values(
        ["v", "t"], ascending=[False, False], kind="mergesort"
    )
    # Position in that order (1, 2, 3, ...) is the rank; map it back to the original rows
    ranks = pd.Series(range(1, len(order) + 1), index=order.index)
    return ranks.reindex(values.index)


def factor_score(rank: pd.Series, n: int) -> pd.Series:
    """factor_score = 1 + 99 * (N - rank) / (N - 1). Rank 1 gets 100, rank N gets 1."""
    if n == 1:
        # With one coin the formula divides by zero (N - 1 = 0).
        # A lone coin is the best and only coin, so we give it the top score of 100.
        return pd.Series(100.0, index=rank.index)
    return 1 + 99 * (n - rank) / (n - 1)


def score_universe(universe: pd.DataFrame) -> pd.DataFrame:
    """Add turnover, factor scores, composite and final rank. See the top of this file."""
    missing = [c for c in REQUIRED_COLUMNS if c not in universe.columns]
    if missing:
        raise ValueError(f"score_universe: missing columns {missing}")
    if universe["asset_id"].duplicated().any():
        raise ValueError("score_universe: asset_id must be unique for one date")
    if (universe["market_cap"] <= 0).any():
        # Turnover divides by market cap, so a zero or negative cap is bad data
        raise ValueError("score_universe: market_cap must be > 0")

    df = universe.copy()
    n = len(df)
    if n == 0:
        # Empty universe: return the empty table with the output columns, nothing to score
        for col in ["turnover", "turnover_rank", "mcap_rank", "turnover_score",
                    "mcap_score", "composite", "rank"]:
            df[col] = pd.Series(dtype=float)
        return df

    # Turnover = how much of the coin trades per day, as a share of its market cap
    df["turnover"] = df["avg_volume_30d"] / df["market_cap"]

    # Rank each factor, higher = better; equal values go to the higher market cap
    df["turnover_rank"] = rank_descending(df["turnover"], df["market_cap"])
    df["mcap_rank"] = rank_descending(df["market_cap"], df["market_cap"])

    # Turn ranks into 1-to-100 points (percentile style, so outliers can't crush others)
    df["turnover_score"] = factor_score(df["turnover_rank"], n)
    df["mcap_score"] = factor_score(df["mcap_rank"], n)

    # Weighted blend of the two factor scores; weights come from config
    df["composite"] = (config.SCORE_WEIGHT_TURNOVER * df["turnover_score"]
                       + config.SCORE_WEIGHT_MCAP * df["mcap_score"])

    # Final rank on the composite; ties broken by higher market cap (spec rule)
    # Rounding to 9 decimals first makes scores that are equal on paper (e.g. 50.5 and
    # 50.49999999999999 from float maths) count as a real tie.
    df["rank"] = rank_descending(df["composite"].round(9), df["market_cap"])

    # Best coin first, index reset so row 0 is rank 1
    return df.sort_values("rank").reset_index(drop=True)

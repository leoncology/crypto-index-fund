"""Pick the coins to hold (selection with buffer) and give them weights.

Spec: .md/01_strategy_fund_spec.md, sections "Selection with buffer" and
"Weighting (score-weighted)". Settings come from config.py:
PORTFOLIO_SIZE (10), BUFFER_RANK (15), WEIGHT_FLOOR (5), WEIGHT_CAP (0.20).

Pure functions: no files, no API calls.

INPUT of select_holdings(scored, incumbents):
    scored      the table returned by scoring/score.py score_universe() for ONE date.
                Columns used: asset_id (str), composite (float), rank (int, 1 = best),
                market_cap (float). Other columns are passed through.
    incumbents  list (or set) of asset_id values held going into this rebalance.
                An incumbent that is NOT in `scored` (it left the universe) is simply
                not selected, so the backtest sells it.
OUTPUT: the selected rows of `scored`, best rank first, plus a column
    is_incumbent  bool, True if the coin was held before this rebalance.

INPUT of score_weights(selected):
    selected    table with columns asset_id and composite (normally the output of
                select_holdings).
OUTPUT: (weights_table, cash_weight)
    weights_table  asset_id, composite, raw, weight (fraction of total portfolio value)
    cash_weight    float, fraction of portfolio value left in USD.
                   0.0 whenever 5 or more coins are held; above 0 only when fewer
                   than 5 coins are held (see cap_weights).
weights_table["weight"].sum() + cash_weight == 1.

target_weights(scored, incumbents) runs both steps and returns the same as score_weights.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Let this file find config.py in the project root when run from anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

TOLERANCE = 1e-12  # float slack so 0.2000000000001 is not treated as "over the cap"


def select_holdings(scored: pd.DataFrame, incumbents) -> pd.DataFrame:
    """Selection with buffer. See the top of this file for inputs and outputs."""
    size = config.PORTFOLIO_SIZE
    incumbents = set(incumbents)

    # Best rank first; rank already breaks score ties by higher market cap
    df = scored.sort_values("rank").reset_index(drop=True)
    df["is_incumbent"] = df["asset_id"].isin(incumbents)

    # Rule 1: incumbents still ranked BUFFER_RANK (15) or better are kept
    kept = df[df["is_incumbent"] & (df["rank"] <= config.BUFFER_RANK)]

    # Rule 2: more than 10 qualify -> keep the 10 with the highest scores.
    # df is sorted by rank, and rank follows score (ties -> higher market cap),
    # so the first 10 rows are the 10 highest scores.
    kept = kept.head(size)

    # Rule 3: fewer than 10 -> fill the open slots with the best-ranked non-incumbents.
    # Incumbents ranked worse than 15 are not "non-incumbents", so they can't come back here.
    open_slots = size - len(kept)
    fill = df[~df["is_incumbent"]].head(open_slots)

    # If the universe has fewer than 10 coins, we simply end up with fewer than 10
    # rows (N < 10 case): hold N coins, the money not invested stays in USD.
    selected = pd.concat([kept, fill])
    return selected.sort_values("rank").reset_index(drop=True)


def cap_weights(raw: np.ndarray, cap: float) -> np.ndarray:
    """Turn raw values into weights with no weight above `cap`.

    Start with w_i = raw_i / sum(raw). Any coin above the cap is set to the cap,
    and the money cut off is shared out to the uncapped coins in proportion to
    their raw values. That can push another coin over the cap, so we repeat
    until no coin is over.

    The result can sum to LESS than 1: with k coins and k * cap < 1 (fewer than
    5 coins at a 20% cap) there is no way to fit 100% under the cap. Then every
    coin sits at the cap and the rest (1 - k * cap) stays in USD cash. With 5 or
    more coins the weights always sum to 1.
    """
    raw = np.asarray(raw, dtype=float)
    k = len(raw)
    if k == 0:
        return raw  # nothing to weight; everything is cash
    capped = np.zeros(k, dtype=bool)  # which coins are pinned at the cap
    weights = np.zeros(k)

    # At most k passes: every pass that doesn't finish pins at least one more coin
    for _ in range(k + 1):
        free = ~capped
        weights[capped] = cap
        if not free.any():
            break  # every coin is at the cap (fewer than 5 coins); the rest is cash
        # Money left for the free coins after the pinned ones take their cap
        remaining = 1.0 - cap * capped.sum()
        # Share it out in proportion to raw (= "redistribute pro rata")
        weights[free] = raw[free] / raw[free].sum() * remaining
        over = free & (weights > cap + TOLERANCE)
        if not over.any():
            break  # nobody over the cap: done
        capped |= over  # pin the new offenders and go round again
    return weights


def score_weights(selected: pd.DataFrame):
    """Score-weighting with floor and cap. See the top of this file."""
    df = selected[["asset_id", "composite"]].copy().reset_index(drop=True)
    if df.empty:
        df["raw"] = pd.Series(dtype=float)
        df["weight"] = pd.Series(dtype=float)
        return df, 1.0  # no coins: all cash

    # raw_i = (score_i - lowest score among the held coins) + FLOOR.
    # The lowest coin gets exactly FLOOR, so its weight is never zero.
    lowest = df["composite"].min()
    df["raw"] = df["composite"] - lowest + config.WEIGHT_FLOOR

    # w_i = raw_i / sum(raw), then cap at WEIGHT_CAP with repeated redistribution
    df["weight"] = cap_weights(df["raw"].to_numpy(), config.WEIGHT_CAP)

    # Whatever the coins don't take stays in USD (only above 0 with fewer than 5 coins)
    cash_weight = max(0.0, 1.0 - df["weight"].sum())
    if cash_weight < TOLERANCE:
        cash_weight = 0.0  # tidy away float dust like 1e-17
    return df, cash_weight


def target_weights(scored: pd.DataFrame, incumbents):
    """Selection with buffer, then score-weighting. Returns (weights_table, cash_weight)."""
    return score_weights(select_holdings(scored, incumbents))

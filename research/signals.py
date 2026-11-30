"""Task 7: the three research modules (spec: .md/01_strategy_research_modules.md).

Pure functions: no files, no API calls. Each takes a wide table of daily closes
(rows = calendar days, columns = asset IDs) that the CALLER has already cut at the prior-day
close (D-1). Nothing here looks at the trade day D, so these signals add no lookahead as long
as the caller passes a cut table (backtest/run_backtest.py does, and checks it).

  1. Momentum           trailing_return(), add_momentum_score(), drop_negative_momentum()
  2. Volatility weights annualized_volatility(), inverse_vol_weights()
  3. Correlation filter corr_to_others(), apply_correlation_filter()

ASSUMPTIONS (read before trusting a result)
  M1  Momentum over L days = close(D-1) / close(D-1-L) - 1. Both closes may come from the
      last known close (a gap of missing days is bridged), but a coin with NO close on or
      before D-1-L has too little history and gets NaN.
  M2  Momentum as a third factor: ranked like the other factors (1 = highest return, ties to the
      higher market cap) and turned into 1-100 points. A coin with NaN momentum gets the WORST
      momentum score (1 point), so missing data never helps a coin. The factor weights (one third
      each) are an ASSUMPTION; the spec gives none and Leon has not confirmed them.
  M3  Momentum as a filter: a coin is dropped when its momentum is below 0. A coin with NaN
      momentum is KEPT (no evidence that it is falling). Dropped coins can't be picked, and a held
      coin that is dropped is sold. If fewer than 10 coins remain the fund holds fewer coins
      (the existing N < 10 rule; under 5 coins each gets 20% and the rest is USD cash).
  V1  Volatility = sample std of daily simple returns over the last W days (W+1 closes up to
      D-1) times sqrt(365). Missing days are skipped, not filled. Needs at least
      VOL_MIN_RETURNS returns, otherwise NaN.
  V2  Inverse-vol weights: raw_i = 1 / vol_i, then the same 20% cap as the baseline. A held coin
      with NaN or zero volatility gets the median raw value of the others (neutral), so it is
      not dropped by accident.
  C1  Correlation = Pearson correlation of the coin's daily returns with the equal-weighted
      average daily return of the OTHER coins (the coin itself is never in the average), over
      the last W days. Days where the coin or every other coin lacks a return are skipped.
      Needs at least CORR_MIN_RETURNS shared days, otherwise NaN.
  C2  Filter: a held-to-be coin whose correlation is ABOVE the threshold is swapped for the
      best-ranked unselected coin of the scored universe whose correlation to the SAME other
      coins is at or below the threshold (a "lower-correlated candidate"). If no such candidate
      exists the coin stays. Offenders are handled worst rank first; each swap uses up the
      candidate, and a swapped-out coin is not brought back in the same month. A coin with NaN
      correlation is never an offender and never a replacement.
  C3  Correlations rise in sell-offs (spec caveat), so this filter is likely to do the least
      when it would matter most.
"""

import numpy as np
import pandas as pd

DAYS_PER_YEAR = 365  # crypto trades every calendar day


# ------------------------------------------------------------------ 1. momentum
def trailing_return(closes: pd.DataFrame, lookback_days: int) -> pd.Series:
    """Return over the last `lookback_days` days for every column (M1).

    closes: daily closes, last row = D-1 (the caller cuts the table). Must have at least
    lookback_days + 1 rows to give any non-NaN value.
    """
    if len(closes) < lookback_days + 1:
        # Table too short: nobody has enough history
        return pd.Series(np.nan, index=closes.columns)
    filled = closes.ffill()  # bridge gaps with the last known close (only looks backward)
    end = filled.iloc[-1]                     # close at D-1 (or last known before it)
    start = filled.iloc[-1 - lookback_days]   # close at D-1-L (or last known before it)
    return end / start - 1                    # NaN where the coin had no price yet at D-1-L


def add_momentum_score(scored: pd.DataFrame, momentum: pd.Series, w_turnover: float,
                       w_mcap: float, w_momentum: float) -> pd.DataFrame:
    """Add momentum as a third factor and recompute composite and rank (M2).

    scored: output of scoring/score.py score_universe() for one date.
    momentum: Series asset_id -> trailing return.
    Returns a new table sorted best first, with columns momentum, momentum_rank,
    momentum_score added and composite/rank replaced.
    """
    # Imported here so this file stays usable on its own in the tests
    from scoring.score import factor_score, rank_descending

    df = scored.copy()
    n = len(df)
    if n == 0:
        for col in ["momentum", "momentum_rank", "momentum_score"]:
            df[col] = pd.Series(dtype=float)
        return df
    df["momentum"] = df["asset_id"].map(momentum).astype(float)
    # NaN momentum is ranked last: give it minus infinity before ranking (M2)
    ranked_value = df["momentum"].fillna(-np.inf)
    df["momentum_rank"] = rank_descending(ranked_value, df["market_cap"])
    df["momentum_score"] = factor_score(df["momentum_rank"], n)
    df["composite"] = (w_turnover * df["turnover_score"] + w_mcap * df["mcap_score"]
                       + w_momentum * df["momentum_score"])
    # Same tie rule as the baseline: round, then higher market cap wins
    df["rank"] = rank_descending(df["composite"].round(9), df["market_cap"])
    return df.sort_values("rank").reset_index(drop=True)


def drop_negative_momentum(scored: pd.DataFrame, momentum: pd.Series) -> pd.DataFrame:
    """Remove coins with momentum below 0 (M3). Scores and ranks of the rest are unchanged,
    so the buffer rule still uses the same ranks as the baseline."""
    m = scored["asset_id"].map(momentum).astype(float)
    keep = ~(m < 0)  # NaN < 0 is False, so coins without enough history are kept
    out = scored[keep].copy()
    out["momentum"] = m[keep]
    return out.reset_index(drop=True)


# ------------------------------------------------------------------ 2. volatility weights
def annualized_volatility(closes: pd.DataFrame, window_days: int, min_returns: int) -> pd.Series:
    """Annualized volatility of daily returns over the last `window_days` days (V1)."""
    recent = closes.iloc[-(window_days + 1):]          # W+1 closes give W daily returns
    rets = recent.pct_change(fill_method=None).iloc[1:]  # no filling: a missing day gives NaN
    vol = rets.std(ddof=1) * np.sqrt(DAYS_PER_YEAR)
    enough = rets.notna().sum() >= min_returns
    return vol.where(enough)                           # NaN where too few returns


def inverse_vol_weights(selected_ids, vol: pd.Series, cap: float) -> pd.DataFrame:
    """Weights proportional to 1 / volatility, then the 20% cap (V2).

    Returns a table asset_id, volatility, raw, weight in the order of selected_ids.
    """
    from weights.weights import cap_weights  # same capping as the baseline

    ids = list(selected_ids)
    df = pd.DataFrame({"asset_id": ids})
    if not ids:
        df["volatility"] = df["raw"] = df["weight"] = pd.Series(dtype=float)
        return df
    df["volatility"] = [vol.get(a, np.nan) for a in ids]
    raw = 1.0 / df["volatility"]
    raw = raw.where(np.isfinite(raw) & (raw > 0))      # zero or NaN volatility -> unknown
    # Unknown volatility -> the median of the known raw values (neutral); all unknown -> equal
    df["raw"] = raw.fillna(raw.median() if raw.notna().any() else 1.0)
    df["weight"] = cap_weights(df["raw"].to_numpy(), cap)
    return df


# ------------------------------------------------------------------ 3. correlation filter
def daily_returns(closes: pd.DataFrame, window_days: int) -> pd.DataFrame:
    """Daily simple returns over the last window_days days (W+1 closes, no gap filling)."""
    recent = closes.iloc[-(window_days + 1):]
    return recent.pct_change(fill_method=None).iloc[1:]


def corr_to_basket(rets: pd.DataFrame, coin, others, min_returns: int) -> float:
    """Correlation of `coin` with the equal-weighted average return of `others` (C1).
    `coin` is always removed from `others`, so a coin is never correlated with itself."""
    others = [o for o in others if o != coin and o in rets.columns]
    if coin not in rets.columns or not others:
        return np.nan
    basket = rets[others].mean(axis=1, skipna=True)    # equal-weighted average of the others
    pair = pd.DataFrame({"c": rets[coin], "b": basket}).dropna()
    if len(pair) < min_returns or pair["c"].std() == 0 or pair["b"].std() == 0:
        return np.nan
    return float(pair["c"].corr(pair["b"]))


def corr_to_others(rets: pd.DataFrame, coins, min_returns: int) -> pd.Series:
    """For each coin in `coins`: correlation to the average of the OTHER coins in `coins`."""
    coins = list(coins)
    return pd.Series({c: corr_to_basket(rets, c, coins, min_returns) for c in coins}, dtype=float)


def apply_correlation_filter(selected: pd.DataFrame, scored: pd.DataFrame, rets: pd.DataFrame,
                             threshold: float, min_returns: int):
    """Swap highly correlated picks for lower-correlated candidates (C2).

    selected: output of weights.select_holdings (rows of `scored`, with is_incumbent).
    scored:   the full scored universe for the date (candidates come from here).
    Returns (new selected table sorted by rank, list of swap records).
    """
    chosen = list(selected["asset_id"])
    rank = dict(zip(scored["asset_id"], scored["rank"]))
    # Candidates: scored coins not picked, best rank first
    candidates = [a for a in scored.sort_values("rank")["asset_id"] if a not in chosen]
    swaps = []
    tried = set()  # offenders already examined that had no replacement
    for _ in range(len(chosen) + len(candidates) + 1):  # each pass swaps once or stops
        corr = corr_to_others(rets, chosen, min_returns)
        offenders = [c for c in chosen if corr.get(c, np.nan) > threshold and c not in tried]
        if not offenders:
            break
        worst = max(offenders, key=lambda c: rank[c])  # worst-ranked offender first
        others = [c for c in chosen if c != worst]
        replacement = None
        for cand in candidates:
            cc = corr_to_basket(rets, cand, others, min_returns)
            if cc <= threshold:  # NaN <= x is False, so unknown candidates are skipped
                replacement = (cand, cc)
                break
        if replacement is None:
            tried.add(worst)  # keep it; no lower-correlated candidate available
            continue
        cand, cc = replacement
        chosen[chosen.index(worst)] = cand
        candidates.remove(cand)
        swaps.append({"out": worst, "out_corr": float(corr[worst]), "in": cand, "in_corr": cc})
    out = scored[scored["asset_id"].isin(chosen)].copy()
    out["is_incumbent"] = out["asset_id"].isin(set(selected.loc[selected["is_incumbent"], "asset_id"]))
    return out.sort_values("rank").reset_index(drop=True), swaps

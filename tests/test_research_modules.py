r"""Plain-assert tests for the Task 7 research modules (research/signals.py and the module rule in
backtest/run_backtest.py). Tiny hand-made tables only: no data files, no API calls, no writes.

Run:
    .\.venv\Scripts\python.exe tests\test_research_modules.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
from backtest import run_backtest as bt  # noqa: E402
from research import signals as sig  # noqa: E402
from scoring.score import score_universe  # noqa: E402
from weights.weights import select_holdings  # noqa: E402


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def days(n, end="2021-03-31"):
    return pd.date_range(end=end, periods=n, freq="D")


# ------------------------------------------------------------------ momentum
def test_trailing_return():
    idx = days(5)
    closes = pd.DataFrame({"A": [100, 110, 120, 130, 150.0],
                           "B": [np.nan, np.nan, 50, 40, 25.0],     # too little history for L=3
                           "C": [10, np.nan, np.nan, 12, 11.0]}, index=idx)  # gap bridged
    m = sig.trailing_return(closes, 3)
    assert close(m["A"], 150 / 110 - 1)          # last close / close 3 days earlier
    assert np.isnan(m["B"])                       # no close on or before day -4 -> NaN
    assert close(m["C"], 11 / 10 - 1)             # day -4 is a gap: last known close (10) used
    m2 = sig.trailing_return(closes, 2)
    assert close(m2["B"], 25 / 50 - 1)
    assert sig.trailing_return(closes, 10).isna().all()  # table shorter than the window
    print("ok  trailing return, gaps bridged, short history -> NaN")


def base_scored():
    # Four coins: A biggest, D smallest; turnover D > C > B > A
    t = pd.DataFrame({"asset_id": ["A", "B", "C", "D"],
                      "market_cap": [400.0, 300.0, 200.0, 100.0],
                      "avg_volume_30d": [4.0, 6.0, 8.0, 10.0]})
    return score_universe(t)


def test_momentum_factor():
    s = base_scored()
    # Baseline composite is 50.5 for every coin (turnover and mcap ranks are mirror images)
    assert all(close(x, 50.5) for x in s["composite"])
    mom = pd.Series({"A": -0.2, "B": 0.5, "C": 0.1, "D": np.nan})
    out = sig.add_momentum_score(s, mom, 1 / 3, 1 / 3, 1 / 3)
    ms = dict(zip(out["asset_id"], out["momentum_score"]))
    # Momentum ranks: B 1, C 2, A 3, D (NaN) last -> scores 100, 67, 34, 1
    assert close(ms["B"], 100) and close(ms["C"], 67) and close(ms["A"], 34) and close(ms["D"], 1)
    comp = dict(zip(out["asset_id"], out["composite"]))
    assert close(comp["B"], (2 * 50.5 + 100) / 3)   # (turnover + mcap + momentum) / 3
    assert list(out["asset_id"]) == ["B", "C", "A", "D"]   # best first
    assert list(out["rank"]) == [1, 2, 3, 4]
    print("ok  momentum as third factor, NaN momentum scored last")


def test_momentum_filter():
    s = base_scored()
    mom = pd.Series({"A": -0.2, "B": 0.5, "C": 0.0, "D": np.nan})
    out = sig.drop_negative_momentum(s, mom)
    # A is dropped (below 0); C at exactly 0 stays; D (unknown) stays
    assert set(out["asset_id"]) == {"B", "C", "D"}
    # Ranks are NOT recomputed: they stay the baseline ranks
    assert dict(zip(out["asset_id"], out["rank"])) == {a: r for a, r in zip(s["asset_id"], s["rank"]) if a != "A"}
    print("ok  momentum filter drops < 0 only, keeps unknown, ranks unchanged")


# ------------------------------------------------------------------ volatility weights
def test_volatility_and_inverse_weights():
    idx = days(7)
    # A alternates +10% / -10%-ish; B is flat except one move; C has too few returns
    a = [100, 110, 99, 108.9, 98.01, 107.811, 97.0299]
    b = [100, 100, 100, 100, 100, 100, 102.0]
    c = [np.nan, np.nan, np.nan, np.nan, 5, 5.5, 5.0]
    closes = pd.DataFrame({"A": a, "B": b, "C": c}, index=idx)
    vol = sig.annualized_volatility(closes, 6, min_returns=4)
    ra = pd.Series(a).pct_change().dropna()
    assert close(vol["A"], ra.std(ddof=1) * np.sqrt(365))
    rb = pd.Series(b).pct_change().dropna()
    assert close(vol["B"], rb.std(ddof=1) * np.sqrt(365))
    assert np.isnan(vol["C"])                      # only 2 returns < 4
    w = sig.inverse_vol_weights(["A", "B"], vol, cap=1.0)
    wa, wb = w["weight"]
    assert close(wa + wb, 1.0)
    assert close(wa / wb, vol["B"] / vol["A"])     # weight ratio = inverse volatility ratio
    # Cap: 10 coins, one with tiny vol -> capped at 20%, rest shared pro rata, sum 1
    v10 = pd.Series({f"X{i}": (0.01 if i == 0 else 1.0) for i in range(10)})
    w10 = sig.inverse_vol_weights(list(v10.index), v10, cap=0.20)
    assert close(w10["weight"].sum(), 1.0) and w10["weight"].max() <= 0.20 + 1e-12
    assert close(w10["weight"].iloc[0], 0.20)
    assert all(close(x, 0.8 / 9) for x in w10["weight"].iloc[1:])
    # Unknown volatility -> median raw of the others (neutral)
    w3 = sig.inverse_vol_weights(["A", "B", "C"], vol, cap=1.0)
    raw = dict(zip(w3["asset_id"], w3["raw"]))
    assert close(raw["C"], np.median([1 / vol["A"], 1 / vol["B"]]))
    print("ok  60-day style volatility, inverse-vol weights, cap, unknown vol -> median")


# ------------------------------------------------------------------ correlation filter
def corr_data():
    """Returns for 5 coins over 100 days: A, B, C move together, D is independent, E is A again."""
    rng = np.random.default_rng(7)
    common = rng.normal(0, 0.03, 100)
    rets = pd.DataFrame({
        "A": common + rng.normal(0, 0.003, 100),
        "B": common + rng.normal(0, 0.003, 100),
        "C": common + rng.normal(0, 0.003, 100),
        "D": rng.normal(0, 0.03, 100),
        "E": common + rng.normal(0, 0.003, 100),
    }, index=days(100))
    return rets


def test_corr_never_self():
    rets = corr_data()
    # With only one other coin the basket is that coin, so corr(A, {A, B}) is corr(A, B), not 1
    c = sig.corr_to_basket(rets, "A", ["A", "B"], min_returns=10)
    assert close(c, rets["A"].corr(rets["B"]))
    assert c < 1 - 1e-6
    # A coin alone has no "others": NaN, never 1.0 (BTC vs BTC must never drop BTC)
    assert np.isnan(sig.corr_to_basket(rets, "A", ["A"], min_returns=10))
    # The basket is the equal-weighted average of the others
    cc = sig.corr_to_others(rets, ["A", "B", "D"], min_returns=10)
    assert close(cc["A"], rets["A"].corr(rets[["B", "D"]].mean(axis=1)))
    # Too few shared days -> NaN
    short = rets.copy()
    short.iloc[:95, short.columns.get_loc("D")] = np.nan
    assert np.isnan(sig.corr_to_basket(short, "D", ["A", "B"], min_returns=10))
    print("ok  correlation is to the OTHER holdings only, never to itself")


def test_corr_filter_swaps():
    rets = corr_data()
    # Scored universe: ranks A1 B2 C3 D4 E5; pick the top 3 (A, B, C)
    scored = pd.DataFrame({"asset_id": list("ABCDE"), "composite": [90, 80, 70, 60, 50.0],
                           "rank": [1, 2, 3, 4, 5], "market_cap": [5, 4, 3, 2, 1.0]})
    selected = scored.head(3).copy()
    selected["is_incumbent"] = False
    out, swaps = sig.apply_correlation_filter(selected, scored, rets, threshold=0.85, min_returns=60)
    # All three picks are > 0.85 with the others. The worst-ranked (C) is handled first: the best
    # candidate below the threshold is D (E is just as correlated, so it is not "lower-correlated").
    assert swaps[0]["out"] == "C" and swaps[0]["in"] == "D"
    # After that, A's and B's baskets include D, so their correlation falls under 0.85 -> no more swaps
    assert len(swaps) == 1, swaps
    assert set(out["asset_id"]) == {"A", "B", "D"}
    # Threshold above every correlation -> nothing changes
    out2, swaps2 = sig.apply_correlation_filter(selected, scored, rets, threshold=0.999, min_returns=60)
    assert swaps2 == [] and set(out2["asset_id"]) == {"A", "B", "C"}
    # No lower-correlated candidate available -> the coin stays
    scored3 = scored[scored["asset_id"] != "D"]
    out3, swaps3 = sig.apply_correlation_filter(selected, scored3, rets, threshold=0.85, min_returns=60)
    assert swaps3 == [] and set(out3["asset_id"]) == {"A", "B", "C"}
    print("ok  correlation filter: swaps worst-ranked offender, only for a lower-correlated candidate")


# ------------------------------------------------------------------ the module rule in the engine
def tiny_panels():
    """12 coins, 220 days of closes up to 2021-03-31, plus a trade day 2021-04-01."""
    rng = np.random.default_rng(3)
    idx = pd.date_range("2020-09-01", "2021-04-01", freq="D")
    coins = [f"C{i:02d}" for i in range(12)]
    drift = np.linspace(-0.004, 0.004, 12)        # C00 falls steadily, C11 rises
    close_ = pd.DataFrame({c: 100 * np.exp(np.cumsum(drift[i] + rng.normal(0, 0.02, len(idx))))
                           for i, c in enumerate(coins)}, index=idx)
    mcap = pd.DataFrame({c: (12 - i) * 1e9 for i, c in enumerate(coins)}, index=idx)
    vol = pd.DataFrame({c: 1e8 for c in coins}, index=idx)
    panels = {"close": close_, "close_ffill": close_.ffill(), "mcap": mcap, "volume": vol}
    eligible = {pd.Timestamp("2021-04-01"): coins}
    return panels, eligible, coins


def test_module_rule_no_lookahead_and_baseline():
    panels, eligible, coins = tiny_panels()
    day = pd.Timestamp("2021-04-01")
    names = {c: c for c in coins}
    off = bt.module_settings()
    assert not bt.modules_on(off)
    for mods in [bt.module_settings(momentum="factor"), bt.module_settings(momentum="filter"),
                 bt.module_settings(vol_weights=True), bt.module_settings(corr_filter=True),
                 bt.module_settings(momentum="filter", momentum_days=30)]:
        log = []
        rule = bt.make_module_targets(mods, names, log)
        t1 = rule(panels, eligible, day, set(), [])
        assert close(sum(t1.values()), 1.0) or sum(t1.values()) < 1.0
        assert max(t1.values()) <= config.WEIGHT_CAP + 1e-12
        # Change every close ON the trade day: the decision must not move (prior-day data only)
        p2 = {k: v.copy() for k, v in panels.items()}
        p2["close"].loc[day] = p2["close"].loc[day] * 50
        p2["close_ffill"] = p2["close"].ffill()
        t2 = rule(p2, eligible, day, set(), [])
        assert t1.keys() == t2.keys() and all(close(t1[k], t2[k]) for k in t1), mods
        assert len(log) == 2
    # Momentum filter: the steadily falling coins must be gone
    log = []
    t = bt.make_module_targets(bt.module_settings(momentum="filter"), names, log)(
        panels, eligible, day, set(), [])
    mom = sig.trailing_return(panels["close"].loc[:"2021-03-31"], 90)
    assert all(mom[c] >= 0 for c in t), "a negative-momentum coin was picked"
    # With all modules off the baseline rule is used unchanged
    base = bt.strategy_targets(panels, eligible, day, set(), [])
    log = []
    same = bt.make_module_targets(off, names, log)(panels, eligible, day, set(), [])
    assert base.keys() == same.keys() and all(close(base[k], same[k]) for k in base)
    print("ok  module rule: weights valid, no lookahead (trade-day closes ignored), off == baseline")


if __name__ == "__main__":
    test_trailing_return()
    test_momentum_factor()
    test_momentum_filter()
    test_volatility_and_inverse_weights()
    test_corr_never_self()
    test_corr_filter_swaps()
    test_module_rule_no_lookahead_and_baseline()
    print("ALL RESEARCH MODULE TESTS PASSED")

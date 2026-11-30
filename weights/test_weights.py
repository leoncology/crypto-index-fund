r"""Plain-assert tests for weights/weights.py. Run:
    .\.venv\Scripts\python.exe weights\test_weights.py
Uses tiny hand-made tables only; no data files, no API calls.
Hand-computed numbers assume the current config: PORTFOLIO_SIZE 10, BUFFER_RANK 15,
WEIGHT_FLOOR 5, WEIGHT_CAP 0.20 (the test stops early if those change).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Make the project root importable so "import config" and "weights.weights" work
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
from weights.weights import cap_weights, score_weights, select_holdings, target_weights  # noqa: E402

assert (config.PORTFOLIO_SIZE, config.BUFFER_RANK, config.WEIGHT_FLOOR, config.WEIGHT_CAP) == \
    (10, 15, 5, 0.20), "hand-computed numbers below assume these config values"


def make_scored(n):
    """A scored table of n coins: coin 'C01' is rank 1, composite falls by 1 per rank."""
    return pd.DataFrame({
        "asset_id": [f"C{r:02d}" for r in range(1, n + 1)],
        "composite": [100.0 - r for r in range(1, n + 1)],
        "rank": list(range(1, n + 1)),
        "market_cap": [1000.0 - r for r in range(1, n + 1)],
    })


def ids(ranks):
    return [f"C{r:02d}" for r in ranks]


def check_basic(weights_df, cash):
    """Rules that must hold for any result."""
    total = weights_df["weight"].sum() + cash
    assert abs(total - 1) < 1e-9, f"weights + cash = {total}, not 1"
    assert (weights_df["weight"] <= config.WEIGHT_CAP + 1e-12).all(), "a weight is above the cap"
    assert (weights_df["weight"] > 0).all(), "a held coin has zero weight (floor broken)"
    # The lowest-scored coin's raw value is exactly FLOOR
    assert abs(weights_df["raw"].min() - config.WEIGHT_FLOOR) < 1e-9


# ---------------- selection with buffer ----------------

def test_no_incumbents():
    sel = select_holdings(make_scored(20), [])
    assert sel["asset_id"].tolist() == ids(range(1, 11))
    print("ok  no incumbents -> top 10 by rank")


def test_incumbent_inside_buffer_kept():
    # Held coin at rank 14 stays and pushes out the rank-10 newcomer
    sel = select_holdings(make_scored(20), ids([14]))
    assert sel["asset_id"].tolist() == ids(list(range(1, 10)) + [14])
    assert sel.set_index("asset_id").loc["C14", "is_incumbent"]
    # Rank 15 is still inside the buffer (<= 15)
    assert "C15" in select_holdings(make_scored(20), ids([15]))["asset_id"].tolist()
    print("ok  incumbent ranked 14 and 15 kept (buffer)")


def test_incumbent_outside_buffer_dropped():
    sel = select_holdings(make_scored(20), ids([16]))
    assert sel["asset_id"].tolist() == ids(range(1, 11))
    print("ok  incumbent ranked 16 dropped")


def test_more_than_ten_incumbents():
    # 12 incumbents at ranks 4..15 all qualify -> keep the 10 best (4..13).
    # Ranks 1-3 are newcomers and get no slot, because no slot is open (literal spec rule).
    sel = select_holdings(make_scored(20), ids(range(4, 16)))
    assert sel["asset_id"].tolist() == ids(range(4, 14))
    print("ok  12 qualifying incumbents -> 10 highest scores kept")


def test_more_than_ten_incumbents_tie():
    # Ranks 10 and 11 have the same composite; rank (from score.py) already gave
    # rank 10 to the higher market cap, so C10 must win the last slot.
    scored = make_scored(20)
    scored.loc[scored["rank"] == 11, "composite"] = scored.loc[scored["rank"] == 10, "composite"].iloc[0]
    scored = scored.sample(frac=1, random_state=0)  # shuffle rows: order must not matter
    sel = select_holdings(scored, ids(range(1, 12)))
    assert sel["asset_id"].tolist() == ids(range(1, 11))
    print("ok  tie at the 10th slot goes to the better rank (higher market cap)")


def test_fewer_than_ten_incumbents():
    # Two incumbents (ranks 12 and 15) kept; 8 slots filled with best newcomers 1..8
    sel = select_holdings(make_scored(20), ids([12, 15]))
    assert sel["asset_id"].tolist() == ids(list(range(1, 9)) + [12, 15])
    print("ok  2 incumbents kept, 8 slots filled by best non-incumbents")


def test_incumbent_left_universe():
    # 'GONE' is held but not in today's universe -> not selected (backtest sells it)
    sel = select_holdings(make_scored(20), ["GONE"] + ids([3]))
    assert "GONE" not in sel["asset_id"].tolist() and len(sel) == 10
    print("ok  incumbent that left the universe is not selected")


def test_universe_smaller_than_ten():
    sel = select_holdings(make_scored(6), ids([2]))
    assert sel["asset_id"].tolist() == ids(range(1, 7))
    print("ok  N = 6 -> hold all 6")


# ---------------- weights ----------------

def test_weights_uncapped_exact():
    # Composites 59..50 -> raw 14..5, sum 95; largest 14/95 = 14.7% < 20%, so no capping
    sel = pd.DataFrame({"asset_id": ids(range(1, 11)), "composite": [59.0 - i for i in range(10)]})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert cash == 0.0
    assert np.allclose(w["raw"], [14 - i for i in range(10)])
    assert np.allclose(w["weight"], [(14 - i) / 95 for i in range(10)])
    print("ok  10 coins uncapped: weights = raw / sum(raw), sum 100%")


def test_weights_cap_needs_two_passes():
    # Composites [96, 21, 1 x 8] -> raw [100, 25, 5 x 8], sum 165.
    # Pass 1: coin 1 = 100/165 = 60.6% -> capped at 20%. 80% left for raw 65.
    #         coin 2 = 25/65 * 0.8 = 30.8% -> still over the cap.
    # Pass 2: coin 2 capped too. 60% left for 8 coins of raw 5 -> 7.5% each.
    assert 25 / 65 * 0.8 > 0.20  # proves one pass is not enough
    sel = pd.DataFrame({"asset_id": ids(range(1, 11)), "composite": [96.0, 21.0] + [1.0] * 8})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert cash == 0.0
    assert np.allclose(w["weight"], [0.20, 0.20] + [0.075] * 8)
    print("ok  cap with two redistribution passes -> [20%, 20%, 7.5% x 8]")


def test_weights_all_equal_scores():
    sel = pd.DataFrame({"asset_id": ids(range(1, 11)), "composite": [50.0] * 10})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert np.allclose(w["weight"], 0.10)
    print("ok  equal scores -> 10% each")


def test_weights_seven_coins():
    # 5 to 9 coins: fully invested, nothing above 20%
    sel = pd.DataFrame({"asset_id": ids(range(1, 8)), "composite": [90, 80, 70, 60, 50, 40, 30.0]})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert cash == 0.0 and abs(w["weight"].sum() - 1) < 1e-9
    print("ok  7 coins -> sum 100%, none above 20%")


def test_weights_five_coins():
    sel = pd.DataFrame({"asset_id": ids(range(1, 6)), "composite": [90, 70, 50, 30, 10.0]})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert np.allclose(w["weight"], 0.20) and cash == 0.0
    print("ok  5 coins -> exactly 20% each, no cash")


def test_weights_fewer_than_five():
    # 3 coins can't hold 100% at <= 20% each: 20% each, 40% stays in USD
    sel = pd.DataFrame({"asset_id": ids(range(1, 4)), "composite": [90, 60, 30.0]})
    w, cash = score_weights(sel)
    check_basic(w, cash)
    assert np.allclose(w["weight"], 0.20) and abs(cash - 0.40) < 1e-9
    # 1 coin: 20% in the coin, 80% cash
    w1, cash1 = score_weights(pd.DataFrame({"asset_id": ["C01"], "composite": [100.0]}))
    check_basic(w1, cash1)
    assert abs(w1["weight"].iloc[0] - 0.20) < 1e-9 and abs(cash1 - 0.80) < 1e-9
    print("ok  3 coins -> 20% each + 40% cash; 1 coin -> 20% + 80% cash")


def test_weights_empty():
    w, cash = score_weights(pd.DataFrame({"asset_id": [], "composite": []}))
    assert len(w) == 0 and cash == 1.0
    print("ok  no coins -> 100% cash")


def test_cap_weights_direct():
    # Raw [1, 1, 1, 1, 96]: big coin capped, the four small ones share 80% -> 20% each
    assert np.allclose(cap_weights(np.array([1, 1, 1, 1, 96.0]), 0.2), [0.2] * 5)
    print("ok  cap_weights direct check")


def test_end_to_end():
    w, cash = target_weights(make_scored(20), ids([13]))
    check_basic(w, cash)
    assert w["asset_id"].tolist() == ids(list(range(1, 10)) + [13]) and cash == 0.0
    print("ok  target_weights end to end")


if __name__ == "__main__":
    test_no_incumbents()
    test_incumbent_inside_buffer_kept()
    test_incumbent_outside_buffer_dropped()
    test_more_than_ten_incumbents()
    test_more_than_ten_incumbents_tie()
    test_fewer_than_ten_incumbents()
    test_incumbent_left_universe()
    test_universe_smaller_than_ten()
    test_weights_uncapped_exact()
    test_weights_cap_needs_two_passes()
    test_weights_all_equal_scores()
    test_weights_seven_coins()
    test_weights_five_coins()
    test_weights_fewer_than_five()
    test_weights_empty()
    test_cap_weights_direct()
    test_end_to_end()
    print("ALL WEIGHTS TESTS PASSED")

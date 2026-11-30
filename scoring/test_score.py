r"""Plain-assert tests for scoring/score.py. Run:
    .\.venv\Scripts\python.exe scoring\test_score.py
Uses tiny hand-made tables only; no data files, no API calls.
"""

import sys
from pathlib import Path

import pandas as pd

# Make the project root importable so "import config" and "scoring.score" work
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
from scoring.score import score_universe  # noqa: E402


def close(a, b, tol=1e-9):
    return abs(a - b) < tol


def test_hand_made_four_coins():
    # Turnover: A 0.01, B 0.10, C 0.20, D 0.01 (A and D tie; A has the bigger cap)
    table = pd.DataFrame({
        "asset_id": ["D", "C", "B", "A"],          # deliberately out of order
        "market_cap": [100.0, 200.0, 500.0, 1000.0],
        "avg_volume_30d": [1.0, 40.0, 50.0, 10.0],
    })
    out = score_universe(table).set_index("asset_id")

    # Turnover ranks: C 1, B 2, A 3 (wins the tie with D on market cap), D 4
    assert out.loc[["C", "B", "A", "D"], "turnover_rank"].tolist() == [1, 2, 3, 4]
    # Market-cap ranks: A 1, B 2, C 3, D 4
    assert out.loc[["A", "B", "C", "D"], "mcap_rank"].tolist() == [1, 2, 3, 4]

    # N = 4: score = 1 + 99 * (4 - rank) / 3 -> ranks 1..4 give 100, 67, 34, 1
    assert out.loc[["C", "B", "A", "D"], "turnover_score"].tolist() == [100, 67, 34, 1]
    assert out.loc[["A", "B", "C", "D"], "mcap_score"].tolist() == [100, 67, 34, 1]

    # Composite with config weights; with 50/50 A, B, C all score 67 and D scores 1
    for coin in "ABCD":
        expected = (config.SCORE_WEIGHT_TURNOVER * out.loc[coin, "turnover_score"]
                    + config.SCORE_WEIGHT_MCAP * out.loc[coin, "mcap_score"])
        assert close(out.loc[coin, "composite"], expected)
    if config.SCORE_WEIGHT_TURNOVER == 0.5 and config.SCORE_WEIGHT_MCAP == 0.5:
        assert [out.loc[c, "composite"] for c in "ABCD"] == [67, 67, 67, 1]
        # Three-way tie on composite -> broken by higher market cap: A, B, C, then D
        assert out.loc[["A", "B", "C", "D"], "rank"].tolist() == [1, 2, 3, 4]

    # Output is sorted best first
    assert score_universe(table)["asset_id"].tolist() == ["A", "B", "C", "D"]
    print("ok  hand-made 4-coin table (factor ranks, scores, composite, tie-break)")


def test_n_equals_one():
    # N = 1 would divide by N - 1 = 0; the lone coin gets 100 on each factor
    out = score_universe(pd.DataFrame({
        "asset_id": ["BTC"], "market_cap": [1e12], "avg_volume_30d": [3e10]}))
    assert out.loc[0, "turnover_score"] == 100 and out.loc[0, "mcap_score"] == 100
    assert out.loc[0, "composite"] == 100 and out.loc[0, "rank"] == 1
    print("ok  N = 1 (no divide by zero)")


def test_n_equals_two():
    out = score_universe(pd.DataFrame({
        "asset_id": ["X", "Y"], "market_cap": [10.0, 5.0], "avg_volume_30d": [1.0, 1.0]}))
    out = out.set_index("asset_id")
    # Y has higher turnover (0.2 vs 0.1), X higher cap; best gets 100, worst gets 1
    assert out.loc["Y", "turnover_score"] == 100 and out.loc["X", "turnover_score"] == 1
    assert out.loc["X", "mcap_score"] == 100 and out.loc["Y", "mcap_score"] == 1
    # Both composite 50.5 -> tie -> X wins on market cap
    assert out.loc["X", "rank"] == 1 and out.loc["Y", "rank"] == 2
    print("ok  N = 2 (scores 100 and 1, tie broken by market cap)")


def test_bad_input():
    good = {"asset_id": ["A"], "market_cap": [1.0], "avg_volume_30d": [1.0]}
    for broken in [
        {k: v for k, v in good.items() if k != "avg_volume_30d"},  # missing column
        {**good, "market_cap": [0.0]},                             # zero market cap
        {"asset_id": ["A", "A"], "market_cap": [1.0, 2.0], "avg_volume_30d": [1.0, 1.0]},
    ]:
        try:
            score_universe(pd.DataFrame(broken))
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {broken}")
    # Empty universe: no error, empty result
    empty = score_universe(pd.DataFrame(columns=["asset_id", "market_cap", "avg_volume_30d"]))
    assert len(empty) == 0 and "rank" in empty.columns
    print("ok  bad input raises, empty universe returns empty table")


if __name__ == "__main__":
    test_hand_made_four_coins()
    test_n_equals_one()
    test_n_equals_two()
    test_bad_input()
    print("ALL SCORING TESTS PASSED")

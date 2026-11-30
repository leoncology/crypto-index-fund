"""Tests for live\\run_live_rebalance.py using a FAKE exchange. No Coinbase call, no key, no money.

Run:  .\\.venv\\Scripts\\python.exe tests\\test_live_rebalance.py
"""

import builtins
import shutil
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from live import run_live_rebalance as rl  # noqa: E402

DATE = "2026-11-01"  # a month whose data is already in data/clean


class FakeExchange:
    """Pretends to be Coinbase. Fills every order in full, except products listed in `never_fill`."""

    def __init__(self, usd, never_fill=()):
        assets = pd.read_csv(config.CLEAN_DATA_DIR / "assets.csv")
        px = pd.read_csv(config.CLEAN_DATA_DIR / "prices_daily.csv")
        px = px[px["date"] == "2026-10-31"].set_index("asset_id")["close"]
        # product -> price at the 2026-10-31 close, used as the fake market price
        self.price = {p: float(px[a]) for a, p in zip(assets["asset_id"], assets["coinbase_product"])
                      if isinstance(p, str) and a in px.index}
        self.bal = {"USD": usd}
        self.never_fill = set(never_fill)
        self.orders = {}       # order_id -> dict
        self.cancelled = []

    def balances(self):
        return dict(self.bal)

    def meta(self, product_id):
        return {"product_id": product_id, "base_increment": "0.00000001", "quote_increment": "0.00000001",
                "base_min_size": "0.00000001", "quote_min_size": 1.0, "disabled": False}

    def quotes(self, product_ids):
        return {p: (self.price[p] * 0.9995, self.price[p] * 1.0005) for p in product_ids}  # bid, ask

    def place(self, order):
        oid = f"id{len(self.orders)}"
        self.orders[oid] = dict(order, state="OPEN" if order["product_id"] in self.never_fill else "FILLED")
        o = self.orders[oid]
        if o["state"] == "FILLED":  # move the fake balances like a real fill would
            usd, base = float(o["size"] * o["price"]), o["product_id"].split("-")[0]
            sign = 1 if o["side"] == "buy" else -1
            self.bal[base] = self.bal.get(base, 0.0) + sign * float(o["size"])
            self.bal["USD"] -= sign * usd + usd * 0.005
        return oid, ""

    def status(self, oid):
        o = self.orders[oid]
        filled = o["state"] == "FILLED"
        usd = float(o["size"] * o["price"]) if filled else 0.0
        return {"status": o["state"], "filled_size": float(o["size"]) if filled else 0.0,
                "avg_price": float(o["price"]) if filled else 0.0, "filled_value": usd, "fees": usd * 0.005}

    def cancel(self, ids):
        for i in ids:
            self.orders[i]["state"] = "CANCELLED"
            self.cancelled.append(i)


def run(tmp, ex, live, typed="PLACE ORDERS"):
    builtins.input = lambda *_: typed  # stand in for Leon typing at the keyboard
    args = ["--date", DATE, "--results-dir", str(tmp / "results"), "--live-dir", str(tmp / "live")]
    return rl.main(args + (["--live"] if live else []), ex=ex)


def main():
    real_input = builtins.input
    tmp = Path(tempfile.mkdtemp())
    (tmp / "results").mkdir()
    rl.time.sleep = lambda *_: None                 # no real waiting in the test
    config.LIVE_ORDER_WAIT_MINUTES = 0.0001         # give up on unfilled orders almost at once
    real_trades = (config.RESULTS_DIR / "trades.csv").read_bytes()
    try:
        # 1. rounding and sizing helpers
        assert rl.round_down(1.23456789, "0.001") == Decimal("1.234")
        assert rl.text(Decimal("0.00000010")) == "0.00000010"       # never "1E-7"
        share = config.LIVE_MAX_ORDER_SHARE
        config.LIVE_MAX_ORDER_SHARE = 2.0  # one-coin toy funds below need ~100% orders (ask > mid); the cap is tested after
        m = {"product_id": "X-USD", "base_increment": "0.01", "quote_increment": "0.01",
             "base_min_size": "0.01", "quote_min_size": 1.0, "disabled": False}
        # Fund: 2 X at $10 (=$20), target 0 for X and 100% for Y -> sell ALL of X, at the ask
        sells = rl.size_orders({"X": 2.0}, 0.0, {"Y": 1.0}, {"X": (9.99, 10.01), "Y": (4.99, 5.01)},
                               {"X": m, "Y": m}, "sell")
        assert len(sells) == 1 and sells[0]["size"] == Decimal("2.00") and sells[0]["price"] == Decimal("10.01")
        # Buys never plan to spend more than cash minus the fee buffer, and rest at the bid
        buys = rl.size_orders({}, 20.0, {"Y": 1.0}, {"Y": (4.99, 5.01)}, {"Y": m}, "buy")
        assert buys[0]["price"] == Decimal("4.99") and buys[0]["usd"] <= 20 * (1 - config.LIVE_CASH_BUFFER)
        # An order over the safety cap (35% of the fund) stops the whole run
        config.LIVE_MAX_ORDER_SHARE = share
        try:
            rl.size_orders({}, 100.0, {"Y": 1.0}, {"Y": (4.99, 5.01)}, {"Y": m}, "buy")
            raise AssertionError("the cap should have stopped this")
        except SystemExit as e:
            assert "LIVE_MAX_ORDER_SHARE" in str(e)
        # A $1.50 trade is skipped by the $2 rule
        tiny = rl.size_orders({}, 1.5, {"Y": 1.0}, {"Y": (4.99, 5.01)}, {"Y": m}, "buy")
        assert tiny[0]["skip_reason"] == "under $2"

        # 2. dry run: nothing is sent, nothing is written to trades.csv
        ex = FakeExchange(usd=100.0)
        out = run(tmp, ex, live=False)
        assert len(ex.orders) == 0 and not (tmp / "results" / "trades.csv").exists()
        assert len([o for o in out["buys"] if not o["skip_reason"]]) == 10

        # 3. --live but the confirmation is not typed: nothing is sent
        assert run(tmp, ex, live=True, typed="yes") is None and len(ex.orders) == 0

        # 4. no USD in the account: stops before any order
        try:
            run(tmp, FakeExchange(usd=0.0), live=True)
            raise AssertionError("should have stopped")
        except SystemExit as e:
            assert "STOP" in str(e) and "$0.00" in str(e)

        # 4b. a $20 fund: weights under $2 are skipped, nothing overspends, the fund file matches the account
        small = tmp / "small"
        (small / "results").mkdir(parents=True)
        ex20 = FakeExchange(usd=20.0)
        run(small, ex20, live=True)
        tr20 = pd.read_csv(small / "results" / "trades.csv")
        n_filled = int((tr20["status"] == "filled").sum())
        assert 3 <= n_filled < 10, n_filled
        assert (tr20.loc[tr20["status"] == "skipped", "skip_reason"] == "under $2").all()
        assert ex20.bal["USD"] >= 0                     # never spent more than was there
        _, cash20 = rl.load_state(small / "live")
        assert abs(cash20 - ex20.bal["USD"]) < 1e-6
        print(f"$20 fund: {n_filled} coins bought, ${cash20:.2f} left as USD")

        # 5. confirmed live run where SOL never fills: 9 fills, SOL cancelled, cash stays positive
        ex = FakeExchange(usd=100.0, never_fill={"SOL-USD"})
        run(tmp, ex, live=True)
        assert len(ex.orders) == 10 and len(ex.cancelled) == 1
        tr = pd.read_csv(tmp / "results" / "trades.csv")
        assert (tr["mode"] == "LIVE").all() and (tr["status"] == "filled").sum() == 9
        assert tr.loc[tr["coin"] == "SOL", "skip_reason"].item() == "not filled in time"
        units, cash = rl.load_state(tmp / "live")
        assert len(units) == 9 and 10 < cash < 16, cash   # SOL's ~$12 is still cash
        assert abs(cash - ex.bal["USD"]) < 1e-6           # the fund file agrees with the (fake) account

        # 6. run again: only the missing SOL is retried, and now it fills
        ex.never_fill = set()
        before = len(ex.orders)
        run(tmp, ex, live=True)
        new = list(ex.orders.values())[before:]
        assert [o["product_id"] for o in new] == ["SOL-USD"], [o["product_id"] for o in new]
        units, cash = rl.load_state(tmp / "live")
        assert len(units) == 10 and 0 <= cash < 3, cash
        assert abs(cash - ex.bal["USD"]) < 1e-6

        # 7. the real trades.csv was never touched
        assert (config.RESULTS_DIR / "trades.csv").read_bytes() == real_trades
        print("ALL LIVE REBALANCE TESTS PASSED (fake exchange, no Coinbase calls)")
    finally:
        builtins.input = real_input
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

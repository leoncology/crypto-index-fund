"""LIVE rebalance on Coinbase Advanced. REAL MONEY. Only Leon runs this with --live.

    .\\.venv\\Scripts\\python.exe live\\run_live_rebalance.py --date 2026-12-01          dry run: shows the orders, sends none
    .\\.venv\\Scripts\\python.exe live\\run_live_rebalance.py --date 2026-12-01 --live   asks you to type PLACE ORDERS, then trades

What it does:
  1. Targets: the same universe, scoring and weights as the paper rebalance, from data up to the close of D-1.
  2. Sizes each order from LIVE Coinbase prices (not the D-1 close): target dollars minus what the fund holds.
  3. Sells first, then buys with the cash that is really there. Every order is a POST-ONLY LIMIT order
     (buy at the best bid, sell at the best ask), so it can only earn the maker fee and can never cross the spread.
  4. Waits config.LIVE_ORDER_WAIT_MINUTES, cancels whatever has not filled, and records only what really filled.
  5. Logs real fills to results/trades.csv (mode LIVE) and keeps the live fund in results/live/.

ASSUMPTIONS AND LIMITS (read before trusting it):
  L1  The fund's cash is ALL the USD available in Coinbase on each run, so a deposit joins the fund at the
      next run (logged as cash_added_usd). The fund's coins are the ones in results/live/portfolio.csv;
      other coins in the account are never touched. Keep no other USD in the account.
  L1b With a small fund many weights come out under $2 and are skipped (spec rule), so that money stays USD.
      With $20, roughly the 5 largest weights get bought and about a third stays cash.
  L2  Post-only orders may not fill. Unfilled dollars stay as they were; running the script again for the
      same date tries again for the part that is still missing. So one month can take more than one run.
  L3  Weights come from the D-1 close but orders use today's prices. Run it on the 1st; the later in the month,
      the staler the weights.
  L4  Skips any trade under $2, under the Coinbase minimum, or on a product Coinbase has disabled.
  L5  If the script is killed mid-run, open orders are cancelled on the way out, and fills seen so far are saved.
      If the PC loses power instead, check Coinbase for open orders and fix portfolio.csv by hand.
  L6  The fee recorded is the fee Coinbase reports for each order, not an estimate.
  L7  Same lookahead and survivorship notes as the backtest apply to the universe (today's flags and listings).
  L8  Every sale is a taxable event. trades.csv keeps date, quantity, price and fee for each fill.
"""

import argparse
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent  # project root
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import run_backtest as rb  # noqa: E402  (trade columns, holdings rows, minimum-trade rule)
from paper import run_rebalance as paper  # noqa: E402  (universe, targets, portfolio file helpers)

DONE = {"FILLED", "CANCELLED", "EXPIRED", "FAILED"}  # order states that will not change any more
CONFIRM_WORDS = "PLACE ORDERS"                       # what Leon must type before any order is sent
LOG_COLUMNS = ["rebalance_date", "run_at_utc", "cash_added_usd", "value_before_usd", "value_after_usd",
               "fees_usd", "n_filled", "n_unfilled", "n_skipped"]


# ------------------------------------------------------------------ small helpers
def round_down(value, increment):
    """Round down to Coinbase's step size (e.g. 0.00000001 BTC), as exact decimals, never floats."""
    inc = Decimal(str(increment))
    return (Decimal(str(value)) // inc) * inc


def text(d):
    """Decimal -> plain string like '0.00012300' (Coinbase wants strings, and no 1E-7 style)."""
    return format(d, "f")


def load_state(live_dir):
    """Return (units, cash) as last saved. No file yet = no coins and $0 (the real cash comes from Coinbase, L1)."""
    if not (live_dir / "portfolio.csv").exists():
        return {}, 0.0
    return paper.load_portfolio(live_dir)


# ------------------------------------------------------------------ sizing (pure maths, no network)
def size_orders(units, cash, targets, quotes, meta, side):
    """Work out the sell orders or the buy orders. Sends nothing.

    units    asset -> units the fund holds        cash     USD the fund holds
    targets  asset -> target weight (0 to 1)      quotes   asset -> (best bid, best ask)
    meta     asset -> Coinbase product facts (product_id, base_increment, quote_increment, minimums, disabled)
    Returns a list of dicts; each has skip_reason "" (will be sent) or the reason it is skipped.
    """
    mid = {c: (b + a) / 2 for c, (b, a) in quotes.items()}  # middle of bid and ask, to value the fund
    value = cash + sum(u * mid[c] for c, u in units.items())
    orders = []
    for c in sorted(set(units) | set(targets)):
        held_usd = units.get(c, 0.0) * mid[c]
        diff = targets.get(c, 0.0) * value - held_usd  # + means buy, - means sell
        if (side == "sell") != (diff < 0) or abs(diff) < rb.DUST_USD:
            continue  # this coin belongs to the other side, or needs no trade
        m = meta[c]
        bid, ask = quotes[c]
        price = round_down(ask if side == "sell" else bid, m["quote_increment"])  # rest on our own side of the book
        if side == "sell" and targets.get(c, 0.0) == 0:
            size = round_down(units[c], m["base_increment"])  # leaving the fund: sell every unit
        else:
            size = round_down(abs(diff) / float(price), m["base_increment"])
        orders.append({"asset": c, "product_id": m["product_id"], "side": side, "usd": float(size * price),
                       "price": price, "size": size, "skip_reason": "", "meta": m})
    if side == "buy":
        # Never plan to spend more than the cash that is there, minus a buffer for fees
        budget = cash * (1 - config.LIVE_CASH_BUFFER)
        total = sum(o["usd"] for o in orders)
        if total > budget > 0:
            for o in orders:
                o["size"] = round_down(float(o["size"]) * budget / total, o["meta"]["base_increment"])
                o["usd"] = float(o["size"] * o["price"])
        elif budget <= 0:
            for o in orders:
                o["skip_reason"] = "no cash"
    for o in orders:
        m = o["meta"]
        if o["skip_reason"]:
            continue
        if m["disabled"]:
            o["skip_reason"] = "trading disabled on Coinbase"
        elif o["size"] < Decimal(str(m["base_min_size"])):
            o["skip_reason"] = "below venue minimum"
        else:
            o["skip_reason"] = rb.min_trade_reason(o["usd"], m["quote_min_size"])  # "under $2" etc.
        # A sizing bug would show up as one huge order; weights cap at 20%, so anything far above that is wrong
        if not o["skip_reason"] and o["usd"] > config.LIVE_MAX_ORDER_SHARE * value:
            sys.exit(f"STOP: a {side} of ${o['usd']:.2f} in {m['product_id']} is over "
                     f"{config.LIVE_MAX_ORDER_SHARE:.0%} of the ${value:.2f} fund (LIVE_MAX_ORDER_SHARE). "
                     f"Nothing was sent.")
    return orders


# ------------------------------------------------------------------ Coinbase (the only part that talks to the exchange)
class CoinbaseExchange:
    """Thin wrapper around the official SDK, so the logic above can be tested with a fake one."""

    def __init__(self):
        from live.check_connection import make_client  # reads the key from .env; never prints it
        self.client = make_client()

    def balances(self):
        accounts = self.client.get_accounts(limit=250).to_dict().get("accounts", [])
        return {a["currency"]: float(a["available_balance"]["value"]) for a in accounts}

    def meta(self, product_id):
        p = self.client.get_product(product_id).to_dict()
        blocked = any(p.get(k) for k in ["is_disabled", "trading_disabled", "cancel_only", "view_only", "auction_mode"])
        return {"product_id": product_id, "base_increment": p["base_increment"],
                "quote_increment": p["quote_increment"], "base_min_size": p["base_min_size"],
                "quote_min_size": float(p["quote_min_size"]), "disabled": bool(blocked)}

    def quotes(self, product_ids):
        books = self.client.get_best_bid_ask(product_ids=product_ids).to_dict()["pricebooks"]
        return {b["product_id"]: (float(b["bids"][0]["price"]), float(b["asks"][0]["price"])) for b in books}

    def place(self, order):
        """Send one post-only limit order. Returns (order_id, "") or (None, why it was refused)."""
        r = self.client.limit_order_gtc(client_order_id=str(uuid.uuid4()), product_id=order["product_id"],
                                        side=order["side"].upper(), base_size=text(order["size"]),
                                        limit_price=text(order["price"]), post_only=True).to_dict()
        if r.get("success"):
            return r["success_response"]["order_id"], ""
        err = r.get("error_response") or {}
        return None, str(err.get("message") or err.get("error") or "refused by Coinbase")

    def status(self, order_id):
        o = self.client.get_order(order_id).to_dict()["order"]
        return {"status": o["status"], "filled_size": float(o.get("filled_size") or 0),
                "avg_price": float(o.get("average_filled_price") or 0),
                "filled_value": float(o.get("filled_value") or 0), "fees": float(o.get("total_fees") or 0)}

    def cancel(self, order_ids):
        self.client.cancel_orders(order_ids=order_ids)


# ------------------------------------------------------------------ sending and waiting
def run_batch(ex, orders, wait_minutes, poll_seconds, sleep=time.sleep):
    """Send the orders, wait for fills, cancel leftovers. Adds a "result" dict to every order sent."""
    live = {}  # order_id -> order, for the orders Coinbase accepted
    try:
        for o in orders:
            if o["skip_reason"]:
                continue
            oid, why = ex.place(o)
            if oid is None:
                o["skip_reason"] = f"refused: {why}"[:80]
                print(f"  refused   {o['side']:<4} {o['product_id']:<12} {why}")
                continue
            live[oid] = o
            print(f"  placed    {o['side']:<4} {o['product_id']:<12} {text(o['size'])} @ {text(o['price'])}")
        deadline = time.time() + wait_minutes * 60
        while live and time.time() < deadline:
            states = {oid: ex.status(oid) for oid in live}
            n_open = sum(s["status"] not in DONE for s in states.values())
            if n_open == 0:
                break
            print(f"  waiting: {n_open} of {len(live)} orders still open...", flush=True)
            sleep(poll_seconds)
    finally:
        # Always runs, even on Ctrl+C or an error: never leave an order resting on the exchange (L5)
        still_open = [oid for oid in live if ex.status(oid)["status"] not in DONE]
        if still_open:
            ex.cancel(still_open)
            print(f"  cancelled {len(still_open)} unfilled order(s)")
            sleep(3)  # give Coinbase a moment to settle the cancels before the final read
        for oid, o in live.items():
            o["result"] = ex.status(oid)  # what REALLY filled, as Coinbase reports it


def apply_fills(orders, units, cash):
    """Move the fund's units and cash by the real fills. Returns the new cash."""
    for o in orders:
        r = o.get("result")
        if not r or r["filled_size"] <= 0:
            continue
        c = o["asset"]
        if o["side"] == "sell":
            units[c] = units.get(c, 0.0) - r["filled_size"]
            cash += r["filled_value"] - r["fees"]   # proceeds minus the fee
            if units[c] <= rb.DUST:
                units.pop(c)                        # sold out: drop the empty row
        else:
            units[c] = units.get(c, 0.0) + r["filled_size"]
            cash -= r["filled_value"] + r["fees"]   # cost plus the fee
    return cash


def trade_rows(orders, names, date_str):
    """Rows for results/trades.csv: real fills are "filled"; everything else is "skipped" with the reason."""
    rows = []
    for o in orders:
        r = o.get("result") or {"filled_size": 0.0, "avg_price": 0.0, "fees": 0.0}
        filled = r["filled_size"] > 0
        partial = filled and r["filled_size"] < float(o["size"]) * 0.999
        reason = o["skip_reason"] or ("" if filled else "not filled in time")
        if partial:
            reason = "partial fill, rest cancelled"
        rows.append({"timestamp": date_str, "coin": names.get(o["asset"], o["asset"]), "side": o["side"],
                     "qty": r["filled_size"] if filled else float(o["size"]),
                     "price_usd": r["avg_price"] if filled else float(o["price"]),
                     "fee_usd": r["fees"], "status": "filled" if filled else "skipped",
                     "skip_reason": reason, "mode": config.LIVE_MODE})
    return rows


def show(orders, names, title):
    print(title)
    if not orders:
        print("  (none)")
    for o in orders:
        note = f"SKIP: {o['skip_reason']}" if o["skip_reason"] else "post-only limit"
        print(f"  {o['side']:<4} {names.get(o['asset'], o['asset']):<6} ${o['usd']:>7.2f}  "
              f"{text(o['size'])} @ {text(o['price'])}  {note}")


# ------------------------------------------------------------------ main
def main(argv=None, ex=None):
    p = argparse.ArgumentParser(description="LIVE rebalance. Real money. Dry run unless --live.")
    p.add_argument("--date", required=True, help="rebalance date YYYY-MM-DD (the 1st of a month)")
    p.add_argument("--live", action="store_true", help="send real orders after you type the confirmation")
    p.add_argument("--clean-dir", type=Path, default=config.CLEAN_DATA_DIR)
    p.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    p.add_argument("--live-dir", type=Path, default=config.LIVE_DIR)
    args = p.parse_args(argv)
    day = pd.Timestamp(args.date)
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    if day.day != config.REBALANCE_DAY:
        sys.exit(f"--date must be day {config.REBALANCE_DAY} of a month")
    if day > today:
        sys.exit(f"{args.date} has not arrived yet (today UTC is {today.date()}).")
    args.live_dir.mkdir(parents=True, exist_ok=True)

    # ---- 1. the fund's cash = all USD available in Coinbase (read-only call, L1) ----
    units, saved_cash = load_state(args.live_dir)
    ex = ex or CoinbaseExchange()
    bal = ex.balances()
    cash = bal.get("USD", 0.0)
    cash_added = cash - saved_cash  # + = a deposit since the last run, - = money taken out
    if cash < 0.01 and not units:
        sys.exit("STOP: Coinbase shows $0.00 USD available and the fund holds no coins. "
                 "Deposit USD (not USDC) first.")

    # ---- 2. targets: exactly the paper rules, with the LIVE fund's coins as incumbents ----
    uni = paper.universe_for(day, args.clean_dir)  # stops here if the data does not reach D-1
    universe_file = args.live_dir / f"universe_{args.date}.csv"
    uni.to_csv(universe_file, index=False)
    warnings = []
    plan = paper.plan_rebalance(day, args.clean_dir, args.clean_dir / "coinbase_listings.csv",
                                universe_file, units, cash, warnings)
    targets, names = plan["targets"], plan["names"]
    assets = pd.read_csv(args.clean_dir / "assets.csv")
    product = dict(zip(assets["asset_id"], assets["coinbase_product"]))  # asset -> e.g. "SOL-USD"
    coins = sorted(set(units) | set(targets))
    missing = [names.get(c, c) for c in coins if not isinstance(product.get(c), str)]
    if missing:
        sys.exit(f"STOP: no Coinbase USD product for {missing}.")

    # ---- 3. live facts from Coinbase (read-only calls) ----
    for c, u in units.items():
        have = bal.get(product[c].split("-")[0], 0.0)
        if have < u * 0.999999:
            sys.exit(f"STOP: the fund file says {u} {names.get(c, c)} but Coinbase shows {have}. Nothing was sent.")
    meta = {c: ex.meta(product[c]) for c in coins}

    def fresh_quotes():
        q = ex.quotes([product[c] for c in coins])
        return {c: q[product[c]] for c in coins}

    quotes = fresh_quotes()
    value_before = cash + sum(u * sum(quotes[c]) / 2 for c, u in units.items())
    stale = (today - day).days
    print(f"LIVE rebalance {args.date} | weights from the close of {(day - pd.Timedelta(days=1)).date()} | "
          f"fund value now ${value_before:.2f} (${cash:.2f} cash, {len(units)} coins)")
    if abs(cash_added) >= 0.01:
        print(f"  USD in Coinbase changed by ${cash_added:+.2f} since the last run; it is part of the fund now.")
    if stale > 1:
        print(f"  warning: the weights are {stale} days old (L3).")
    for w in warnings:
        print("  warning: " + w)

    sells = size_orders(units, cash, targets, quotes, meta, "sell")
    cash_if_sold = cash + sum(o["usd"] for o in sells if not o["skip_reason"])  # for the preview only
    buys = size_orders(units, cash_if_sold, targets, quotes, meta, "buy")
    show(sells, names, "Sells (sent first):")
    show(buys, names, "Buys (re-sized after the sells, from the cash really there):")

    if not args.live:
        print("DRY RUN. No orders were sent. Add --live to trade.")
        return {"sells": sells, "buys": buys}
    if not any(not o["skip_reason"] for o in sells + buys):
        print("Nothing to trade.")
        return {"sells": sells, "buys": buys}

    # ---- 3. manual approval (spec: Leon approves every trade list) ----
    print(f"\nThis sends REAL orders with REAL money. Type {CONFIRM_WORDS} to continue, anything else to stop.")
    try:
        typed = input("> ").strip()
    except EOFError:  # no keyboard attached (e.g. started by a program): never trade
        typed = ""
    if typed != CONFIRM_WORDS:
        print("Not confirmed. No orders were sent.")
        return None

    # ---- 4. sells, then buys ----
    date_str = str(datetime.now(timezone.utc).date())  # the day the fills really happened
    done = []
    try:
        print("Sending sells...")
        run_batch(ex, sells, config.LIVE_ORDER_WAIT_MINUTES, config.LIVE_POLL_SECONDS)
        cash = apply_fills(sells, units, cash)
        done += sells
        # Size the buys from the smaller of our own sum and what Coinbase really shows, so we never overspend
        cash = min(cash, ex.balances().get("USD", 0.0))
        quotes = fresh_quotes()  # prices moved while we waited: size the buys from fresh ones
        buys = size_orders(units, cash, targets, quotes, meta, "buy")
        show(buys, names, "Buys, final sizes:")
        print("Sending buys...")
        run_batch(ex, buys, config.LIVE_ORDER_WAIT_MINUTES, config.LIVE_POLL_SECONDS)
        cash = apply_fills(buys, units, cash)
        done += buys
    finally:
        # ---- 5. always save what really happened, even if something above failed ----
        rows = trade_rows(done, names, date_str)
        if rows:
            trades_file = args.results_dir / "trades.csv"
            new = pd.DataFrame(rows, columns=rb.TRADE_COLUMNS)
            old = pd.read_csv(trades_file) if trades_file.exists() else None
            pd.concat([old, new], ignore_index=True).to_csv(trades_file, index=False)  # earlier rows are kept
        paper.save_portfolio(args.live_dir, units, cash, names)
        mids = {c: sum(quotes[c]) / 2 for c in coins}
        hold = rb.holdings_rows(pd.Timestamp(date_str), units, cash, mids, targets, names)
        paper.append_csv(args.live_dir / "holdings.csv", pd.DataFrame(hold, columns=rb.HOLDING_COLUMNS))
        value_after = cash + sum(u * mids[c] for c, u in units.items())
        n_filled = sum(r["status"] == "filled" for r in rows)
        n_unfilled = sum(r["skip_reason"] in ("not filled in time", "partial fill, rest cancelled") for r in rows)
        paper.append_csv(args.live_dir / "rebalance_log.csv", pd.DataFrame([{
            "rebalance_date": args.date, "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "cash_added_usd": cash_added, "value_before_usd": value_before, "value_after_usd": value_after,
            "fees_usd": sum(r["fee_usd"] for r in rows), "n_filled": n_filled, "n_unfilled": n_unfilled,
            "n_skipped": sum(r["status"] == "skipped" and r["skip_reason"] != "not filled in time"
                             for r in rows)}], columns=LOG_COLUMNS))
        print(f"\nLIVE RUN DONE: {n_filled} order(s) filled, {n_unfilled} not fully filled | "
              f"fund value ${value_after:.2f} (${cash:.2f} cash) | saved to {args.live_dir}")
        if n_unfilled:
            print("Run the same command again to retry the part that did not fill (L2).")
    return {"sells": sells, "buys": buys}


if __name__ == "__main__":
    main()

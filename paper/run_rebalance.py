"""Task 9: paper trading. Work out one monthly rebalance for the PAPER portfolio.

THIS FILE PLACES NO ORDERS. It makes no API calls at all (it only reads CSV files), no
authenticated calls, and it contains no trading code. Every "trade" it writes is an INTENDED trade,
priced at the PRIOR-DAY CLOSE and marked status "intended", never "filled". Nothing was bought or sold.

What it does for a rebalance date D (the 1st of a month), using only data up to the close of D-1:
  1. Universe on D: the six screens of universe/build_universe.py (screen_one_date), fed with data
     cut off at D-1. The coins and the screen columns are saved to results/paper/universe_<D>.csv.
  2. Score, select and weight with the backtest's own functions (backtest/run_backtest.py
     decision_table, scoring/score.py score_universe, weights/weights.py target_weights).
     Incumbents for the buffer rule = the coins in the current paper portfolio.
  3. Trades with the backtest's own execute_rebalance: sells first, then buys; taker fee 0.90% plus
     slippage (0.10% / 0.30%) as an ESTIMATE; trades under $2 or under the Coinbase venue minimum
     are skipped and the money stays in USD.
  4. Writes results/rebalance_preview.csv (dashboard columns:
     coin, action (enter/exit/hold), current_weight, target_weight, trade_usd).
  5. Only with --log: appends the intended trades to results/trades.csv (mode PAPER) and updates the
     paper portfolio in results/paper/. Without --log nothing but the preview (and the universe
     record) is written.

Paper portfolio state (kept apart, so the backtest's results/holdings.csv is never touched):
    results/paper/portfolio.csv       asset_id, coin, units  (one "USD" row for cash). Missing = $100 cash.
    results/paper/holdings.csv        dashboard holdings columns, one block per logged rebalance
    results/paper/rebalance_log.csv   one row per logged rebalance date (stops double logging)

ASSUMPTIONS (read these before trusting a number):
  P1  Prices: decision AND intended trade prices are the close of D-1 (Blockworks daily row dated
      D-1, which closes at 00:00 UTC on D). The backtest instead fills at D's close; a real order
      would fill at whatever the market gives on D, so these prices are estimates.
  P2  Fees and slippage are the backtest's placeholders (taker 0.90%, slippage 0.10%/0.30%,
      times config.COST_MULTIPLIER), unverified. Check them in the Coinbase order preview.
  P3  Point in time: the universe is built from tables cut at D-1. Scoring uses as_of_prior_day,
      which refuses any row dated D or later. Today's stablecoin/wrapped flags and today's Coinbase
      product list are used (same lookahead and survivorship notes as the backtest, A3).
  P4  A coin that passes the screens but has no market cap at D-1, no volume in D-30..D-1 or no
      close at D-1 is not scored (warning printed), the same rule as backtest A7/A8.
  P5  A HELD coin with no close at D-1 is valued and sold at its last known close (warning printed).
  P6  The preview has a "USD" row for cash: its trade_usd is 0 (cash is not traded); the change in
      cash comes from the coin trades and the estimated fees, which are printed.
      trade_usd per coin = intended notional before fees, + buy / - sell, 0 if skipped or none.
  P7  trades.csv timestamp = D (the rebalance date), price_usd = D-1 close with slippage.
  P8  --log refuses a date that is already logged or earlier than the last logged date, and a
      date that already has PAPER rows in trades.csv, so the same month can never be logged twice.
  P9  This is not a backtest and reports no performance. It is a preview of what the rules pick.

Run:
    .\\.venv\\Scripts\\python.exe paper\\run_rebalance.py --date 2026-11-01          (preview only)
    .\\.venv\\Scripts\\python.exe paper\\run_rebalance.py --date 2026-12-01 --log    (log intended trades)
Data must reach D-1. For a month after 2026-10, first run data\\pull_blockworks_update.py (dry run,
then Leon's yes) and data\\build_clean_tables.py.
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

# Let this file find config.py and the other modules in the project root when run from anywhere
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import run_backtest as rb  # noqa: E402  (decision inputs, slippage, trade rules)
from scoring.score import score_universe  # noqa: E402
from universe import build_universe as bu  # noqa: E402  (the six screens)
from weights.weights import target_weights  # noqa: E402

PREVIEW_COLUMNS = ["coin", "action", "current_weight", "target_weight", "trade_usd"]
PORTFOLIO_COLUMNS = ["asset_id", "coin", "units"]
LOG_COLUMNS = ["rebalance_date", "priced_at_close_of", "value_before_usd", "value_after_usd",
               "est_fees_usd", "n_intended", "n_skipped", "logged_at_utc"]
CASH = "USD"  # asset_id and coin name of the cash row


# ------------------------------------------------------------------ paper state
def load_portfolio(paper_dir: Path):
    """Return (units dict asset_id -> units, cash). No file yet = the $100 starting cash."""
    f = paper_dir / "portfolio.csv"
    if not f.exists():
        return {}, config.PAPER_STARTING_CASH_USD
    df = pd.read_csv(f)
    cash = float(df.loc[df["asset_id"] == CASH, "units"].sum())
    coins = df[df["asset_id"] != CASH]
    return dict(zip(coins["asset_id"], coins["units"].astype(float))), cash


def save_portfolio(paper_dir: Path, units, cash, names):
    rows = [{"asset_id": c, "coin": names.get(c, c), "units": u} for c, u in sorted(units.items())]
    rows.append({"asset_id": CASH, "coin": CASH, "units": cash})
    pd.DataFrame(rows, columns=PORTFOLIO_COLUMNS).to_csv(paper_dir / "portfolio.csv", index=False)


def append_csv(path: Path, df: pd.DataFrame):
    """Add rows to a CSV, writing the header only when the file is new."""
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


# ------------------------------------------------------------------ step 1: universe on D
def universe_for(day, clean_dir):
    """Run screens 1-6 for one date on data cut at D-1 (same functions as build_universe.main)."""
    prior = day - pd.Timedelta(days=1)
    assets, mcap, prices = bu.load_inputs(clean_dir)
    # Point in time: throw away every row dated D or later before anything is computed
    mcap, prices = mcap[mcap["date"] <= prior], prices[prices["date"] <= prior]
    if mcap["date"].max() < prior or prices["date"].max() < prior:
        sys.exit(f"Data ends {min(mcap['date'].max(), prices['date'].max()).date()}, but {day.date()} "
                 f"needs the close of {prior.date()}. Run data\\pull_blockworks_update.py (dry run "
                 f"first, then Leon's yes) and data\\build_clean_tables.py.")
    days = pd.date_range(min(mcap["date"].min(), prices["date"].min()), prior, freq="D")
    mcap_w = bu.wide_daily(mcap, "circulating_marketcap", days)
    vol_w = bu.wide_daily(prices, "volume", days)
    # 30-day window ending on (and including) each day, as in build_universe.main
    vol_avg = vol_w.rolling(config.VOLUME_WINDOW_DAYS, min_periods=1).mean()
    vol_n = vol_w.rolling(config.VOLUME_WINDOW_DAYS, min_periods=1).count()
    first_day = mcap.dropna(subset=["circulating_marketcap"]).groupby("asset_id")["date"].min()
    if mcap_w.loc[prior].isna().all():
        sys.exit(f"No market caps on {prior.date()}; cannot build the universe for {day.date()}.")
    uni = bu.screen_one_date(day, mcap_w, vol_avg, vol_n, first_day, assets,
                             config.MIN_AVG_DAILY_VOLUME_USD)
    for col in ["coinbase_first_candle_date", "first_data_date", "seasoned_from"]:
        uni[col] = pd.to_datetime(uni[col]).dt.strftime("%Y-%m-%d")  # plain dates in the CSV
    return uni


# ------------------------------------------------------------------ steps 2-3: targets and trades
def plan_rebalance(day, clean_dir, listings_file, universe_file, units, cash, warnings):
    """Score, select, weight and work out the intended trades. Changes nothing on disk."""
    prior = day - pd.Timedelta(days=1)
    panels, names, venue_min, eligible, _ = rb.read_inputs(clean_dir, universe_file, listings_file)
    close_prior = panels["close"].loc[prior]          # the D-1 close: decision and trade price
    close_prior_ff = panels["close_ffill"].loc[prior]  # last known close, for held coins only (P5)

    # ---- step 2: score the eligible coins (same rules as backtest strategy_targets) ----
    table = rb.decision_table(panels, day, eligible.get(day, []))
    bad = table[(~(table["market_cap"] > 0)) | table["avg_volume_30d"].isna()]
    for c in bad["asset_id"]:
        warnings.append(f"{names.get(c, c)}: no market cap at D-1 or no volume in window, not scored")
    table = table.drop(bad.index)
    no_px = [c for c in table["asset_id"] if pd.isna(close_prior.get(c))]
    for c in no_px:
        warnings.append(f"{names.get(c, c)}: no close on {prior.date()}, not bought")
    table = table[~table["asset_id"].isin(no_px)]
    scored = score_universe(table)
    weights_table, cash_weight = target_weights(scored, set(units))  # incumbents = paper holdings
    targets = dict(zip(weights_table["asset_id"], weights_table["weight"]))

    # ---- prices at the D-1 close for every coin held or targeted ----
    prices = {}
    for c in set(units) | set(targets):
        if c not in close_prior_ff.index or pd.isna(close_prior_ff.get(c)):
            sys.exit(f"Held coin {names.get(c, c)} has no price at all up to {prior.date()}.")
        if pd.isna(close_prior.get(c)):
            warnings.append(f"{names.get(c, c)}: held, no close on {prior.date()}, last known close used")
        prices[c] = float(close_prior_ff[c])

    # ---- step 3: the backtest's own trade rules, on a COPY of the holdings ----
    slip = rb.slippage_rates(panels, day, set(prices), config.COST_MULTIPLIER)
    units_after = dict(units)  # execute_rebalance changes this dict; the real state stays as it was
    cash_after, log = rb.execute_rebalance(units_after, cash, targets, prices, slip, venue_min,
                                           config.TAKER_FEE * config.COST_MULTIPLIER,
                                           str(day.date()), names)
    trades = pd.DataFrame(log, columns=rb.TRADE_COLUMNS)
    trades["mode"] = config.PAPER_MODE
    # Not filled: no order exists. "filled" from the engine means "would trade" -> "intended"
    trades.loc[trades["status"] == "filled", "status"] = config.PAPER_STATUS
    return {"targets": targets, "cash_weight": cash_weight, "prices": prices, "names": names,
            "units_after": units_after, "cash_after": cash_after, "trades": trades,
            "scored": scored}


def preview_table(units, cash, plan):
    """Rows for results/rebalance_preview.csv (dashboard columns), biggest target first."""
    prices, targets, names, trades = plan["prices"], plan["targets"], plan["names"], plan["trades"]
    value = cash + sum(u * prices[c] for c, u in units.items())  # portfolio value at the D-1 close
    go = trades[trades["status"] == config.PAPER_STATUS]
    # Intended notional per coin before fees: + for buys, - for sells
    signed = (go["qty"] * go["price_usd"]).where(go["side"] == "buy", -go["qty"] * go["price_usd"])
    by_coin = signed.groupby(go["coin"]).sum()
    rows = []
    for c in set(units) | set(targets):
        held, target = units.get(c, 0.0) > rb.DUST, targets.get(c, 0.0)
        action = "hold" if held and target > 0 else ("enter" if target > 0 else "exit")
        rows.append({"coin": names.get(c, c), "action": action,
                     "current_weight": units.get(c, 0.0) * prices[c] / value,
                     "target_weight": target, "trade_usd": float(by_coin.get(names.get(c, c), 0.0))})
    df = pd.DataFrame(rows, columns=PREVIEW_COLUMNS).sort_values(
        ["target_weight", "current_weight", "coin"], ascending=[False, False, True])
    cash_row = {"coin": CASH, "action": "hold", "current_weight": cash / value,
                "target_weight": plan["cash_weight"], "trade_usd": 0.0}  # P6
    return pd.concat([df, pd.DataFrame([cash_row])], ignore_index=True), value


# ------------------------------------------------------------------ main
def parse_args(argv):
    p = argparse.ArgumentParser(description="Paper rebalance (Task 9). Places no orders.")
    p.add_argument("--date", required=True, help="rebalance date YYYY-MM-DD (the 1st of a month)")
    p.add_argument("--log", action="store_true",
                   help="append intended trades to trades.csv (mode PAPER) and update the paper portfolio")
    p.add_argument("--clean-dir", type=Path, default=config.CLEAN_DATA_DIR)
    p.add_argument("--listings-file", type=Path, default=None,
                   help="default: <clean-dir>/coinbase_listings.csv")
    p.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR,
                   help="where rebalance_preview.csv and trades.csv live")
    p.add_argument("--paper-dir", type=Path, default=config.PAPER_DIR,
                   help="paper portfolio state folder")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    day = pd.Timestamp(args.date)
    if day.day != config.REBALANCE_DAY:
        sys.exit(f"--date must be a rebalance day (day {config.REBALANCE_DAY} of a month)")
    prior = day - pd.Timedelta(days=1)
    paper_dir, results_dir = args.paper_dir, args.results_dir
    paper_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    listings_file = args.listings_file or args.clean_dir / "coinbase_listings.csv"
    trades_file, log_file = results_dir / "trades.csv", paper_dir / "rebalance_log.csv"
    date_str = str(day.date())

    # ---- double-logging guard (P8), checked before any work ----
    logged = pd.read_csv(log_file)["rebalance_date"].astype(str).tolist() if log_file.exists() else []
    if date_str in logged:
        msg = f"{date_str} is already logged in {log_file}."
        if args.log:
            sys.exit(msg + " Not logging it twice.")
        print("NOTE: " + msg + " This preview starts from the portfolio AFTER that rebalance.")
    if args.log and logged and date_str < max(logged):
        sys.exit(f"{date_str} is before the last logged rebalance {max(logged)}; refusing to log.")
    if args.log and trades_file.exists():
        old = pd.read_csv(trades_file)
        if ((old["mode"] == config.PAPER_MODE) & (old["timestamp"].astype(str) == date_str)).any():
            sys.exit(f"trades.csv already has PAPER rows for {date_str}. Not logging it twice.")

    # ---- step 1: universe ----
    uni = universe_for(day, args.clean_dir)
    universe_file = paper_dir / f"universe_{date_str}.csv"
    uni.to_csv(universe_file, index=False)

    # ---- steps 2-3 ----
    units, cash = load_portfolio(paper_dir)
    warnings = []
    plan = plan_rebalance(day, args.clean_dir, listings_file, universe_file, units, cash, warnings)
    preview, value_before = preview_table(units, cash, plan)
    preview.to_csv(results_dir / "rebalance_preview.csv", index=False)

    trades = plan["trades"]
    go = trades[trades["status"] == config.PAPER_STATUS]
    fees = float(go["fee_usd"].sum())
    value_after = plan["cash_after"] + sum(u * plan["prices"][c] for c, u in plan["units_after"].items())
    print(f"PAPER rebalance {date_str} | decision and prices: close of {prior.date()} | NO ORDERS PLACED")
    print(f"Universe: {int(uni['in_universe'].sum())} coins | portfolio before: ${value_before:.2f} "
          f"({len(units)} coins, ${cash:.2f} cash)")
    print(f"Intended trades: {len(go)} | skipped: {int((trades['status'] == 'skipped').sum())} | "
          f"estimated fees ${fees:.2f} | value after est. costs ${value_after:.2f} | "
          f"cash after ${plan['cash_after']:.2f}")
    for w in warnings:
        print("  warning: " + w)
    show = preview.copy()
    for col in ["current_weight", "target_weight"]:
        show[col] = show[col].map(lambda x: f"{x:.2%}")
    show["trade_usd"] = show["trade_usd"].map(lambda x: f"{x:+.2f}")
    print(show.to_string(index=False))
    print(f"Wrote {results_dir / 'rebalance_preview.csv'}")

    if not args.log:
        print("Preview only (no --log): trades.csv and the paper portfolio were not changed.")
        return {"preview": preview, "plan": plan}

    # ---- step 5: log the intended trades and update the paper portfolio ----
    if trades_file.exists():
        all_trades = pd.concat([pd.read_csv(trades_file), trades], ignore_index=True)
    else:
        all_trades = trades
    all_trades.to_csv(trades_file, index=False)  # earlier rows (BACKTEST and PAPER) are kept
    save_portfolio(paper_dir, plan["units_after"], plan["cash_after"], plan["names"])
    hold = rb.holdings_rows(day, plan["units_after"], plan["cash_after"], plan["prices"],
                            plan["targets"], plan["names"])
    append_csv(paper_dir / "holdings.csv", pd.DataFrame(hold, columns=rb.HOLDING_COLUMNS))
    append_csv(log_file, pd.DataFrame([{
        "rebalance_date": date_str, "priced_at_close_of": str(prior.date()),
        "value_before_usd": value_before, "value_after_usd": value_after, "est_fees_usd": fees,
        "n_intended": len(go), "n_skipped": int((trades["status"] == "skipped").sum()),
        "logged_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}], columns=LOG_COLUMNS))
    print(f"Logged {len(trades)} PAPER rows to {trades_file} and updated {paper_dir / 'portfolio.csv'}")
    return {"preview": preview, "plan": plan}


if __name__ == "__main__":
    main()

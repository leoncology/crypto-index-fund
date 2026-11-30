r"""Task 6 (second half): backtest report, sensitivity runs, coin-dependence check and charts.

Reads the base-case engine output in results/ (written by backtest/run_backtest.py) and uses
backtest/metrics.py for every number. No API calls. Never touches the holdout: every metric is
cut at config.PRE_HOLDOUT_END and metrics.py refuses holdout dates on its own.

What it does:
  1. Metrics for four lines (strategy, BTC buy-and-hold, equal-weight top 10, S&P 500) for the
     full pre-holdout period and for each config.SUB_PERIODS entry. compute_all_metrics is called
     with start=config.BACKTEST_START, so the $100 "before trading" row (the day before the start)
     is the base value and day-1 costs count.
  2. Sensitivity runs of the engine, each in its own folder:
       results/maker     fee 0.50% (maker) instead of 0.90%
       results/costs_2x  fee AND slippage doubled
  3. Coin dependence:
       a) Profit attribution: each coin's market P&L (units held x price change between
          rebalances, at the same closes the engine uses) minus that coin's fees and slippage.
          The coin profits add up exactly to final value - $100 (checked).
       b) "Set aside": total profit minus the top 1 (then top 2) coins' contributions. This is
          simple subtraction; it ignores that the money would have been in other coins.
       c) "Removed": the engine is rerun with the top 1 (then top 2) coins marked as NOT in the
          universe on every date (results/coin_dependence/...). The coin ranked 31st is NOT
          promoted to fill the gap (the top-30 cut was already applied), so those months score
          29 or 28 coins.
  4. Charts in results/: chart_value.png (value of $100, log scale) and chart_drawdown.png.
  5. results/backtest_report.md and results/metrics_table.csv.

Run (after the base backtest):
    .\.venv\Scripts\python.exe backtest\run_backtest.py
    .\.venv\Scripts\python.exe backtest\report.py
"""

import argparse
import sys
from pathlib import Path

try:
    import matplotlib
    matplotlib.use("Agg")  # draw to files only, no window
    import matplotlib.pyplot as plt
except ModuleNotFoundError:
    # matplotlib is an allowed library but is not installed in .venv yet. Workers may not install
    # packages, so the report is still written and the charts are skipped with a message.
    plt = None
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import metrics  # noqa: E402
from backtest import run_backtest as bt  # noqa: E402

# The four lines: (column in the combined value table, label used in tables and charts)
LINES = [("portfolio_value_usd", "Strategy"), ("btc_value_usd", "BTC buy-and-hold"),
         ("eqw_top10_value_usd", "Equal-weight top 10"), ("sp500_value_usd", "S&P 500 (price index)")]
# Metric columns shown in the report, in order, with how to print them
SHOW = [("total_return", "pct"), ("cagr", "pct"), ("ann_volatility", "pct"), ("sharpe", "num"),
        ("sortino", "num"), ("max_drawdown", "pct"), ("recovery_days", "int"),
        ("pct_months_beating_btc", "pct"), ("beta_btc", "num"), ("beta_sp500", "num"),
        ("avg_monthly_turnover", "pct")]


# ------------------------------------------------------------------ loading
def load_values(results_dir):
    """portfolio_value.csv plus the equal-weight line, one table indexed by date."""
    v = metrics.load_portfolio_values(results_dir / "portfolio_value.csv")
    eqw = pd.read_csv(results_dir / "equal_weight_value.csv", parse_dates=["date"]).set_index("date")
    v["eqw_top10_value_usd"] = eqw["eqw_top10_value_usd"].astype(float)
    return v


def metrics_rows(values, trades, start, end, label):
    """One metrics row per line for [start, end]. Turnover only for the strategy (only it has trades)."""
    rows = []
    for col, name in LINES:
        m = metrics.compute_all_metrics(values, trades if col == "portfolio_value_usd" else None,
                                        start=start, end=end, col=col)
        rows.append({"period": label, "line": name, **m})
    return rows


# ------------------------------------------------------------------ sensitivity
def run_engine(extra_args):
    """Run the backtest engine with the default dates plus extra arguments. Never downloads."""
    return bt.main(["--no-download", *extra_args])


def headline(values_dir):
    """Full-period strategy metrics of an engine run in values_dir."""
    v = load_values(values_dir)
    t = metrics.load_trades(values_dir / "trades.csv")
    m = metrics.compute_all_metrics(v, t, start=config.BACKTEST_START, end=config.PRE_HOLDOUT_END)
    fees = metrics.executed_trades(t)["fee_usd"].sum()
    eqw = metrics.compute_all_metrics(v, None, start=config.BACKTEST_START,
                                      end=config.PRE_HOLDOUT_END, col="eqw_top10_value_usd")
    return {"final_value": v["portfolio_value_usd"].iloc[-1], "cagr": m["cagr"],
            "sharpe": m["sharpe"], "max_drawdown": m["max_drawdown"], "fees_paid": fees,
            "eqw_final_value": v["eqw_top10_value_usd"].iloc[-1], "eqw_cagr": eqw["cagr"],
            "btc_final_value": v["btc_value_usd"].iloc[-1]}


# ------------------------------------------------------------------ coin dependence
def coin_contributions(results_dir, clean_dir):
    """Profit per coin in USD: market P&L while held minus fees and slippage on its trades.

    holdings.csv has the units held after each rebalance (and on the last day). Units stay fixed
    until the next snapshot, so a coin's market P&L for that stretch is
    units x (close at the next snapshot - close at this snapshot), using the same
    last-known-close rule as the engine. Costs: fee_usd plus slippage = qty x |fill - close|.
    """
    h = pd.read_csv(results_dir / "holdings.csv", parse_dates=["date"])
    t = pd.read_csv(results_dir / "trades.csv")
    t = t[(t["mode"] == "BACKTEST") & (t["status"] == "filled")].copy()
    t["date"] = pd.to_datetime(t["timestamp"])
    assets = pd.read_csv(clean_dir / "assets.csv")
    # Symbol -> asset ID, only for assets matched to Coinbase (the ones the engine can hold)
    sym2id = dict(assets.loc[assets["coinbase_product"].notna(), ["symbol", "asset_id"]].values)
    px = pd.read_csv(clean_dir / "prices_daily.csv", usecols=["date", "asset_id", "close"])
    close = px.pivot_table(index="date", columns="asset_id", values="close")
    close.index = pd.to_datetime(close.index)
    close = close.reindex(pd.date_range(close.index.min(), close.index.max(), freq="D")).ffill()

    snaps = sorted(h["date"].unique())
    pnl = {}
    for d0, d1 in zip(snaps[:-1], snaps[1:]):
        for _, r in h[(h["date"] == d0) & (h["coin"] != "USD") & (h["units"] > 0)].iterrows():
            a = sym2id[r["coin"]]
            pnl[r["coin"]] = pnl.get(r["coin"], 0.0) + r["units"] * (close.at[d1, a] - close.at[d0, a])
    # Costs per coin
    t["close"] = [close.at[d, sym2id[c]] for d, c in zip(t["date"], t["coin"])]
    t["slippage_usd"] = t["qty"] * (t["price_usd"] - t["close"]).abs()
    costs = t.groupby("coin")[["fee_usd", "slippage_usd"]].sum()
    out = pd.DataFrame({"market_pnl_usd": pd.Series(pnl)}).join(costs, how="outer").fillna(0.0)
    out["profit_usd"] = out["market_pnl_usd"] - out["fee_usd"] - out["slippage_usd"]
    months_held = (h[(h["coin"] != "USD") & (h["units"] > 0) & (h["date"] < snaps[-1])]
                   .groupby("coin").size())
    out["rebalances_held"] = months_held.reindex(out.index).fillna(0).astype(int)
    return out.sort_values("profit_usd", ascending=False), sym2id


def run_without(coins, sym2id, results_dir, clean_dir):
    """Rerun the engine with `coins` marked as not in the universe on every date."""
    uni = pd.read_csv(clean_dir / "universe_monthly.csv")
    ids = [sym2id[c] for c in coins]
    uni.loc[uni["asset_id"].isin(ids), "in_universe"] = False
    tag = "without_" + "_".join(coins)
    folder = results_dir / "coin_dependence" / tag
    folder.mkdir(parents=True, exist_ok=True)
    uni_file = folder / "universe_monthly_edited.csv"
    uni.to_csv(uni_file, index=False)
    run_engine(["--universe-file", str(uni_file), "--results-dir", str(folder)])
    return folder


# ------------------------------------------------------------------ charts
def charts(values, out_dir):
    """Draw the two charts. Returns False (and draws nothing) when matplotlib is missing."""
    if plt is None:
        print("matplotlib is not installed in .venv: charts skipped (install it, then rerun).")
        return False
    v = values.loc[:config.PRE_HOLDOUT_END]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for col, name in LINES:
        ax.plot(v.index, v[col], label=name, linewidth=1.4)
    ax.set_yscale("log")  # log scale: equal % moves look the same size
    ax.set_title(f"Value of $100, {config.BACKTEST_START} to {config.PRE_HOLDOUT_END} (log scale)")
    ax.set_ylabel("USD")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "chart_value.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    for col, name in LINES:
        dd = v[col] / v[col].cummax() - 1  # fall from the running peak
        ax.plot(v.index, dd * 100, label=name, linewidth=1.2)
    ax.set_title("Drawdown from previous peak (%)")
    ax.set_ylabel("%")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(out_dir / "chart_drawdown.png", dpi=120)
    plt.close(fig)
    return True


# ------------------------------------------------------------------ formatting
def fmt(x, kind):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    if kind == "pct":
        return f"{x:.1%}"
    if kind == "int":
        return f"{int(x)}"
    return f"{x:.2f}"


def md_table(rows, cols):
    head = "| " + " | ".join(c for c, _ in cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "".join("| " + " | ".join(fmt(r.get(c), k) if k else str(r.get(c))
                                            for c, k in cols) + " |\n" for r in rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Backtest report (Task 6).")
    ap.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    ap.add_argument("--clean-dir", type=Path, default=config.CLEAN_DATA_DIR)
    ap.add_argument("--skip-reruns", action="store_true",
                    help="reuse existing sensitivity / coin-dependence folders instead of rerunning")
    args = ap.parse_args(argv)
    res, clean = args.results_dir, args.clean_dir

    values = load_values(res)
    trades = metrics.load_trades(res / "trades.csv")
    start, end = config.BACKTEST_START, config.PRE_HOLDOUT_END

    # 1. metrics tables
    rows = metrics_rows(values, trades, start, end, f"Full {start} to {end}")
    for label, s, e in config.SUB_PERIODS:
        rows += metrics_rows(values, trades, s, e, label)
    table = pd.DataFrame(rows)
    table.to_csv(res / "metrics_table.csv", index=False)

    # 2. sensitivity
    if not args.skip_reruns:
        run_engine(["--fee-rate", str(config.MAKER_FEE), "--results-dir", str(res / "maker")])
        run_engine(["--cost-multiplier", "2", "--results-dir", str(res / "costs_2x")])
    sens = [{"case": "Base: taker 0.90%, 1x slippage", **headline(res)},
            {"case": "Maker 0.50%, 1x slippage", **headline(res / "maker")},
            {"case": "Taker 0.90%, fees and slippage x2", **headline(res / "costs_2x")}]

    # 3. coin dependence
    contrib, sym2id = coin_contributions(res, clean)
    total_profit = values["portfolio_value_usd"].iloc[-1] - config.STARTING_CAPITAL_USD
    gap = contrib["profit_usd"].sum() - total_profit
    assert abs(gap) < 1e-6, f"coin contributions do not add up to total profit (gap {gap})"
    contrib.to_csv(res / "coin_contributions.csv")
    top = list(contrib.index[:2])
    dep = []
    for k in (1, 2):
        coins = top[:k]
        aside = total_profit - contrib.loc[coins, "profit_usd"].sum()
        if args.skip_reruns:
            folder = res / "coin_dependence" / ("without_" + "_".join(coins))
        else:
            folder = run_without(coins, sym2id, res, clean)
        h = headline(folder)
        dep.append({"removed": ", ".join(coins),
                    "set_aside_final_value": config.STARTING_CAPITAL_USD + aside,
                    "rerun_final_value": h["final_value"], "rerun_cagr": h["cagr"],
                    "rerun_sharpe": h["sharpe"], "rerun_max_drawdown": h["max_drawdown"]})

    # 4. charts
    drew = charts(values, res)

    # 5. report
    write_report(res, table, sens, contrib, dep, total_profit, trades, values, drew)
    print(f"Wrote {res / 'backtest_report.md'}, metrics_table.csv, coin_contributions.csv"
          + (", chart_value.png, chart_drawdown.png" if drew else " (no charts)"))
    full = table[table["period"].str.startswith("Full")]
    for _, r in full.iterrows():
        print(f"{r['line']:<24} final x{1 + r['total_return']:.2f} | CAGR {r['cagr']:.1%} | "
              f"Sharpe {r['sharpe']:.2f} | max DD {r['max_drawdown']:.1%}")
    return table, sens, contrib, dep


def write_report(res, table, sens, contrib, dep, total_profit, trades, values, drew=True):
    done = metrics.executed_trades(trades)
    skipped = trades[trades["status"].astype(str).str.lower() == "skipped"]
    cols = [("line", None)] + SHOW
    lines = [f"# Backtest report (baseline)\n",
             f"Period {config.BACKTEST_START} to {config.PRE_HOLDOUT_END} (the holdout from 2025-11-01 "
             f"is untouched). $100 start, monthly rebalance on the 1st, decision on the prior-day close, "
             f"trades at the close of the 1st. Base costs: taker {config.TAKER_FEE:.2%} plus slippage "
             f"{config.SLIPPAGE_LARGE:.2%} (market-cap rank <= {config.SLIPPAGE_LARGE_MAX_RANK}) or "
             f"{config.SLIPPAGE_SMALL:.2%}, on traded notional only; trades under ${config.MIN_TRADE_USD:.0f} "
             f"or the venue minimum skipped. Universe: screens 1-6 with a "
             f"${config.MIN_AVG_DAILY_VOLUME_USD:,.0f} volume floor, staked tokens "
             f"{', '.join(config.UNIVERSE_EXCLUDE_SYMBOLS)} excluded, top {config.SCORING_POOL_SIZE}.\n",
             "## Warnings first\n",
             "- **Survivorship bias (large, flatters results):** the coin list is today's top 400 by "
             "market cap (plus LUNC and FTT), and only coins with a Coinbase USD pair TODAY can enter. "
             "Coins that were big in 2020-22 and later died or were delisted are missing.\n",
             "- **2020-21 numbers are the least reliable:** the universe had only 12-13 coins in "
             "2020-07 to 2020-12 and stayed under 30 every month until 2021-10. With 10 holdings "
             "out of 13, the strategy was close to 'hold almost everything that survived'.\n",
             "- **S&P 500 is the price index, not total return** (dividends of roughly 1.5% a year "
             "are left out), so that line is slightly too low.\n",
             "- **Costs are placeholders** (fee tier and slippage unverified). See the sensitivity table.\n",
             "- **Stablecoin, wrapped and staked flags are today's values** applied to the past.\n",
             "- **Lookahead:** decisions use only data up to the prior-day close (the engine checks this).\n",
             "\n## Full period\n",
             md_table(table[table["period"].str.startswith("Full")].to_dict("records"), cols),
             "\nRecovery days = days from the worst point back to the old peak; n/a = not recovered "
             "by the end. Turnover = average one-way monthly turnover, first (all-cash) month left out.\n"]
    for label, _, _ in config.SUB_PERIODS:
        lines += [f"\n## Sub-period {label}\n",
                  md_table(table[table["period"] == label].to_dict("records"), cols)]
    lines += [("\n![Value of $100](chart_value.png)\n\n![Drawdown](chart_drawdown.png)\n" if drew else
               "\n_Charts not drawn: matplotlib is not installed in .venv. Install it and rerun "
               "`backtest\\report.py --skip-reruns`._\n"),
              "\n## Trading\n",
              f"- Executed trades: {len(done)}; skipped: {len(skipped)} "
              f"({', '.join(f'{k}: {v}' for k, v in skipped['skip_reason'].value_counts().items())}). "
              f"Fees paid: ${done['fee_usd'].sum():.2f}.\n",
              "\n## Cost sensitivity\n",
              md_table(sens, [("case", None), ("final_value", "num"), ("cagr", "pct"),
                              ("sharpe", "num"), ("max_drawdown", "pct"), ("fees_paid", "num"),
                              ("eqw_final_value", "num"), ("eqw_cagr", "pct")]),
              "\neqw = the equal-weight top 10 benchmark under the same costs. BTC buy-and-hold "
              f"ends at ${sens[0]['btc_final_value']:.2f} (base costs).\n\n",
              "Edge check (strategy CAGR minus each benchmark's CAGR, same costs): "
              + "; ".join(f"{s['case']}: vs equal-weight {s['cagr'] - s['eqw_cagr']:+.1%}"
                          for s in sens)
              + f". Versus BTC at base costs: {sens[0]['cagr'] - table.loc[(table['line'] == 'BTC buy-and-hold') & table['period'].str.startswith('Full'), 'cagr'].iloc[0]:+.1%}.\n",
              "\n## Does it depend on 1 or 2 coins?\n",
              f"Total profit ${total_profit:.2f}. Per-coin profit = market P&L while held (units x "
              "price change between rebalances) minus that coin's fees and slippage; the coins add "
              "up exactly to the total. Top 10 contributors:\n\n",
              "| coin | profit_usd | market_pnl_usd | fees_usd | slippage_usd | rebalances_held |\n"
              "|---|---|---|---|---|---|\n"]
    for c, r in contrib.head(10).iterrows():
        lines.append(f"| {c} | {r['profit_usd']:.2f} | {r['market_pnl_usd']:.2f} | {r['fee_usd']:.2f} "
                     f"| {r['slippage_usd']:.2f} | {int(r['rebalances_held'])} |\n")
    lines.append("\nBottom 5:\n\n| coin | profit_usd |\n|---|---|\n")
    for c, r in contrib.tail(5).iterrows():
        lines.append(f"| {c} | {r['profit_usd']:.2f} |\n")
    lines += ["\nTwo ways to take the top coins out:\n",
              "- *Set aside*: final value = $100 + total profit - those coins' profit. Simple "
              "subtraction; ignores that the money would have sat in other coins.\n",
              "- *Removed and rerun*: the engine is rerun with those coins never in the universe "
              "(the 31st coin is not promoted, so some months score 28-29 coins).\n\n"
              "The set-aside figure can even go below $0: dollar profits earned late, on a bigger "
              "portfolio, are larger than the money that earned them at the start. The rerun is "
              "the fairer test.\n\n",
              md_table(dep, [("removed", None), ("set_aside_final_value", "num"),
                             ("rerun_final_value", "num"), ("rerun_cagr", "pct"),
                             ("rerun_sharpe", "num"), ("rerun_max_drawdown", "pct")]),
              "\n## Assumptions\n",
              "Engine assumptions A1-A13 are listed at the top of `backtest/run_backtest.py`; metric "
              "definitions at the top of `backtest/metrics.py`. Main points: daily values at the UTC "
              "close; S&P weekends and holidays forward-filled; risk-free rate "
              f"{config.RISK_FREE_RATE:.0%}; crypto annualized with 365 days, S&P alone with "
              f"{config.SP500_TRADING_DAYS_PER_YEAR}; beta to the S&P uses S&P trading days only; "
              "a coin worth under $2 that leaves the universe cannot be sold and stays held; buys are "
              "scaled down together so fees fit the cash; the equal-weight benchmark pays the same "
              "costs and follows the same $2 rule.\n"]
    (res / "backtest_report.md").write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

r"""Task 8: checks and metrics for the ONE holdout run. Reads output folders only.

It never runs the backtest engine. The two holdout runs (made once, on Leon's instruction) are in
    results/holdout/baseline        (baseline configuration)
    results/holdout/vol_weight_60   (inverse-volatility weights, 60 days)
Each is one continuous run 2020-07-01 to 2026-10-31, so holdings carry into the holdout.

What it does:
  1. Match check: each holdout run must equal its pre-holdout run day by day up to 2025-10-31
     (values, equal-weight line and BACKTEST trades). Stops with an error if not.
  2. Metrics for the holdout window alone (2025-11-01 to 2026-10-31). compute_all_metrics uses
     the 2025-10-31 row as the base, so each line is rebased to its own 2025-10-31 value.
     allow_holdout=True is passed on purpose, only here.
  3. Full-period (2020-07-01 to 2026-10-31) final values.
  4. Sanity checks on the holdout stretch: held coins with a missing close, negative cash,
     rebalances with fewer than 10 coins, one-day moves over 50% in held coins.
  5. Writes the tables into results/holdout_report.md between the TABLES markers (the prose
     around them is written by hand and kept) and results/holdout/holdout_metrics.csv.

Run:
    .\.venv\Scripts\python.exe backtest\holdout_report.py

ASSUMPTIONS
  H1  "Final value" in the holdout table = $100 x value(2026-10-31) / value(2025-10-31).
  H2  CAGR over the holdout is over 365 days (2025-10-31 to 2026-10-31), so it equals the total return.
  H3  Turnover counts executed trades dated 2025-11-01 to 2026-10-31 (12 rebalances).
  H4  "% months beating BTC" compares calendar-month returns, Nov 2025 to Oct 2026 (12 months).
  H5  A held coin is a coin with units > 0 in the holdings snapshot after a rebalance; it is
      checked from the day after that trade up to the next snapshot.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import metrics  # noqa: E402
from backtest.report import load_values  # noqa: E402

HOLD_DIR = config.RESULTS_DIR / "holdout"
H_START = "2025-11-01"                 # first holdout day
H_END = config.BACKTEST_END            # 2026-10-31
PRE_END = config.PRE_HOLDOUT_END       # 2025-10-31
# (folder in results/holdout, label, folder of the matching pre-holdout run)
RUNS = [("baseline", "Baseline", config.RESULTS_DIR),
        ("vol_weight_60", "Inverse-vol weights, 60d", config.RESULTS_DIR / "modules" / "vol_weight_60")]
KEEP = ["final_value", "total_return", "cagr", "ann_volatility", "sharpe", "sortino",
        "max_drawdown", "avg_monthly_turnover", "pct_months_beating_btc"]


def match_check(folder, pre_folder):
    """Stop unless the holdout run equals the pre-holdout run up to PRE_END (step 1)."""
    a, b = load_values(folder), load_values(pre_folder)
    a_pre = a.loc[:PRE_END]
    if not a_pre.index.equals(b.index):
        sys.exit(f"MATCH CHECK FAILED: {folder.name} has different dates before {PRE_END}")
    gap = (a_pre - b).abs().max().max()
    ta = pd.read_csv(folder / "trades.csv")
    tb = pd.read_csv(pre_folder / "trades.csv")
    ta = ta[(ta["mode"] == "BACKTEST") & (ta["timestamp"] <= PRE_END)].reset_index(drop=True)
    tb = tb[tb["mode"] == "BACKTEST"].reset_index(drop=True)
    same_trades = ta.equals(tb)
    if gap > 1e-9 or not same_trades:
        sys.exit(f"MATCH CHECK FAILED: {folder.name} max value gap {gap}, trades equal: {same_trades}")
    return {"run": folder.name, "days_compared": len(b), "max_value_gap": gap,
            "trades_equal": same_trades, "value_2025_10_31": a.loc[PRE_END, "portfolio_value_usd"]}


def window_metrics(values, trades, col):
    """Holdout-window metrics for one line (H1-H4). allow_holdout=True: this is the holdout run."""
    m = metrics.compute_all_metrics(values, trades, start=H_START, end=H_END, col=col,
                                    allow_holdout=True)
    v = metrics.slice_period(values, H_START, H_END)[col]
    m["final_value"] = config.STARTING_CAPITAL_USD * v.iloc[-1] / v.iloc[0]  # rebased at 2025-10-31
    # pct_months_beating_btc covers the 12 holdout months only (H4): since the 2026-11-14 fix,
    # compute_all_metrics leaves out the base row's month (Oct 2025) itself.
    return {k: m.get(k, np.nan) for k in KEEP}


def holdout_months(v):
    """Calendar-month returns for Nov 2025 .. Oct 2026 only (the base row's month dropped)."""
    r = metrics.monthly_returns(v)
    return r[r.index >= pd.Period(H_START, "M")]


def sanity(folder, closes, sym2id):
    """Step 4 checks on the holdout stretch (H5)."""
    h = pd.read_csv(folder / "holdings.csv", parse_dates=["date"])
    snaps = sorted(h["date"].unique())
    hold_snaps = [d for d in snaps if d >= pd.Timestamp(H_START)]
    out = {"run": folder.name}
    # Negative cash: the USD row of any snapshot in the holdout
    cash = h[(h["coin"] == "USD") & (h["date"] >= pd.Timestamp(H_START))]["units"]
    out["min_cash_usd"] = float(cash.min())
    # Coins held after each holdout rebalance (the last-day snapshot is not a rebalance)
    rebal = [d for d in hold_snaps if d.day == config.REBALANCE_DAY]
    counts = {d: int(((h["date"] == d) & (h["coin"] != "USD") & (h["units"] > 0)).sum()) for d in rebal}
    out["rebalances"] = len(rebal)
    out["coins_held"] = counts
    # Missing closes and extreme moves while held, from the day after each trade to the next snapshot
    moves = closes.pct_change(fill_method=None)
    missing, extreme = [], []
    for d0, d1 in zip(snaps[:-1], snaps[1:]):
        if d1 < pd.Timestamp(H_START):
            continue
        held = h[(h["date"] == d0) & (h["coin"] != "USD") & (h["units"] > 0)]["coin"]
        lo = max(d0 + pd.Timedelta(days=1), pd.Timestamp(H_START))
        for c in held:
            a = sym2id[c]
            px = closes.loc[lo:d1, a]
            missing += [(c, str(x.date())) for x in px[px.isna()].index]
            mv = moves.loc[lo:d1, a]
            extreme += [(c, str(x.date()), float(r)) for x, r in mv[mv.abs() > config.QC_EXTREME_MOVE].items()]
    # The trade day itself: every coin traded or held on a holdout rebalance needs a close that day
    for d in rebal:
        for c in h[(h["date"] == d) & (h["coin"] != "USD")]["coin"]:
            if pd.isna(closes.at[d, sym2id[c]]):
                missing.append((c, str(d.date())))
    out["missing_closes"] = sorted(set(missing), key=lambda x: x[1])
    out["extreme_moves"] = sorted(set(extreme), key=lambda x: x[1])
    return out


def fmt(x, kind):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return {"pct": f"{x:.1%}", "num": f"{x:.2f}", "usd": f"${x:,.2f}"}[kind]


def main():
    # ---- 1. match check ----
    checks = [match_check(HOLD_DIR / f, pre) for f, _, pre in RUNS]
    for c in checks:
        print(f"match check {c['run']}: {c['days_compared']} days to {PRE_END}, max gap {c['max_value_gap']}, "
              f"trades equal {c['trades_equal']}, value on {PRE_END} ${c['value_2025_10_31']:.2f}")

    # ---- 2 and 3. metrics ----
    rows, full = [], []
    base_vals = None
    for f, label, _ in RUNS:
        v = load_values(HOLD_DIR / f)
        t = metrics.load_trades(HOLD_DIR / f / "trades.csv")
        rows.append({"line": label, **window_metrics(v, t, "portfolio_value_usd")})
        full.append({"line": label, "value_2025_10_31": v.loc[PRE_END, "portfolio_value_usd"],
                     "value_2026_10_31": v["portfolio_value_usd"].iloc[-1]})
        if base_vals is None:
            base_vals = v
    for col, label in [("eqw_top10_value_usd", "Equal-weight top 10"), ("btc_value_usd", "BTC buy-and-hold"),
                       ("sp500_value_usd", "S&P 500 (price index)")]:
        rows.append({"line": label, **window_metrics(base_vals, None, col)})
        full.append({"line": label, "value_2025_10_31": base_vals.loc[PRE_END, col],
                     "value_2026_10_31": base_vals[col].iloc[-1]})
    table = pd.DataFrame(rows)
    table.to_csv(HOLD_DIR / "holdout_metrics.csv", index=False)

    # Monthly return difference, inverse-vol minus baseline, in the holdout (12 months)
    rv = holdout_months(metrics.slice_period(load_values(HOLD_DIR / "vol_weight_60"), H_START, H_END)["portfolio_value_usd"])
    rb = holdout_months(metrics.slice_period(base_vals, H_START, H_END)["portfolio_value_usd"])
    diff = (rv - rb).dropna()
    t_stat = diff.mean() / (diff.std(ddof=1) / np.sqrt(len(diff)))
    months_vol_beats_base = int((diff > 0).sum())

    # ---- 4. sanity checks ----
    assets = pd.read_csv(config.CLEAN_DATA_DIR / "assets.csv")
    sym2id = dict(assets.loc[assets["coinbase_product"].notna(), ["symbol", "asset_id"]].values)
    px = pd.read_csv(config.CLEAN_DATA_DIR / "prices_daily.csv", usecols=["date", "asset_id", "close"])
    closes = px.pivot_table(index="date", columns="asset_id", values="close")
    closes.index = pd.to_datetime(closes.index)
    closes = closes.reindex(pd.date_range(closes.index.min(), closes.index.max(), freq="D"))
    sanity_rows = [sanity(HOLD_DIR / f, closes, sym2id) for f, _, _ in RUNS]

    # ---- 5. report tables ----
    cols = [("final_value", "usd"), ("total_return", "pct"), ("cagr", "pct"), ("ann_volatility", "pct"),
            ("sharpe", "num"), ("sortino", "num"), ("max_drawdown", "pct"),
            ("avg_monthly_turnover", "pct"), ("pct_months_beating_btc", "pct")]
    lines = [f"### Holdout window {H_START} to {H_END} ($100 at the {PRE_END} close)\n\n",
             "| line | " + " | ".join(c for c, _ in cols) + " |\n|" + "---|" * (len(cols) + 1) + "\n"]
    for _, r in table.iterrows():
        lines.append(f"| {r['line']} | " + " | ".join(fmt(r[c], k) for c, k in cols) + " |\n")
    lines.append(f"\nInverse-vol minus baseline, monthly returns in the holdout: beats the baseline in "
                 f"{months_vol_beats_base} of {len(diff)} months, mean difference {diff.mean():+.2%} a month, "
                 f"t = {t_stat:.2f}.\n")
    lines.append(f"\n### Full period {config.BACKTEST_START} to {H_END} (one continuous run, $100 start)\n\n"
                 "| line | value on 2025-10-31 | value on 2026-10-31 |\n|---|---|---|\n")
    for r in full:
        lines.append(f"| {r['line']} | {fmt(r['value_2025_10_31'], 'usd')} | {fmt(r['value_2026_10_31'], 'usd')} |\n")
    lines.append("\n### Match check (holdout run vs pre-holdout run, up to 2025-10-31)\n\n")
    for c in checks:
        lines.append(f"- {c['run']}: {c['days_compared']} days compared, largest value difference "
                     f"${c['max_value_gap']:.2g}, trades identical: {'yes' if c['trades_equal'] else 'NO'}, "
                     f"value on {PRE_END} {fmt(c['value_2025_10_31'], 'usd')}.\n")
    lines.append("\n### Sanity checks on the holdout stretch\n\n")
    for s in sanity_rows:
        under10 = {str(d.date()): n for d, n in s["coins_held"].items() if n < config.PORTFOLIO_SIZE}
        over10 = {str(d.date()): n for d, n in s["coins_held"].items() if n > config.PORTFOLIO_SIZE}
        lines.append(f"- **{s['run']}**: {s['rebalances']} rebalances. Lowest cash ${s['min_cash_usd']:.4f} "
                     f"({'never negative' if s['min_cash_usd'] >= 0 else 'NEGATIVE'}). "
                     f"Rebalances with fewer than {config.PORTFOLIO_SIZE} coins: "
                     f"{under10 or 'none'}; with more (dust that could not be sold): {over10 or 'none'}. "
                     f"Held coins with a missing close: {s['missing_closes'] or 'none'}. "
                     f"One-day moves over {config.QC_EXTREME_MOVE:.0%} in held coins: "
                     + (", ".join(f"{c} {d} {m:+.0%}" for c, d, m in s["extreme_moves"]) or "none") + ".\n")
    report = config.RESULTS_DIR / "holdout_report.md"
    text = report.read_text(encoding="utf-8") if report.exists() else ""
    sm, em = "<!-- TABLES START -->", "<!-- TABLES END -->"
    if sm in text and em in text:
        head, tail = text.split(sm)[0], text.split(em, 1)[1]
    else:
        head, tail = "# Holdout report (Task 8)\n\n", "\n"
    report.write_text(head + sm + "\n" + "".join(lines) + em + tail, encoding="utf-8")
    print("".join(lines))


if __name__ == "__main__":
    main()

r"""Task 7: run every research-module variant against the baseline and write the comparison.

Spec: .md/01_strategy_research_modules.md (test protocol). One change at a time: every variant
is the baseline (v1 score, score-weighted, 20% cap, $10M volume floor, taker 0.90%, 1x costs)
with exactly ONE module switched on through the command line of backtest/run_backtest.py.
config.py is never changed (all modules stay OFF there).

Same period (2020-07-01 to 2025-10-31), same fees, same rebalance dates, same $100 start.
Never touches the holdout: the engine stops at PRE_HOLDOUT_END and metrics.py refuses holdout dates.
No API calls (the S&P 500 file is read from disk; --no-download is always passed).

Each variant writes to its own folder results/modules/<name>/, so the baseline files in
results/ are never overwritten. results/modules/baseline_check/ is a fresh baseline run with all
modules off; the script stops if it does not match results/portfolio_value.csv exactly.

Outputs:
    results/modules/<name>/            engine output for each variant (+ module_log.csv)
    results/modules/comparison.csv     every metric, every line, every period
    results/modules/verdict.csv        per variant: sub-period wins, t-stat, what the module did
    results/modules_report.md          the write-up; tables between the TABLES markers are
                                       regenerated, the prose around them is kept

Run:
    .\.venv\Scripts\python.exe backtest\run_modules.py
    .\.venv\Scripts\python.exe backtest\run_modules.py --skip-runs   (reuse the variant folders)

"Beats the baseline in a period" here means a higher total return in that period. Sharpe and
max drawdown are shown next to it, and a separate column says whether Sharpe is higher too.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import metrics  # noqa: E402
from backtest import run_backtest as bt  # noqa: E402
from backtest.report import load_values  # noqa: E402

MODULES_DIR = config.RESULTS_DIR / "modules"
# (folder name, label, extra engine arguments). Exactly one module per variant.
VARIANTS = [
    ("baseline_check", "Baseline (all modules off)", []),
    ("mom_factor_30", "Momentum factor, 30d", ["--momentum", "factor", "--momentum-days", "30"]),
    ("mom_factor_90", "Momentum factor, 90d", ["--momentum", "factor", "--momentum-days", "90"]),
    ("mom_factor_180", "Momentum factor, 180d", ["--momentum", "factor", "--momentum-days", "180"]),
    ("mom_filter_30", "Momentum filter, 30d", ["--momentum", "filter", "--momentum-days", "30"]),
    ("mom_filter_90", "Momentum filter, 90d", ["--momentum", "filter", "--momentum-days", "90"]),
    ("mom_filter_180", "Momentum filter, 180d", ["--momentum", "filter", "--momentum-days", "180"]),
    ("vol_weight_60", "Inverse-vol weights, 60d", ["--vol-weights"]),
    ("corr_085", "Correlation filter, 0.85", ["--corr-filter", "--corr-threshold", "0.85"]),
    ("corr_090", "Correlation filter, 0.90", ["--corr-filter", "--corr-threshold", "0.90"]),
]
PERIODS = [("Full", config.BACKTEST_START, config.PRE_HOLDOUT_END)] + list(config.SUB_PERIODS)
KEEP = ["final_value", "total_return", "cagr", "ann_volatility", "sharpe", "max_drawdown",
        "avg_monthly_turnover", "pct_months_beating_btc"]


def run_variant(folder, extra):
    """One engine run into results/modules/<folder>. Never downloads, default (pre-holdout) dates."""
    out = MODULES_DIR / folder
    bt.main(["--no-download", "--results-dir", str(out), *extra])
    return out


def period_metrics(values, trades, col, start, end):
    """The metrics we report for one line over [start, end]."""
    m = metrics.compute_all_metrics(values, trades, start=start, end=end, col=col)
    v = metrics.slice_period(values, start, end)[col]
    m["final_value"] = v.iloc[-1] / v.iloc[0] * config.STARTING_CAPITAL_USD  # $100 at the period start
    return {k: m.get(k, np.nan) for k in KEEP}


def module_summary(folder):
    """Averages from module_log.csv (what the module did), empty for the baseline."""
    f = folder / "module_log.csv"
    if not f.exists():
        return {}
    log = pd.read_csv(f)
    out = {"avg_coins_held": log["n_held"].mean(), "avg_cash_weight": log["cash_weight"].mean()}
    d = pd.to_datetime(log["date"])
    in22 = (d >= "2022-01-01") & (d <= "2022-12-31")
    out["avg_coins_held_2022"] = log.loc[in22, "n_held"].mean()
    out["avg_cash_weight_2022"] = log.loc[in22, "cash_weight"].mean()
    if "n_swaps" in log:
        out["total_swaps"] = int(log["n_swaps"].sum())
        out["months_with_swaps"] = int((log["n_swaps"] > 0).sum())
    if "momentum_missing" in log:
        out["momentum_missing"] = int(log["momentum_missing"].sum())
    if "vol_missing" in log:
        out["vol_missing"] = int(log["vol_missing"].sum())
    return out


def extreme_moves_held(folder, clean_dir, closes, sym2id):
    """Held coin-days with a one-day close move over QC_EXTREME_MOVE (recheck asked in HANDOFF)."""
    h = pd.read_csv(folder / "holdings.csv", parse_dates=["date"])
    snaps = sorted(h["date"].unique())
    moves = closes.pct_change(fill_method=None)
    found = set()
    for d0, d1 in zip(snaps[:-1], snaps[1:]):
        held = h[(h["date"] == d0) & (h["coin"] != "USD") & (h["units"] > 0)]["coin"]
        for c in held:
            a = sym2id[c]
            m = moves.loc[d0 + pd.Timedelta(days=1):d1, a]  # days after the trade, up to the next one
            for day, x in m[m.abs() > config.QC_EXTREME_MOVE].items():
                found.add((c, str(day.date()), round(float(x), 3)))
    return found


def monthly_diff_tstat(values_a, values_b):
    """Mean monthly return difference (a - b) and its t-statistic. A rough noise check only:
    with ~64 months, a t-stat under about 2 means the difference could easily be luck."""
    ra = metrics.monthly_returns(values_a)
    rb = metrics.monthly_returns(values_b)
    d = (ra - rb).dropna()
    if len(d) < 3 or d.std(ddof=1) == 0:
        return np.nan, np.nan
    return d.mean(), d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))


def fmt(x, kind):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return {"pct": f"{x:.1%}", "num": f"{x:.2f}", "usd": f"${x:,.2f}", "int": f"{int(x)}"}[kind]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Task 7 research-module comparison.")
    ap.add_argument("--skip-runs", action="store_true", help="reuse existing variant folders")
    args = ap.parse_args(argv)

    # ---- 1. run every variant ----
    if not args.skip_runs:
        for folder, label, extra in VARIANTS:
            print(f"\n=== {label} ===")
            run_variant(folder, extra)

    # ---- 2. the all-off run must equal the stored baseline exactly ----
    base_vals = load_values(MODULES_DIR / "baseline_check")
    stored = load_values(config.RESULTS_DIR)
    gap = (base_vals["portfolio_value_usd"] - stored["portfolio_value_usd"]).abs().max()
    if not gap < 1e-9:
        sys.exit(f"All-off run differs from results/portfolio_value.csv by up to ${gap}: something broke.")
    print(f"\nBaseline check: all-off run ends at ${base_vals['portfolio_value_usd'].iloc[-1]:.2f}, "
          f"identical to results/portfolio_value.csv")

    # ---- 3. metrics ----
    rows = []
    for folder, label, _ in VARIANTS:
        v = load_values(MODULES_DIR / folder)
        t = metrics.load_trades(MODULES_DIR / folder / "trades.csv")
        for pl, s, e in PERIODS:
            rows.append({"variant": folder, "label": label, "period": pl,
                         **period_metrics(v, t, "portfolio_value_usd", s, e)})
    for col, label in [("eqw_top10_value_usd", "Equal-weight top 10"), ("btc_value_usd", "BTC buy-and-hold")]:
        for pl, s, e in PERIODS:
            rows.append({"variant": col, "label": label, "period": pl,
                         **period_metrics(base_vals, None, col, s, e)})
    table = pd.DataFrame(rows)
    table.to_csv(MODULES_DIR / "comparison.csv", index=False)

    # ---- 4. which variants beat the baseline in each period ----
    base = table[table["variant"] == "baseline_check"].set_index("period")
    verdict = []
    for folder, label, _ in VARIANTS[1:]:
        r = table[table["variant"] == folder].set_index("period")
        row = {"variant": label}
        sub_wins, sharpe_wins = 0, 0
        for pl, _, _ in config.SUB_PERIODS:
            win = r.loc[pl, "total_return"] > base.loc[pl, "total_return"]
            swin = r.loc[pl, "sharpe"] > base.loc[pl, "sharpe"]
            row[pl] = ("return " + ("Y" if win else "N") + ", Sharpe " + ("Y" if swin else "N"))
            sub_wins += int(win)
            sharpe_wins += int(swin)
        row["full_return_better"] = "Y" if r.loc["Full", "total_return"] > base.loc["Full", "total_return"] else "N"
        row["sub_periods_won_return"] = sub_wins
        row["sub_periods_won_sharpe"] = sharpe_wins
        mean_d, t_stat = monthly_diff_tstat(load_values(MODULES_DIR / folder)["portfolio_value_usd"],
                                            base_vals["portfolio_value_usd"])
        row["monthly_diff_vs_base"] = mean_d
        row["t_stat"] = t_stat
        row.update(module_summary(MODULES_DIR / folder))
        verdict.append(row)
    verdict = pd.DataFrame(verdict)
    verdict.to_csv(MODULES_DIR / "verdict.csv", index=False)

    # ---- 5. extreme one-day moves in held coins, compared with the baseline ----
    assets = pd.read_csv(config.CLEAN_DATA_DIR / "assets.csv")
    sym2id = dict(assets.loc[assets["coinbase_product"].notna(), ["symbol", "asset_id"]].values)
    px = pd.read_csv(config.CLEAN_DATA_DIR / "prices_daily.csv", usecols=["date", "asset_id", "close"])
    closes = px.pivot_table(index="date", columns="asset_id", values="close")
    closes.index = pd.to_datetime(closes.index)
    closes = closes.reindex(pd.date_range(closes.index.min(), closes.index.max(), freq="D"))
    base_moves = extreme_moves_held(MODULES_DIR / "baseline_check", config.CLEAN_DATA_DIR, closes, sym2id)
    new_moves = {}
    for folder, label, _ in VARIANTS[1:]:
        extra = extreme_moves_held(MODULES_DIR / folder, config.CLEAN_DATA_DIR, closes, sym2id) - base_moves
        new_moves[label] = sorted(extra, key=lambda x: x[1])

    write_report(table, verdict, base_moves, new_moves)
    print(f"Wrote {MODULES_DIR / 'comparison.csv'}, verdict.csv and {config.RESULTS_DIR / 'modules_report.md'}")
    full = table[table["period"] == "Full"]
    for _, r in full.iterrows():
        print(f"{r['label']:<28} ${r['final_value']:>9.2f} | CAGR {r['cagr']:6.1%} | Sharpe {r['sharpe']:5.2f} "
              f"| max DD {r['max_drawdown']:6.1%}")
    return table, verdict


def period_table(table, period):
    cols = [("label", None), ("final_value", "usd"), ("cagr", "pct"), ("ann_volatility", "pct"),
            ("sharpe", "num"), ("max_drawdown", "pct"), ("avg_monthly_turnover", "pct"),
            ("pct_months_beating_btc", "pct")]
    t = table[table["period"] == period]
    out = "| " + " | ".join(c for c, _ in cols) + " |\n|" + "---|" * len(cols) + "\n"
    for _, r in t.iterrows():
        out += "| " + " | ".join(str(r[c]) if k is None else fmt(r[c], k) for c, k in cols) + " |\n"
    return out


def write_report(table, verdict, base_moves, new_moves):
    """Write the generated tables into results/modules_report.md between the two TABLES markers.
    The prose around the markers is written by hand and kept as it is on every rerun."""
    report = config.RESULTS_DIR / "modules_report.md"
    text = report.read_text(encoding="utf-8") if report.exists() else ""
    start_mark, end_mark = "<!-- TABLES START -->", "<!-- TABLES END -->"
    if start_mark in text and end_mark in text:
        head = text.split(start_mark)[0]
        tail = text.split(end_mark, 1)[1]
    else:
        head, tail = "# Research modules report (Task 7)\n\n", "\n"
    lines = [head, start_mark, "\n"]
    lines.append(f"Final value = value of $100 invested at the start of that period. Turnover = average "
                 f"one-way monthly turnover (first all-cash month left out). Benchmarks come from the "
                 f"baseline run (they do not change with the modules).\n")
    for pl, s, e in PERIODS:
        lines.append(f"\n### {pl if pl != 'Full' else 'Full period'} ({s} to {e})\n\n")
        lines.append(period_table(table, pl))
    lines.append("\n### Does it beat the baseline in each sub-period?\n\n"
                 "Y = higher total return (or higher Sharpe) than the baseline in that sub-period. "
                 "t = t-statistic of the mean monthly return difference versus the baseline "
                 "(64 months; under about 2 the difference is within noise).\n\n")
    sp = [pl for pl, _, _ in config.SUB_PERIODS]
    lines.append("| variant | " + " | ".join(sp) + " | full period return better | sub-periods won (return) "
                 "| sub-periods won (Sharpe) | mean monthly diff | t |\n|" + "---|" * (len(sp) + 6) + "\n")
    for _, r in verdict.iterrows():
        lines.append(f"| {r['variant']} | " + " | ".join(r[p] for p in sp)
                     + f" | {r['full_return_better']} | {r['sub_periods_won_return']} of {len(sp)} "
                     f"| {r['sub_periods_won_sharpe']} of {len(sp)} | {fmt(r['monthly_diff_vs_base'], 'pct')} "
                     f"| {fmt(r['t_stat'], 'num')} |\n")
    lines.append("\n### What each module did\n\n| variant | avg coins held | avg cash weight | "
                 "avg coins held 2022 | avg cash 2022 | swaps (months with swaps) | missing signal values |\n"
                 "|---|---|---|---|---|---|---|\n")
    for _, r in verdict.iterrows():
        swaps = (f"{int(r['total_swaps'])} ({int(r['months_with_swaps'])})"
                 if "total_swaps" in r and not pd.isna(r.get("total_swaps")) else "-")
        missing = [f"{k.split('_')[0]} {int(r[k])}" for k in ("momentum_missing", "vol_missing")
                   if k in r and not pd.isna(r.get(k))]
        lines.append(f"| {r['variant']} | {fmt(r['avg_coins_held'], 'num')} | {fmt(r['avg_cash_weight'], 'pct')} "
                     f"| {fmt(r['avg_coins_held_2022'], 'num')} | {fmt(r['avg_cash_weight_2022'], 'pct')} "
                     f"| {swaps} | {', '.join(missing) or '-'} |\n")
    lines.append(f"\n### Extreme one-day moves (over {config.QC_EXTREME_MOVE:.0%}) in held coins\n\n"
                 f"Baseline: {len(base_moves)} held coin-days "
                 f"({', '.join(f'{c} {d} {m:+.0%}' for c, d, m in sorted(base_moves, key=lambda x: x[1]))}).\n\n"
                 "Extra ones each variant holds that the baseline did not:\n\n")
    for label, moves in new_moves.items():
        lines.append(f"- {label}: " + (", ".join(f"{c} {d} {m:+.0%}" for c, d, m in moves) or "none") + "\n")
    lines += [end_mark, tail]
    report.write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

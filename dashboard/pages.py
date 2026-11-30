"""The five pages. Each render_* function draws one page from the cached mode data.

Read-only: no widget on any page places, executes or simulates an order.
"""

from datetime import timedelta
from html import escape

import pandas as pd
import streamlit as st

import config
from dashboard import charts, data, fmt
from dashboard.shell import current
from dashboard.theme import C, badge, empty_state, line_legend, page_header, panel_title, square_legend, table, tiles

DASH = fmt.DASH
def _no_data_text():
    """Empty-state hint. BACKTEST/LIVE use the design's text; PAPER says how a paper month gets logged."""
    if data.current_mode() == "PAPER":
        return (f"No paper month has been logged yet. Logging one runs paper\\run_rebalance.py --log "
                f"(next rebalance {data.next_rebalance_date():%Y-%m-%d}).")
    return "Press Refresh data in the bottom bar to pull prices for the first time."
WINDOWS = {"1Y": 12, "3Y": 36, "All": None}   # segmented control -> months shown


def _header_right(mode, d):
    """Text next to the mode badge: how far the shown data reaches."""
    if mode == "BACKTEST" and d["data_to"]:
        return f"Backtest data to {d['data_to']:%Y-%m-%d}"
    if mode == "PAPER":
        return f"Paper data to {d['data_to']:%Y-%m-%d}" if d["data_to"] else "No paper month logged yet"
    return "No live data"


def _cls(x):
    """gain / loss color class for a return (no class for zero or missing)."""
    if x is None or pd.isna(x) or x == 0:
        return ""
    return "gain" if x > 0 else "loss"


def _no_trades_text():
    return f"Orders appear here after the first rebalance. Next rebalance: {data.next_rebalance_date():%Y-%m-%d}."


# ------------------------------------------------------------------ shared: value chart panel
def _value_title(key, values, title, desc_fmt):
    """Title + description for a value panel, describing the window currently selected."""
    win = st.session_state.get(f"{key}_win", "All") or "All"
    start = config.BACKTEST_START if data.current_mode() == "BACKTEST" else "the first logged month"
    if values is not None and len(values) >= 2 and WINDOWS[win] is not None:
        shown = data.window(data.month_end(values), WINDOWS[win])
        start = f"{shown.index[0]:%Y-%m-%d}"   # a shorter window is rebased on its first month-end
    return title, desc_fmt.format(start=start)


def _value_section(key, values, title, desc_fmt, height):
    """Value chart panel with its title on top (title first, then controls, then chart)."""
    with st.container(key=f"panel_{key}"):
        t, dsc = _value_title(key, values, title, desc_fmt)
        panel_title(t, dsc)
        if values is None or len(values) < 2:
            empty_state("No data yet", _no_data_text())
            return
        # Controls row: 1Y/3Y/All, Linear/Log, then the legend, all on one line
        with st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"ctl_{key}"):
            win = st.segmented_control("Range", list(WINDOWS), default="All", key=f"{key}_win",
                                       label_visibility="collapsed", required=True)
            scale = st.segmented_control("Scale", ["Linear", "Log"], default="Log", key=f"{key}_scale",
                                         label_visibility="collapsed", required=True)
            st.html(line_legend(), width="content")
        shown = data.window(data.month_end(values), WINDOWS[win or "All"])
        st.plotly_chart(charts.value_chart(shown, log=(scale == "Log"), height=height),
                        config=charts.CONFIG, theme=None, width="stretch", key=f"{key}_chart")


# ------------------------------------------------------------------ shared: trades table
def _trade_rows(trades, with_reason_col=True, with_mode=True):
    """Rows for the trade tables. Skipped rows: muted, side plain, qty/price/fee shown as —."""
    rows = []
    skipped = data.is_skipped(trades)
    for (_, t), skip in zip(trades.iterrows(), skipped):
        side = str(t["side"]).upper()
        status = str(t["status"]).upper()
        reason = t["skip_reason"] if isinstance(t["skip_reason"], str) and t["skip_reason"].strip() else ""
        if skip:
            side_html = f'<span class="muted" style="font-size:11px;font-weight:600;letter-spacing:.07em">{side}</span>'
            qty = price = fee = DASH
            status_html = badge("SKIPPED", "skipped")
        else:
            side_html = f'<span class="side-{side.lower()}">{side}</span>'
            qty, price, fee = fmt.units(t["qty"]), fmt.price(t["price_usd"]), fmt.money(t["fee_usd"])
            kind = status.lower() if status in ("FILLED", "INTENDED") else "staying"
            status_html = badge(status, kind)
        cells = [(f"{t['date']:%Y-%m-%d}", ""), (escape(str(t["coin"])), "coin"), (side_html, ""),
                 (qty, "num"), (price, "num"), (fee, "num"), (status_html, "")]
        if with_reason_col:
            cells.append((escape(reason) if reason else DASH, "reason" if reason else "muted"))
        elif reason:
            cells[-1] = (status_html + f' <span class="reason" style="font-style:italic;color:{C["text2"]};'
                         f'margin-left:8px">{escape(reason)}</span>', "")
        if with_mode:
            cells.append((badge(str(t["mode"]).upper(), f"mode {str(t['mode']).lower()}"), ""))
        rows.append(("skipped" if skip else "", cells))
    return rows


TRADE_COLS = [("Timestamp (UTC)", ""), ("Coin", ""), ("Side", ""), ("Quantity", "num"),
              ("Fill price", "num"), ("Fee", "num"), ("Status", "")]


# ================================================================== 1. Overview
def overview():
    mode, d = current()
    page_header("Portfolio", "Overview", mode, _header_right(mode, d))
    values, trades, holdings = d["values"], d["trades"], d["holdings"]

    # ---- tiles
    cash_w = cash_usd = None
    alloc = None
    if holdings is not None:
        as_of, block, _ = data.latest_holdings(holdings)
        cash_row = block[block["is_cash"]]
        cash_w = float(cash_row["weight"].sum()) if len(cash_row) else 0.0
        cash_usd = float(cash_row["value_usd"].sum()) if len(cash_row) else 0.0
        alloc = (as_of, block[~block["is_cash"]].sort_values("weight", ascending=False))
    if values is not None and mode == "BACKTEST":
        m = data.overview_metrics(values, trades, config.BACKTEST_START)
        p, b, s = m["portfolio"], m["btc"], m["sp500"]
        tr = p["total_return"]
        items = [
            ("Portfolio value", fmt.money(values["portfolio_value_usd"].iloc[-1]),
             f"Start {fmt.money(values['portfolio_value_usd'].iloc[0])} on {config.BACKTEST_START}", ""),
            ("Total return", fmt.pct(tr, 2, signed=True), "Since inception", _cls(tr)),
            ("Return vs BTC", fmt.pp((tr - b["total_return"]) * 100, 2),
             f"BTC {fmt.pct(b['total_return'], 2, signed=True)}", _cls(b["total_return"])),
            ("Return vs S&P 500", fmt.pp((tr - s["total_return"]) * 100, 2),
             f"S&P 500 {fmt.pct(s['total_return'], 2, signed=True)}", _cls(s["total_return"])),
            ("Max drawdown", fmt.pct(p["max_drawdown"], 1), "Peak to trough", "loss"),
            ("Fees paid", fmt.money(data.fees_paid(trades)), "To date", ""),
            ("Cash", fmt.pct(cash_w, 1) if cash_w is not None else DASH,
             fmt.money(cash_usd) if cash_usd is not None else "No data yet", ""),
        ]
    elif values is not None:   # PAPER with at least one logged month: no benchmarks, no metrics.py ranges
        v = values["portfolio_value_usd"]
        tr = v.iloc[-1] / config.PAPER_STARTING_CASH_USD - 1
        items = [("Portfolio value", fmt.money(v.iloc[-1]), f"Start {fmt.money(config.PAPER_STARTING_CASH_USD)}", ""),
                 ("Total return", fmt.pct(tr, 2, signed=True), "Since first paper month", _cls(tr)),
                 ("Return vs BTC", DASH, "No benchmark for paper", ""),
                 ("Return vs S&P 500", DASH, "No benchmark for paper", ""),
                 ("Max drawdown", fmt.pct(data.metrics.max_drawdown(v)["max_drawdown"], 1), "Peak to trough", "loss"),
                 ("Fees paid", fmt.money(data.fees_paid(trades)), "Estimated, to date", ""),
                 ("Cash", fmt.pct(cash_w, 1) if cash_w is not None else DASH, fmt.money(cash_usd), "")]
    else:
        items = [(l, DASH, "No data yet", "") for l in
                 ("Portfolio value", "Total return", "Return vs BTC", "Return vs S&P 500", "Max drawdown")]
        items += [("Fees paid", "$0.00", "To date", ""), ("Cash", DASH, "No data yet", "")]
    tiles(items)

    # ---- row 2: value chart (span 8) | allocation (span 4)
    left, right = st.columns([8, 4], gap="small")
    with left:
        _value_section("ov", values, "Portfolio value vs benchmarks",
                       "Value of $100 invested on {start}, month-end", 300)
    with right:
        with st.container(key="panel_alloc"):
            if alloc is None or alloc[1].empty:
                panel_title("Current allocation", "Weight per coin")
                empty_state("No data yet", _no_data_text())
            else:
                as_of, b = alloc
                panel_title("Current allocation", f"Weight per coin, {as_of}")
                fig = charts.weight_bars(b["coin"].tolist(), [("Current", (b["weight"] * 100).tolist(), C["accent2"])],
                                         show_text=True)
                st.plotly_chart(fig, config=charts.CONFIG, theme=None, width="stretch", key="ov_alloc")

    # ---- row 3: last rebalance table (span 12)
    with st.container(key="panel_last"):
        if trades is None:
            panel_title("Last rebalance", "Orders from the most recent rebalance. Full history on Trade log.")
            empty_state("No trades yet", _no_trades_text())
        else:
            last_day = trades["date"].max()
            panel_title("Last rebalance", f"Orders from the {last_day:%Y-%m-%d} rebalance. Full history on Trade log.")
            t = trades[trades["date"] == last_day]
            table(TRADE_COLS, _trade_rows(t, with_reason_col=False, with_mode=False))


# ================================================================== 2. Holdings
def holdings():
    mode, d = current()
    page_header("Portfolio", "Holdings", mode, _header_right(mode, d))
    h = d["holdings"]
    thr_default = config.DASHBOARD_DRIFT_THRESHOLD_PP
    thr = st.session_state.get("hold_thr", thr_default)

    if h is None:
        tiles([("Holdings value", DASH, "No data yet", ""), ("Coins held", "0", f"of {config.PORTFOLIO_SIZE} target", ""),
               ("Cash", DASH, "No data yet", ""), ("Largest drift", DASH, "No data yet", ""),
               ("Rows over threshold", "0", f"Threshold ±{thr:.1f} pp", "")])
        left, right = st.columns([7, 5], gap="small")
        with left, st.container(key="panel_hold"):
            panel_title("Holdings", "Positions. Drift = current weight minus target weight.")
            empty_state("No data yet", _no_data_text())
        with right, st.container(key="panel_holdbars"):
            panel_title("Current vs target weight", "Per coin. Amber bars exceed the drift threshold.")
            empty_state("No data yet", _no_data_text())
        return

    as_of, block, target_date = data.latest_holdings(h)
    coins = block[~block["is_cash"]].copy()
    cash = block[block["is_cash"]]
    total = float(block["value_usd"].sum())
    cash_usd = float(cash["value_usd"].sum())
    coins["over"] = coins["drift_pp"].abs() > thr
    big = coins.loc[coins["drift_pp"].abs().idxmax()] if len(coins) else None
    n_over = int(coins["over"].sum())
    tiles([
        ("Holdings value", fmt.money(total), f"{len(coins)} coins + cash", ""),
        ("Coins held", str(len(coins)), f"of {config.PORTFOLIO_SIZE} target", ""),
        ("Cash", fmt.money(cash_usd), f"{fmt.pct(cash_usd / total if total else 0, 1)} of portfolio", ""),
        ("Largest drift", fmt.pp(big["drift_pp"]) if big is not None else DASH,
         f"{big['coin']} vs target" if big is not None else "", "driftc" if big is not None and big["over"] else ""),
        ("Rows over threshold", str(n_over), f"Threshold ±{thr:.1f} pp", "driftc" if n_over else ""),
    ])

    left, right = st.columns([7, 5], gap="small")
    with left, st.container(key="panel_hold"):
        note = "" if target_date == as_of else f" Targets set at the {target_date} rebalance."
        panel_title("Holdings", f"Positions on {as_of}. Drift = current weight minus target weight.{note}")
        c1, c2, _ = st.columns([0.25, 0.3, 0.45])
        opts = list(config.DASHBOARD_DRIFT_THRESHOLD_OPTIONS)
        with c1:
            thr = st.selectbox("Drift threshold", opts, index=opts.index(thr_default) if thr_default in opts else 0,
                               format_func=lambda x: f"±{x:.1f} pp", key="hold_thr")
        with c2:
            sort = st.selectbox("Sort by", ["Current weight", "Target weight", "Drift", "Coin"], key="hold_sort")
        coins["over"] = coins["drift_pp"].abs() > thr
        key = {"Current weight": ("weight", False), "Target weight": ("target_weight", False),
               "Drift": ("drift_pp", False), "Coin": ("coin", True)}[sort]
        coins = coins.sort_values(key[0], ascending=key[1])
        rows = []
        for _, r in coins.iterrows():
            drift_html = (f'<span class="driftc">{fmt.pp(r["drift_pp"])}</span> {badge(f"OVER {thr:.1f}", "over")}'
                          if r["over"] else fmt.pp(r["drift_pp"]))
            rows.append(("hi" if r["over"] else "", [
                (escape(r["coin"]), "coin"), (fmt.units(r["units"]), "num"), (fmt.money(r["value_usd"]), "num"),
                (fmt.pct(r["weight"], 1), "num"), (fmt.pct(r["target_weight"], 1), "num"), (drift_html, "")]))
        cw, ct = float(cash["weight"].sum()), float(cash["target_weight"].sum())
        rows.append(("", [("USD cash", "coin"), (f"{cash_usd:,.2f}", "num"), (fmt.money(cash_usd), "num"),
                          (fmt.pct(cw, 1), "num"), (fmt.pct(ct, 1), "num"), (fmt.pp((cw - ct) * 100), "")]))
        sum_w = float(block["weight"].sum())
        sum_t = float(block["target_weight"].sum())
        rows.append(("total", [("Total", ""), ("", ""), (fmt.money(total), "num"),
                               (fmt.pct(sum_w, 1) + ("*" if round(sum_w * 100, 1) != 100.0 else ""), "num"),
                               (fmt.pct(sum_t, 1) + ("*" if round(sum_t * 100, 1) != 100.0 else ""), "num"), ("", "")]))
        table([("Coin", ""), ("Units", "num"), ("USD value", "num"), ("Current weight", "num"),
               ("Target weight", "num"), ("Drift", "")], rows,
              foot="*Weights shown rounded; sum to 100% before rounding. Highlighted rows exceed the drift threshold.")
    with right, st.container(key="panel_holdbars"):
        panel_title("Current vs target weight", "Per coin. Amber bars exceed the drift threshold.")
        st.html(square_legend([("Current", C["accent2"]), ("Current (over threshold)", C["drift"]),
                               ("Target", "rgba(255,255,255,0.35)")]))
        bars = coins.sort_values("weight", ascending=False)
        colors = [C["drift"] if o else C["accent2"] for o in bars["over"]]
        fig = charts.weight_bars(bars["coin"].tolist(),
                                 [("Current", (bars["weight"] * 100).tolist(), colors),
                                  ("Target", (bars["target_weight"] * 100).tolist(), C["target"])],
                                 height=50 * len(bars) + 40)
        st.plotly_chart(fig, config=charts.CONFIG, theme=None, width="stretch", key="hold_bars")


# ================================================================== 3. Performance
def performance():
    mode, d = current()
    page_header("Portfolio", "Performance", mode, _header_right(mode, d))
    values = d["values"]
    if values is not None and mode == "BACKTEST":
        m = data.overview_metrics(values, d["trades"], config.BACKTEST_START)
        p, b, s = m["portfolio"], m["btc"], m["sp500"]
        end = values.index[-1]
        tiles([
            ("Portfolio", fmt.money(values["portfolio_value_usd"].iloc[-1]), fmt.pct(p["total_return"], 2, True),
             _cls(p["total_return"])),
            ("BTC buy-and-hold", fmt.money(values["btc_value_usd"].iloc[-1]), fmt.pct(b["total_return"], 2, True),
             _cls(b["total_return"])),
            ("S&P 500", fmt.money(values["sp500_value_usd"].iloc[-1]), fmt.pct(s["total_return"], 2, True),
             _cls(s["total_return"])),
            ("CAGR", fmt.pct(p["cagr"], 1, True), f"{config.BACKTEST_START} to {end:%Y-%m-%d}", ""),
            ("Max drawdown", fmt.pct(p["max_drawdown"], 1), "Portfolio", "loss"),
        ])
    elif values is not None:
        v = values["portfolio_value_usd"]
        tiles([("Portfolio", fmt.money(v.iloc[-1]), fmt.pct(v.iloc[-1] / config.PAPER_STARTING_CASH_USD - 1, 2, True), ""),
               ("BTC buy-and-hold", DASH, "No benchmark for paper", ""), ("S&P 500", DASH, "No benchmark for paper", ""),
               ("CAGR", DASH, "Too few months", ""),
               ("Max drawdown", fmt.pct(data.metrics.max_drawdown(v)["max_drawdown"], 1), "Portfolio", "loss")])
    else:
        tiles([(l, DASH, "No data yet", "") for l in ("Portfolio", "BTC buy-and-hold", "S&P 500", "CAGR", "Max drawdown")])

    _value_section("perf", values, "Value rebased to $100",
                   "Portfolio vs BTC buy-and-hold vs S&P 500, month-end, rebased on {start}", 340)

    with st.container(key="panel_monthly"):
        if values is None or len(values) < 2 or mode != "BACKTEST":
            panel_title("Monthly returns", "Portfolio return per calendar month.")
            empty_state("No data yet", _no_data_text())
            return
        wide = data.monthly_return_table(values, config.BACKTEST_START)
        first, last = values.index[values.index >= pd.Timestamp(config.BACKTEST_START)][[0, -1]]
        panel_title("Monthly returns", f"Portfolio return per calendar month. {first.year} starts in {first:%B}; "
                                       f"{last.year} ends in {last:%B}.")
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        rows = []
        for year, r in wide.iterrows():
            cells = [(str(year), "")]
            for mth in range(1, 13):
                x = r[mth]
                cells.append((DASH, "num muted") if pd.isna(x) else
                              (fmt.pct(x, 1, True), "num " + ("cg" if x > 0 else "cl" if x < 0 else "")))
            y = r["Year"]
            cells.append((fmt.pct(y, 1, True), "num yr " + _cls(y)))
            rows.append(("", cells))
        table([("Year", "")] + [(m_, "num") for m_ in months] + [("Year", "num")], rows)


# ================================================================== 4. Trade log
def _clear_filters(lo, hi):
    st.session_state["tl_from"], st.session_state["tl_to"] = lo, hi
    st.session_state["tl_coins"], st.session_state["tl_status"] = [], "All"


def trade_log():
    mode, d = current()
    page_header("Activity", "Trade log", mode, _header_right(mode, d))
    trades = d["trades"]
    if trades is None:
        tiles([("Orders", "0", "In current filter", ""), ("Filled", "0", DASH, ""),
               ("Skipped", "0", "Under $2 or venue minimum", ""), ("Fees in filter", "$0.00", "All time $0.00", "")])
        with st.container(key="panel_orders"):
            panel_title("Orders", "Every order the fund generated, newest first. Skipped orders were never sent.")
            empty_state("No trades yet", _no_trades_text())
        return

    lo, hi = trades["date"].min().date(), trades["date"].max().date()
    st.session_state.setdefault("tl_from", lo)
    st.session_state.setdefault("tl_to", hi)
    # Tiles reflect the filter, so read the filter values first (widgets are drawn below them)
    f = data.filter_trades(trades, st.session_state["tl_from"], st.session_state["tl_to"],
                           st.session_state.get("tl_coins"), st.session_state.get("tl_status", "All"))
    n, n_skip = len(f), int(data.is_skipped(f).sum()) if len(f) else 0
    tiles([("Orders", fmt.count(n), "In current filter", ""),
           ("Filled", fmt.count(n - n_skip), fmt.pct((n - n_skip) / n, 0) if n else DASH, ""),
           ("Skipped", fmt.count(n_skip), "Under $2 or venue minimum", ""),
           ("Fees in filter", fmt.money(data.fees_paid(f) if n else 0.0), f"All time {fmt.money(data.fees_paid(trades))}", "")])

    with st.container(key="panel_orders"):
        panel_title("Orders", "Every order the fund generated, newest first. Skipped orders were never sent.")
        c = st.columns([0.14, 0.14, 0.2, 0.14, 0.12, 0.26], vertical_alignment="bottom")
        with c[0]:
            st.date_input("From", min_value=lo, max_value=hi, key="tl_from", format="YYYY-MM-DD")
        with c[1]:
            st.date_input("To", min_value=lo, max_value=hi, key="tl_to", format="YYYY-MM-DD")
        with c[2]:
            st.multiselect("Coin", sorted(trades["coin"].unique()), key="tl_coins", placeholder="All coins")
        with c[3]:
            st.selectbox("Status", ["All", "Filled", "Skipped"], key="tl_status")
        with c[4]:
            st.button("Clear filters", key="tl_clear", on_click=_clear_filters, args=(lo, hi))
        if f.empty:
            st.html('<div class="empty"><div>No orders match these filters.</div></div>')
            st.button("Clear filters", key="tl_clear2", on_click=_clear_filters, args=(lo, hi))
            return
        f = f.iloc[::-1]   # newest first (the file is in time order)
        table(TRADE_COLS + [("Skip reason", ""), ("Mode", "")], _trade_rows(f), scroll=True)


# ================================================================== 5. Next rebalance preview
def rebalance():
    mode, d = current()
    p, pdate = d["preview"], d["preview_date"]
    scores = f"{(pdate - timedelta(days=1)):%Y-%m-%d}" if pdate else None
    page_header("Rebalance", "Next rebalance preview", mode,
                f"Scores as of {scores}" if scores else "No preview yet")
    when = f"{pdate:%Y-%m-%d}" if pdate else "the next rebalance"
    st.html(f'<div class="banner">{badge("Preview", "preview")}<span>Nothing has been traded. These are the orders '
            f'the rules would generate on {escape(when)}.</span><span class="muted">This dashboard cannot place orders.'
            f'</span></div>')
    if p is None:
        tiles([("Rebalance date", f"{data.next_rebalance_date():%Y-%m-%d}", "No preview yet", ""),
               ("Starting cash", DASH, "No data yet", ""), ("Planned buys", "$0.00", "0 orders", ""),
               ("Estimated fees", "$0.00", DASH, ""), ("Membership", DASH, "Entering · Staying · Leaving", "")])
        left, right = st.columns([7, 5], gap="small")
        with left, st.container(key="panel_plan"):
            panel_title("Planned trades", "Run paper\\run_rebalance.py to write a preview.")
            empty_state("No data yet", _no_data_text())
        with right, st.container(key="panel_tw"):
            panel_title("New target weights", "Score-weighted, capped at 20% per coin")
            empty_state("No data yet", _no_data_text())
        return

    coins = p[p["coin"] != data.CASH].copy()
    cash_row = p[p["coin"] == data.CASH]
    start_value = d["start_value"]
    cash_w = float(cash_row["current_weight"].sum()) if len(cash_row) else 0.0
    buys = coins[coins["trade_usd"] > 0]
    sells = coins[coins["trade_usd"] < 0]
    fees = float(coins["est_fee_usd"].sum())
    action = coins["action"].str.lower()
    n_in, n_stay, n_out = int((action == "enter").sum()), int((action == "hold").sum()), int((action == "exit").sum())
    tiles([
        ("Rebalance date", f"{pdate:%Y-%m-%d}" if pdate else DASH, f"Scores as of {scores}" if scores else "", ""),
        ("Starting cash", fmt.money(cash_w * start_value), f"{fmt.pct(cash_w, 0)} USD", ""),
        ("Planned buys", fmt.money(float(buys["trade_usd"].sum())), f"{len(buys)} orders, {len(sells)} sells", ""),
        ("Estimated fees", fmt.money(fees),
         f"{fmt.pct(fees / buys['trade_usd'].sum(), 1)} of buys" if len(buys) else DASH, ""),
        ("Membership", f"{n_in} · {n_stay} · {n_out}", "Entering · Staying · Leaving", ""),
    ])

    left, right = st.columns([7, 5], gap="small")
    labels = {"enter": ("ENTERING", "entering"), "hold": ("STAYING", "staying"), "exit": ("LEAVING", "leaving")}
    with left, st.container(key="panel_plan"):
        if cash_w >= 0.999:
            desc = (f"From paper\\run_rebalance.py. Current weight is 0% because the paper fund starts from "
                    f"{fmt.money(start_value)} cash. Estimated fee = taker fee on the planned trade.")
        else:
            desc = "Current weight is the paper portfolio before the rebalance. Estimated fee = taker fee on the trade."
        panel_title("Planned trades", desc)
        order = coins.assign(_o=action.map({"enter": 0, "hold": 0, "exit": 1})).sort_values(["_o", "target_weight"],
                                                                                          ascending=[True, False])
        rows = []
        for _, r in order.iterrows():
            lab, kind = labels.get(str(r["action"]).lower(), (str(r["action"]).upper(), "staying"))
            tu = r["trade_usd"]
            trade_html = (f'<span class="{_cls(tu)}">{fmt.signed_money(tu)}</span>' if tu else
                          f'<span class="muted">$0.00 · {"not held" if r["current_weight"] == 0 else "no trade"}</span>')
            rows.append(("", [(escape(r["coin"]), "coin"), (badge(lab, kind), ""),
                              (fmt.pct(r["current_weight"], 2), "num"), (fmt.pct(r["target_weight"], 2), "num"),
                              (trade_html, "num"), (fmt.money(r["est_fee_usd"]) if tu else DASH, "num")]))
        net = float(coins["trade_usd"].sum())
        rows.append(("total", [("Total", ""), ("", ""), (fmt.pct(coins["current_weight"].sum(), 2), "num"),
                               (fmt.pct(coins["target_weight"].sum(), 2), "num"), (fmt.signed_money(net), "num"),
                               (fmt.money(fees), "num")]))
        table([("Coin", ""), ("Change", ""), ("Current weight", "num"), ("New target", "num"),
               ("Planned trade", "num"), ("Est. fee", "num")], rows)
    with right, st.container(key="panel_tw"):
        panel_title("New target weights", "Score-weighted, capped at 20% per coin")
        tw = coins[coins["target_weight"] > 0].sort_values("target_weight", ascending=False)
        st.html(square_legend([("Entering", C["accent3"]), ("Staying", C["accent2"])]))
        colors = [C["accent3"] if str(a).lower() == "enter" else C["accent2"] for a in tw["action"]]
        fig = charts.weight_bars(tw["coin"].tolist(), [("Target", (tw["target_weight"] * 100).tolist(), colors)],
                                 show_text=True, height=40 * len(tw) + 40)
        st.plotly_chart(fig, config=charts.CONFIG, theme=None, width="stretch", key="rb_bars")

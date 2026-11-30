"""Crypto Index Fund dashboard (Task 10). Local and READ-ONLY: it never places, executes or simulates an order.

Run (binds to localhost only, see .streamlit/config.toml):
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py
The mode shown (BACKTEST / PAPER / LIVE) is config.DASHBOARD_MODE in config.py.
Page code lives in the dashboard/ folder.
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))   # so "config" and "dashboard" import from anywhere
from dashboard import pages, shell, theme  # noqa: E402

st.set_page_config(page_title="Crypto Index Fund", layout="wide", initial_sidebar_state="collapsed")
theme.inject_css()

# Five tabs in the top bar, in the design's order; url_path gives each page its own address
nav = st.navigation([
    st.Page(pages.overview, title="Overview", url_path="overview", default=True),
    st.Page(pages.holdings, title="Holdings", url_path="holdings"),
    st.Page(pages.performance, title="Performance", url_path="performance"),
    st.Page(pages.trade_log, title="Trade log", url_path="trade-log"),
    st.Page(pages.rebalance, title="Next rebalance", url_path="next-rebalance"),
], position="top")
nav.run()
shell.status_bar()   # fixed bottom bar with the mode badge and the Refresh data button

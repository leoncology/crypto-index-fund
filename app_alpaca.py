"""Alpaca copy of the Crypto Index Fund dashboard. Local and READ-ONLY, like app.py.

Run next to the original (which stays on port 8501):
    .\\.venv\\Scripts\\python.exe -m streamlit run app_alpaca.py --server.port 8502

How it works without editing app.py or the dashboard/ folder:
  - It reuses the same five pages.
  - Inside THIS app's process only, it swaps two functions so the pages read
    results/alpaca/ instead of results/, and show the Alpaca mode instead of config.DASHBOARD_MODE.
    The original dashboard runs in its own process and never sees these swaps.
  - The Refresh data button is left out: the refresh job writes Coinbase paper files,
    which must not be started from here.
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))   # so "config", "dashboard" and "alpaca_venue" import
from dashboard import data, pages, shell, theme  # noqa: E402
from alpaca_venue import settings  # noqa: E402

MODE = settings.ALPACA_DASHBOARD_MODE


@st.cache_data(show_spinner=False)
def alpaca_mode_data(mode):
    """Same tables as the original, but read from the Alpaca folders."""
    return data.load_mode_data(mode, results_dir=settings.ALPACA_RESULTS_DIR,
                               paper_dir=settings.ALPACA_PAPER_DIR)


# The pages call shell.current(), which looks these two names up each time it runs,
# so replacing them here points every page at the Alpaca data.
shell.mode_data = alpaca_mode_data
data.current_mode = lambda: MODE
# The original empty-state text points at the Refresh button, which this copy does not have
pages._no_data_text = lambda: "No Alpaca results yet. They appear once the Alpaca backtest writes results/alpaca/."

st.set_page_config(page_title="Crypto Index Fund · Alpaca", layout="wide", initial_sidebar_state="collapsed")
theme.inject_css()

# A banner on every page, so this copy can never be mistaken for the Coinbase fund
st.html('<div class="banner" style="background:rgba(255,193,7,0.14)"><b>Alpaca experiment.</b> '
        'Coins limited to Alpaca USD pairs. Reads results/alpaca/. The Coinbase fund is in the other dashboard.</div>')

nav = st.navigation([
    st.Page(pages.overview, title="Overview", url_path="overview", default=True),
    st.Page(pages.holdings, title="Holdings", url_path="holdings"),
    st.Page(pages.performance, title="Performance", url_path="performance"),
    st.Page(pages.trade_log, title="Trade log", url_path="trade-log"),
    st.Page(pages.rebalance, title="Next rebalance", url_path="next-rebalance"),
], position="top")
nav.run()

# Bottom status bar without the Refresh button (see the note at the top)
used, last = shell.api_status(shell._month_key())
with st.container(key="statusbar", horizontal=True, vertical_alignment="center"):
    st.html(shell._status_html(MODE, used, last))

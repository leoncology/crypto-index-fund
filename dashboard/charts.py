"""Plotly figures with the design spec's shared layout ("Plotly styling" section)."""

import math

import plotly.graph_objects as go

from dashboard.theme import C, SERIES

BASE_LAYOUT = dict(
    paper_bgcolor="#1A1A1A", plot_bgcolor="#1A1A1A",
    font=dict(family="Open Sans, sans-serif", size=12, color="rgba(255,255,255,0.50)"),
    margin=dict(l=52, r=12, t=8, b=28),
    showlegend=False,             # the legend is an HTML row above the chart
    hovermode="x unified",
    hoverlabel=dict(bgcolor="#2D2D2D", bordercolor="rgba(255,255,255,0.10)",
                    font=dict(family="Open Sans, sans-serif", size=12, color="#F4F4F4")),
    xaxis=dict(showgrid=False, zeroline=False, showline=False, ticks="",
               tickfont=dict(size=11, color="rgba(255,255,255,0.50)")),
    yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.08)", gridwidth=1,
               zeroline=False, showline=False, ticks="",
               tickfont=dict(size=11, color="rgba(255,255,255,0.50)")),
)
CONFIG = dict(displayModeBar=False, displaylogo=False)

# Columns of the value table -> series names (fixed colors in theme.SERIES)
VALUE_COLUMNS = {"btc_value_usd": "BTC buy-and-hold", "sp500_value_usd": "S&P 500",
                 "portfolio_value_usd": "Portfolio"}   # Portfolio LAST so it draws on top


def _log_ticks(lo, hi):
    """1-2-5 ticks covering [lo, hi], like the spec's [50, 100, 200, 500, 1000, 2000]."""
    ticks = []
    for exp in range(math.floor(math.log10(lo)) - 1, math.ceil(math.log10(hi)) + 1):
        for m in (1, 2, 5):
            ticks.append(m * 10 ** exp)
    inside = [t for t in ticks if lo * 0.8 <= t <= hi * 1.25]   # a little room on both ends
    return inside or [100]


def value_chart(values, log=True, height=300):
    """Value lines (portfolio, BTC, S&P 500), values already rebased to $100."""
    fig = go.Figure()
    for col, name in VALUE_COLUMNS.items():
        if col not in values or values[col].isna().all():
            continue   # paper has no benchmark lines
        color, width = SERIES[name]
        fig.add_trace(go.Scatter(x=values.index, y=values[col], name=name, mode="lines",
                                 line=dict(color=color, width=width, shape="linear"),
                                 hovertemplate="%{fullData.name}: $%{y:,.2f}<extra></extra>"))
    fig.update_layout(**BASE_LAYOUT, height=height)
    lo, hi = float(values.min().min()), float(values.max().max())
    if log:
        ticks = _log_ticks(lo, hi)
        # explicit labels: Plotly drops tickprefix on log axes with fixed tickvals
        fig.update_yaxes(type="log", tickvals=ticks, ticktext=[f"${t:,.0f}" for t in ticks])
    else:
        fig.update_yaxes(type="linear", tickprefix="$", tickformat=",.0f")
    span_days = (values.index[-1] - values.index[0]).days
    fig.update_xaxes(dtick="M12" if span_days > 540 else "M3", tickformat="%Y" if span_days > 540 else "%b %Y",
                     hoverformat="%Y-%m-%d")
    return fig


def weight_bars(coins, traces, height=None, show_text=False):
    """Horizontal weight bars, largest on top, 0-24% axis with the dashed 20% cap line.
    traces: list of (name, weights_in_percent, color_or_color_list)."""
    fig = go.Figure()
    for name, w, colors in traces:
        bar = dict(orientation="h", x=w, y=coins, name=name, marker=dict(color=colors, line=dict(width=0)),
                   hovertemplate="%{y}: %{x:.2f}%<extra>" + name + "</extra>")
        if show_text:
            bar.update(text=w, texttemplate="%{x:.1f}%", textposition="outside", cliponaxis=False,
                       textfont=dict(size=11, color="rgba(255,255,255,0.72)"))
        fig.add_trace(go.Bar(**bar))
    layout = {**BASE_LAYOUT, "hovermode": "closest"}   # one bar at a time, not the x-unified box
    layout["margin"] = dict(l=52, r=40, t=24, b=28)       # room for the "20% cap" label and bar text
    fig.update_layout(**layout, height=height or 30 * len(coins) + 40,
                      barmode="group", bargap=0.35, bargroupgap=0.1)
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=13, color="rgba(255,255,255,0.72)"))
    fig.update_xaxes(showgrid=True, gridcolor=C["grid"], ticksuffix="%", range=[0, 24], dtick=5)
    fig.add_vline(x=20, line=dict(color=C["cap"], width=1, dash="dash"),
                  annotation_text="20% cap", annotation_position="top right",
                  annotation_font=dict(size=11, color="rgba(255,255,255,0.72)"))
    return fig

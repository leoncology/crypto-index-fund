"""Look of the dashboard: color tokens, the injected CSS, and small HTML building blocks.

Every value comes from dashboard_design/spec/developer_spec.md. Streamlit's own widgets are
restyled with CSS on data-testid / st-key-* selectors, which can change between Streamlit versions;
they were checked against Streamlit 1.60.0 (pinned in the HANDOFF).
"""

from html import escape

import streamlit as st

# ------------------------------------------------------------------ color tokens (spec "Color tokens")
C = {
    "page": "#121212", "bar": "#1E1638", "nav_active": "rgba(159,154,255,0.18)",
    "panel": "#1A1A1A", "raised": "#2D2D2D", "border": "rgba(255,255,255,0.10)",
    "border_row": "rgba(255,255,255,0.06)", "text": "#F4F4F4",
    "text2": "rgba(255,255,255,0.72)", "muted": "rgba(255,255,255,0.50)",
    "accent": "#6633FF", "accent2": "#7B63FF", "accent3": "#9F9AFF",
    "gain": "#3DD68C", "gain_bg": "rgba(61,214,140,0.14)",
    "loss": "#FF6B6B", "loss_bg": "rgba(255,107,107,0.14)",
    "drift": "#FFB020", "drift_bg": "rgba(255,176,32,0.10)", "grid": "rgba(255,255,255,0.08)",
    "target": "rgba(255,255,255,0.35)", "cap": "rgba(255,255,255,0.45)",
}
# Fixed series colors and line widths, the same on every chart and legend
SERIES = {"Portfolio": ("#9F9AFF", 2.5), "BTC buy-and-hold": ("#F7931A", 1.5), "S&P 500": ("#3B82F6", 1.5)}

BG_URL = "/app/static/ascii-fuji.png"  # served by Streamlit static serving from ./static/

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Arimo:wght@400&family=Open+Sans:wght@400;500;600&display=swap');

/* ---------- base ---------- */
html, body, .stApp, [data-testid="stAppViewContainer"] {{
  font-family: "Open Sans", sans-serif; background: {C['page']}; color: {C['text']};
}}
.stApp {{ font-size: 14px; }}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"], #MainMenu, footer {{ display: none !important; }}
[data-testid="stToolbar"] {{ background: transparent; position: static; flex: 1; height: 56px; padding: 0; }}

/* ---------- top nav (Streamlit's header with position="top" navigation) ---------- */
header[data-testid="stHeader"] {{
  background: {C['bar']} !important; height: 56px; min-height: 56px; border: none; box-shadow: none;
  padding: 0 32px; display: flex; align-items: center; z-index: 100;
}}
header[data-testid="stHeader"]::before {{
  content: "Crypto Index Fund"; font: 600 16px/24px "Open Sans", sans-serif; color: {C['text']};
  margin-right: 32px; white-space: nowrap;
}}
header[data-testid="stHeader"] a, header[data-testid="stHeader"] [data-testid="stTopNavLink"] {{
  height: 32px; padding: 0 12px; border-radius: 4px; font-size: 14px; color: {C['text2']};
  background: transparent; display: inline-flex; align-items: center; text-decoration: none;
}}
header[data-testid="stHeader"] a[aria-current="page"],
header[data-testid="stHeader"] a:has(span[aria-current="page"]),
header[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] {{
  background: {C['nav_active']} !important; color: {C['text']}; font-weight: 500;
}}
header[data-testid="stHeader"] a span, header[data-testid="stHeader"] a p {{ color: inherit; font-size: 14px; }}

/* ---------- main area: purple glow + dimmed ASCII Fuji, fixed to the window ---------- */
[data-testid="stMain"], [data-testid="stAppViewContainer"] > section {{
  background:
    radial-gradient(1200px 640px at 0% 0%, rgba(102,51,255,0.08), rgba(102,51,255,0) 70%),
    linear-gradient(rgba(18,18,18,0.75), rgba(18,18,18,0.75)),
    url("{BG_URL}") center bottom 56px / 100% auto no-repeat,
    {C['page']};
  background-attachment: fixed;
}}
[data-testid="stMainBlockContainer"], .block-container {{
  max-width: none !important; padding: 88px 32px 88px 32px !important;  /* 56px nav + 32px gap on top */
}}

/* ---------- panels: st.container(key="panel_...") ---------- */
[class*="st-key-panel"] {{
  background: {C['panel']}; border-radius: 8px; padding: 20px; border: none; gap: 16px;
}}
[class*="st-key-panel"] [data-testid="stPlotlyChart"] {{ background: {C['panel']}; }}
.panel-title {{ font: 600 16px/24px "Open Sans", sans-serif; color: {C['text']}; margin: 0; }}
.panel-desc {{ font-size: 13px; color: {C['muted']}; margin-top: 4px; }}

/* ---------- page header ---------- */
.page-head {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; }}
.section-label {{ font-size: 11px; font-weight: 500; color: {C['muted']}; text-transform: uppercase;
  letter-spacing: 0.10em; margin-bottom: 8px; }}
h1.page-title {{ font-family: Arimo, Helvetica, Arial, sans-serif !important; font-size: 84px !important;
  font-weight: 400 !important; line-height: 92px !important; letter-spacing: -0.02em; color: {C['text']};
  margin: 0 !important; padding: 0 !important; white-space: nowrap; }}
.caret {{ display: inline-block; width: 6px; height: 72px; margin-left: 16px; vertical-align: -10px;
  border-radius: 2px; background: #9F9AFF; animation: caret-throb 1.2s ease-in-out infinite; }}
@keyframes caret-throb {{ 0%,100% {{ opacity: 1 }} 50% {{ opacity: 0.2 }} }}
@media (prefers-reduced-motion: reduce) {{ .caret {{ animation: none; }} }}
.head-right {{ display: flex; align-items: center; gap: 16px; padding-bottom: 12px; white-space: nowrap;
  font-size: 13px; color: {C['muted']}; }}

/* ---------- metric tiles ---------- */
.tiles {{ display: grid; gap: 16px; margin: 0; }}
.tile {{ background: {C['panel']}; border-radius: 8px; padding: 16px; display: flex; flex-direction: column;
  gap: 6px; min-width: 0; }}
.tile .lbl {{ font-size: 12px; color: {C['muted']}; }}
.tile .val {{ font-size: 24px; font-weight: 500; color: {C['text']}; white-space: nowrap;
  font-variant-numeric: tabular-nums; line-height: 32px; }}
.tiles.t7 .val {{ font-size: 20px; }}
@media (min-width: 1400px) {{ .tiles.t7 .val {{ font-size: 24px; }} }}
.tile .ctx {{ font-size: 12px; color: {C['muted']}; }}
.tile .ctx.gain {{ color: {C['gain']}; }} .tile .ctx.loss {{ color: {C['loss']}; }}
.tile .ctx.driftc {{ color: {C['drift']}; font-weight: 400; }}

/* ---------- badges ---------- */
.badge {{ display: inline-block; border-radius: 4px; padding: 1px 6px; font-size: 11px; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.07em; line-height: 18px; white-space: nowrap; }}
.badge.mode {{ padding: 3px 8px; letter-spacing: 0.08em; }}
.badge.mode.big {{ padding: 5px 10px; }}
.badge.backtest {{ color: #C5CBD6; background: rgba(148,163,184,0.12); border: 1px solid #5B6475; }}
.badge.paper {{ color: #8CC2FF; background: rgba(76,154,255,0.16); border: 1px solid #4C9AFF; }}
.badge.live {{ color: #FFFFFF; background: #D6293E; border: 1px solid #D6293E; }}
.badge.live::before {{ content: ""; display: inline-block; width: 6px; height: 6px; border-radius: 50%;
  background: #fff; margin-right: 6px; vertical-align: 1px; }}
.badge.filled, .badge.entering {{ color: {C['gain']}; background: {C['gain_bg']}; }}
.badge.leaving {{ color: {C['loss']}; background: {C['loss_bg']}; }}
.badge.staying {{ color: {C['text2']}; background: rgba(255,255,255,0.06); }}
.badge.skipped {{ color: {C['muted']}; background: rgba(255,255,255,0.04); border: 1px solid {C['border']}; }}
.badge.intended {{ color: {C['accent3']}; background: rgba(159,154,255,0.14); }}
.badge.over {{ color: {C['drift']}; background: rgba(255,176,32,0.14); }}
.badge.preview {{ color: #fff; background: {C['accent']}; }}
.side-buy {{ color: {C['gain']}; font-size: 11px; font-weight: 600; letter-spacing: 0.07em; }}
.side-sell {{ color: {C['loss']}; font-size: 11px; font-weight: 600; letter-spacing: 0.07em; }}

/* ---------- HTML tables ---------- */
.tbl-wrap {{ overflow-x: auto; }}
.tbl-wrap.scroll {{ max-height: 640px; overflow-y: auto; }}
table.t {{ width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; border: none; }}
table.t th {{ height: 36px; padding: 0 12px; font-size: 12px; font-weight: 500; color: {C['muted']};
  text-align: left; border: none; border-bottom: 1px solid {C['border']}; white-space: nowrap;
  background: {C['panel']}; position: sticky; top: 0; z-index: 1; }}
table.t td {{ height: 40px; padding: 0 12px; font-size: 13px; color: {C['text']}; border: none;
  border-bottom: 1px solid {C['border_row']}; white-space: nowrap; }}
table.t th.num, table.t td.num {{ text-align: right; }}
table.t td.coin {{ font-weight: 500; }}
table.t tr.skipped td {{ color: {C['muted']}; background: rgba(255,255,255,0.025); }}
table.t tr.skipped td.coin {{ font-weight: 400; }}
table.t tr.hi td {{ background: {C['drift_bg']}; }}
table.t tr.total td {{ font-weight: 600; }}
table.t td.reason {{ font-style: italic; color: {C['text2']}; }}
table.t tr.skipped td.reason {{ color: {C['text2']}; }}
.gain {{ color: {C['gain']}; }} .loss {{ color: {C['loss']}; }} .driftc {{ color: {C['drift']}; font-weight: 600; }}
.muted {{ color: {C['muted']}; }}
table.t td.cg {{ background: {C['gain_bg']}; color: {C['gain']}; }}
table.t td.cl {{ background: {C['loss_bg']}; color: {C['loss']}; }}
table.t td.yr {{ font-weight: 600; }}
table.t td.gain {{ color: {C['gain']}; }} table.t td.loss {{ color: {C['loss']}; }}
.foot {{ font-size: 12px; color: {C['muted']}; margin-top: 12px; }}

/* ---------- legend row and empty states ---------- */
.legend {{ display: flex; flex-wrap: wrap; gap: 16px; align-items: center; font-size: 12px; color: {C['text2']};
  min-height: 28px; }}
.legend .ln {{ display: inline-block; width: 12px; height: 2px; border-radius: 1px; margin-right: 6px;
  vertical-align: middle; }}
.legend .sq {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px;
  vertical-align: -1px; }}
.empty {{ height: 200px; display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; gap: 6px; color: {C['text']}; font-size: 14px; }}
.empty .sub {{ color: {C['text2']}; font-size: 13px; max-width: 420px; }}
.empty .ico {{ width: 20px; height: 20px; margin-bottom: 6px; background: url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' fill='none' stroke='rgba(255,255,255,0.72)' stroke-width='1.5'%3E%3Cpath d='M3 16h14'/%3E%3Cpath d='M4 13l4-4 3 3 5-6'/%3E%3C/svg%3E") no-repeat; }}

/* ---------- preview banner ---------- */
.banner {{ background: rgba(102,51,255,0.10); border-radius: 8px; padding: 14px 20px; display: flex;
  align-items: center; gap: 16px; font-size: 14px; color: {C['text']}; flex-wrap: wrap; }}

/* ---------- widgets: buttons, inputs, segmented control ---------- */
.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"] {{
  height: 36px; min-height: 36px; border-radius: 4px; font-size: 14px; font-weight: 600; padding: 0 16px;
  box-shadow: none;
}}
[data-testid="stBaseButton-primary"] {{ background: {C['accent']}; border: none; color: #fff; }}
[data-testid="stBaseButton-primary"]:hover {{ background: #7547FF; color: #fff; border: none; }}
[data-testid="stBaseButton-secondary"] {{ background: transparent; border: 1px solid rgba(255,255,255,0.20);
  color: {C['text']}; }}
[data-testid="stBaseButton-primary"]:disabled, [data-testid="stBaseButton-secondary"]:disabled {{
  background: {C['raised']} !important; color: {C['muted']} !important; border: 1px solid {C['border']} !important; }}
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {{ font-size: 12px !important; color: {C['muted']}; }}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-testid="stDateInput"] input {{
  min-height: 32px; background: {C['raised']} !important; border: 1px solid {C['border']} !important;
  border-radius: 4px !important; font-size: 13px;
}}
[data-testid="stButtonGroup"] button {{ height: 28px; min-height: 28px; padding: 0 12px; border-radius: 4px !important;
  font-size: 12px; font-weight: 400; background: transparent; border: 1px solid {C['border']};
  color: {C['text2']}; margin-right: 4px; }}
[data-testid="stButtonGroup"] button[kind*="Active"], [data-testid="stButtonGroup"] button[aria-checked="true"] {{
  background: {C['raised']}; color: {C['text']}; }}

/* ---------- bottom status bar: st.container(key="statusbar") fixed to the window ---------- */
.st-key-statusbar {{
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 100; min-height: 56px; background: {C['bar']};
  padding: 10px 32px; display: flex; flex-direction: row !important; align-items: center; gap: 24px;
  flex-wrap: wrap;
}}
.st-key-statusbar > div {{ width: auto !important; flex: 0 0 auto; }}
.st-key-statusbar > div:first-child {{ flex: 1 1 auto; }}   /* the text part takes the free width */
.st-key-statusbar [data-testid="stHtml"], .st-key-statusbar .stHtml {{ width: 100%; }}
.sb {{ width: 100%; display: flex; align-items: center; gap: 24px; font-size: 14px; color: {C['text2']}; flex-wrap: wrap; }}
.sb .v {{ color: {C['text']}; }}
.sb .push {{ margin-left: auto; display: flex; align-items: center; gap: 16px; }}
.sb .bar {{ width: 120px; height: 4px; border-radius: 2px; background: rgba(255,255,255,0.12); overflow: hidden; }}
.sb .bar > i {{ display: block; height: 100%; background: {C['accent3']}; }}
.sb .over {{ color: {C['loss']}; }}
.sb .stale {{ color: {C['drift']}; }}

/* ---------- refresh dialog ---------- */
div[role="dialog"] {{ background: {C['panel']} !important; border: none; border-radius: 8px; }}
.dl-row {{ display: flex; justify-content: space-between; padding: 10px 0; font-size: 13px;
  border-bottom: 1px solid {C['border_row']}; }}
.dl-row.tot {{ font-weight: 600; border-bottom: none; }}
.dl-sub {{ font-size: 13px; color: {C['muted']}; margin-bottom: 8px; }}
.dl-budget {{ display: flex; justify-content: space-between; font-size: 12px; color: {C['muted']}; margin-top: 8px; }}
.dl-bar {{ height: 4px; border-radius: 2px; background: rgba(255,255,255,0.12); display: flex; overflow: hidden; margin: 6px 0 12px; }}
.dl-bar > i {{ display: block; height: 100%; }}
.dl-err {{ color: {C['loss']}; font-size: 13px; }}
.dl-note {{ font-size: 13px; color: {C['text']}; }}
</style>
"""

# Small chart icon for empty states. st.html strips inline <svg>, so it is a CSS background (.empty .ico).
EMPTY_ICON = '<span class="ico" aria-hidden="true"></span>'


def inject_css():
    """Put the CSS on the page (once per run; it is small because the image is served, not inlined)."""
    st.html(CSS)


# ------------------------------------------------------------------ HTML building blocks
def mode_badge(mode, big=False):
    return f'<span class="badge mode {mode.lower()}{" big" if big else ""}">{escape(mode)}</span>'


def badge(text, kind):
    return f'<span class="badge {kind}">{escape(text)}</span>'


def page_header(section, title, mode, right_text):
    """Section label + Arimo title with the throbbing caret (left), mode badge + data date (right)."""
    st.html(
        f'<div class="page-head"><div><div class="section-label">{escape(section)}</div>'
        f'<h1 class="page-title">{escape(title)}<span class="caret" aria-hidden="true"></span></h1></div>'
        f'<div class="head-right">{mode_badge(mode)}<span>{escape(right_text)}</span></div></div>')


def tiles(items):
    """A row of metric tiles. items: list of (label, value, context, context_class or '')."""
    n = len(items)
    cells = "".join(
        f'<div class="tile"><div class="lbl">{escape(l)}</div><div class="val">{escape(v)}</div>'
        f'<div class="ctx {cls}">{escape(c)}</div></div>' for l, v, c, cls in items)
    st.html(f'<div class="tiles t{n}" style="grid-template-columns: repeat({n}, minmax(0, 1fr));">{cells}</div>')


def panel_title(title, desc):
    st.html(f'<div><div class="panel-title">{escape(title)}</div><div class="panel-desc">{escape(desc)}</div></div>')


def empty_state(title, sub):
    st.html(f'<div class="empty">{EMPTY_ICON}<div>{escape(title)}</div><div class="sub">{escape(sub)}</div></div>')


def line_legend():
    """Legend row for the value charts (drawn in HTML, as the spec prefers)."""
    parts = "".join(f'<span><span class="ln" style="background:{c}; height:{max(w, 2):.0f}px"></span>{escape(n)}</span>'
                    for n, (c, w) in SERIES.items())
    return f'<div class="legend">{parts}</div>'


def square_legend(items):
    """Legend row for bar charts: items = [(label, color)]."""
    parts = "".join(f'<span><span class="sq" style="background:{c}"></span>{escape(n)}</span>' for n, c in items)
    return f'<div class="legend">{parts}</div>'


def table(columns, rows, scroll=False, foot=None):
    """Static HTML table. columns: [(header, 'num' or '')]. rows: [(row_class, [(cell_html, cell_class)])].
    Cell HTML must already be escaped by the caller."""
    head = "".join(f'<th class="{cls}">{escape(h)}</th>' for h, cls in columns)
    body = "".join(f'<tr class="{rc}">' + "".join(f'<td class="{cc}">{html}</td>' for html, cc in cells) + "</tr>"
                   for rc, cells in rows)
    foot_html = f'<div class="foot">{escape(foot)}</div>' if foot else ""
    st.html(f'<div class="tbl-wrap{" scroll" if scroll else ""}"><table class="t"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>{foot_html}')

*Design spec · v1*

# Crypto Index Fund dashboard: developer spec

Local, read-only Streamlit + Plotly dashboard for one user monitoring a rules-based $100 crypto index fund (top 10 eligible coins by score, score-weighted, 20% cap, rebalanced on the 1st). Dark theme only, no light mode or toggle. Design width 1440px, must work at 1280px. The app never places orders: there is no trade, order or execute control anywhere. Do not use the Blockworks name, logo or watermark; the title is plain text "Crypto Index Fund".

## Color tokens

| Token | Value | Used for |
| --- | --- | --- |
| `bg.page` | `#121212` | Page background behind everything |
| `bg.glow` | `radial-gradient(1200px 640px at 0% 0%, rgba(102,51,255,0.08), rgba(102,51,255,0) 70%), #121212` | Main content area background on every page, between the top nav and bottom bar (not on the bars). Faint #6633FF glow in the top-left corner fading to flat #121212. Panels stay solid #1A1A1A on top of it |
| `bg.ascii` | `ascii-fuji.png at 25% visibility` | ASCII Mount Fuji image behind the main area on every page, anchored bottom-center, full width. Dimmed by a rgba(18,18,18,0.75) layer; the purple glow sits on top. Panels stay solid #1A1A1A over it. Keep the © OpenStreetMap / playcharted.com attribution line in the image |
| `bar.bg` | `#1E1638` | Top nav bar and bottom status bar background (deep purple tint) |
| `bar.navActive` | `rgba(159,154,255,0.18)` | Active page tab in the top nav |
| `bg.panel` | `#1A1A1A` | Panels, metric tiles, chart paper and plot area, dialog |
| `bg.raised` | `#2D2D2D` | Active segmented button, inputs, tooltip background, progress-bar track |
| `border` | `rgba(255,255,255,0.10)` | 1px border on inputs, segmented buttons and the table header underline only. No section has an outline: panels, metric tiles, the top and bottom bars, the preview banner, empty-state boxes and the refresh dialog are separated by fill color alone. No shadows anywhere |
| `border.row` | `rgba(255,255,255,0.06)` | Table row dividers |
| `text.primary` | `#F4F4F4` | Page title, panel titles, metric values, table cells |
| `text.secondary` | `rgba(255,255,255,0.72)` | Inactive nav, legend text, skip reasons, neutral drift values |
| `text.muted` | `rgba(255,255,255,0.50)` | Section labels, panel descriptions, metric labels, table headers, axis ticks, skipped rows |
| `accent` | `#6633FF` | Primary button (Refresh data), PREVIEW tag |
| `accent.2` | `#7B63FF` | Current-weight bars, Staying bars |
| `accent.3` | `#9F9AFF` | Links, Entering bars, preview banner dashed border, API budget bar fill |
| `gain` | `#3DD68C` | Positive returns, BUY side, FILLED badge text, ENTERING badge |
| `gain.bg` | `rgba(61,214,140,0.14)` | Positive month cells, FILLED / ENTERING badge fill |
| `loss` | `#FF6B6B` | Negative returns, SELL side, LEAVING badge, over-budget warning |
| `loss.bg` | `rgba(255,107,107,0.14)` | Negative month cells, LEAVING badge fill |
| `drift` | `#FFB020` | Drift value and bar when |drift| > threshold |
| `drift.bg` | `rgba(255,176,32,0.10)` | Whole-row tint for high-drift holdings rows |
| `grid` | `rgba(255,255,255,0.08)` | Plotly horizontal grid lines |
| `series.portfolio` | `#9F9AFF` | Portfolio line, 2.5px, on every chart |
| `series.btc` | `#F7931A` | BTC buy-and-hold line, 1.5px, on every chart |
| `series.spx` | `#3B82F6` | S&P 500 line, 1.5px, on every chart |
| `series.target` | `rgba(255,255,255,0.35)` | Target-weight bars; 20% cap reference line uses rgba(255,255,255,0.45) dashed |
| `mode.backtest` | `#C5CBD6 text · rgba(148,163,184,0.12) fill · #5B6475 border` | BACKTEST badge (outline style) |
| `mode.paper` | `#8CC2FF text · rgba(76,154,255,0.16) fill · #4C9AFF border` | PAPER badge (tinted style) |
| `mode.live` | `#FFFFFF text · #D6293E solid fill + white 6px dot` | LIVE badge (solid style) |

Series colors are fixed: Portfolio is always #9F9AFF, BTC always #F7931A, S&P 500 always #3B82F6, on every page and in every legend.

## Type scale (Open Sans, 14px base; page titles Arimo)

| Role | Size | Weight | Color | Notes |
| --- | --- | --- | --- | --- |
| Page title | 84px | 400 | text.primary | Arimo 400, a free Helvetica lookalike on Google Fonts (stack: Arimo, Helvetica, Arial, sans-serif). line-height 92px, letter-spacing -0.02em. Not bold. The only element not in Open Sans. Followed by a throbbing caret: a 6px × 72px bar in #9F9AFF, 16px left gap, 2px radius, vertical-align -10px, opacity pulsing 1 → 0.2 → 1 every 1.2s (ease-in-out, infinite). Decorative: aria-hidden. Stops animating when the OS asks for reduced motion. |
| Section label | 11px | 500 | text.muted | Uppercase, letter-spacing 0.10em. Above page title and at the left of the bottom bar. |
| Panel title | 16px | 600 | text.primary | line-height 24px |
| Panel description | 13px | 400 | text.muted | One line, 4px under the title |
| Metric value | 24px | 500 | text.primary | Tabular numerals, no wrap |
| Metric label | 12px | 400 | text.muted | Above the value |
| Metric context | 12px | 400 | text.muted, or gain/loss when it states a return | Below the value |
| Table header | 12px | 500 | text.muted | Sentence case, 36px row, underline border |
| Table cell | 13px | 400 (coin column 500) | text.primary | Tabular numerals. Numbers right-aligned |
| Badge | 11px | 600 | per badge | Uppercase, letter-spacing 0.06–0.08em |
| Body / controls | 14px base; 12–13px in controls | 400–500 | text.primary / secondary | Open Sans throughout; page titles in Arimo |
| Chart text | 11px ticks, 12px legend + tooltip | 400 | muted ticks, secondary legend, primary tooltip | Open Sans |

## Spacing and shape

| Item | Value |
| --- | --- |
| Page padding (main area) | 32px all sides |
| Top nav | 56px high, 32px side padding, 32px gap between title and tabs; tabs 32px high, 12px padding, 4px gap |
| Bottom status bar | 56px high, fixed to the bottom of the window, 32px side padding, 24px gap between items. Add 88px bottom padding to the main area so the last panel is not hidden behind it |
| Gap between header, tile row, panel grid | 24px |
| Gap between panels and between tiles | 16px |
| Panel padding | 20px; 16px gap between title block, controls and chart |
| Metric tile padding | 16px; 6px gap between label, value, context |
| Table row height | 40px body, 36px header; 12px cell padding left/right |
| Radius | 8px panels, tiles, dialog, status block; 4px buttons, tabs, inputs, badges |
| Controls height | Buttons 36px; inputs 32px; segmented buttons 28px |

## Page layouts (12-column grid in the main area)

| Page | Layout, top to bottom |
| --- | --- |
| Every page | Top nav (56px) → main → bottom status bar (56px, fixed). Main: section label + page title (left), mode badge + data date (right) → one row of metric tiles → 12-column panel grid. |
| 1 · Overview | Tiles (7, equal): Portfolio value · Total return · Return vs BTC · Return vs S&P 500 · Max drawdown · Fees paid · Cash. Row 2: Portfolio value vs benchmarks (span 8) | Current allocation bar (span 4). Row 3: Last rebalance table (span 12). |
| 2 · Holdings | Tiles (5): Holdings value · Coins held · Cash · Largest drift · Rows over threshold. Row 2: Holdings table with Drift threshold + Sort selects (span 7) | Current vs target weight bars (span 5). |
| 3 · Performance | Tiles (5): Portfolio · BTC buy-and-hold · S&P 500 · CAGR · Max drawdown. Row 2: Value rebased to $100 line chart, 340px tall (span 12). Row 3: Monthly returns table, years × Jan–Dec + Year (span 12). |
| 4 · Trade log | Tiles (4): Orders · Filled · Skipped · Fees in filter (all reflect current filter). Row 2: Orders table (span 12) with filters From, To, Coin, Status, Clear filters above it. |
| 5 · Next rebalance | PREVIEW banner (full width) → tiles (5): Rebalance date · Starting cash · Planned buys · Estimated fees · Membership. Row 2: Planned trades table (span 7) | New target weights bars (span 5). |
| At 1280px | Same grid; columns shrink. Tables scroll horizontally inside their panel. Tile values must not wrap: if a 7-tile row gets too tight, drop metric value to 20px. |

## Plotly styling

```python
# ---- shared layout (apply to every figure) ----
BASE_LAYOUT = dict(
    paper_bgcolor="#1A1A1A", plot_bgcolor="#1A1A1A",
    font=dict(family="Open Sans, sans-serif", size=12, color="rgba(255,255,255,0.50)"),
    margin=dict(l=52, r=12, t=8, b=28),
    showlegend=False,            # legend is drawn as a row of controls above the chart (see mockups);
                                 # if you use Plotly's legend instead: orientation="h", x=0, y=1.02,
                                 # xanchor="left", yanchor="bottom", font=dict(size=12, color="rgba(255,255,255,0.72)")
    hovermode="x unified",
    hoverlabel=dict(bgcolor="#2D2D2D", bordercolor="rgba(255,255,255,0.10)",
                    font=dict(family="Open Sans, sans-serif", size=12, color="#F4F4F4")),
    xaxis=dict(showgrid=False, zeroline=False, showline=False, ticks="",
               tickfont=dict(size=11, color="rgba(255,255,255,0.50)")),
    yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.08)", gridwidth=1,
               zeroline=False, showline=False, ticks="",
               tickfont=dict(size=11, color="rgba(255,255,255,0.50)")),
)
CONFIG = dict(displayModeBar=False, displaylogo=False)   # st.plotly_chart(fig, config=CONFIG, use_container_width=True)

SERIES = {"Portfolio": ("#9F9AFF", 2.5), "BTC buy-and-hold": ("#F7931A", 1.5), "S&P 500": ("#3B82F6", 1.5)}

# ---- 1. Value line chart (Overview 300px tall, Performance 340px) ----
go.Scatter(x=dates, y=values, name=name, mode="lines",
           line=dict(color=SERIES[name][0], width=SERIES[name][1], shape="linear"),
           hovertemplate="%{fullData.name}: $%{y:,.2f}<extra></extra>")
yaxis: type="log" when the Log segment is active (default), tickprefix="$",
       tickvals=[50,100,200,500,1000,2000]; linear: tickprefix="$", tickformat=",.0f"
xaxis: dtick="M12", tickformat="%Y"; hover header format "%Y-%m-%d" (xaxis.hoverformat)
Portfolio trace is added LAST so it draws on top.

# ---- 2. Horizontal weight bars (Overview allocation, Holdings, Rebalance) ----
go.Bar(orientation="h", x=weights, y=coins, marker=dict(color=colors, line=dict(width=0)),
       hovertemplate="%{y}: %{x:.2f}%<extra></extra>")
Holdings: two traces, barmode="group", bargap=0.35, bargroupgap=0.1
    Current: color "#7B63FF", or "#FFB020" for coins where |drift| > threshold (per-bar color list)
    Target:  color "rgba(255,255,255,0.35)"
Overview allocation: one trace "#7B63FF", text=weights, texttemplate="%{x:.1f}%",
    textposition="outside", textfont=dict(size=11, color="rgba(255,255,255,0.72)")
Rebalance: one trace; Entering "#9F9AFF", Staying "#7B63FF"
All bar charts: yaxis autorange="reversed" (largest on top), showgrid=False;
    xaxis showgrid=True gridcolor="rgba(255,255,255,0.08)", ticksuffix="%", range=[0, 24]
    20% cap: fig.add_vline(x=20, line=dict(color="rgba(255,255,255,0.45)", width=1, dash="dash"),
             annotation_text="20% cap", annotation_font=dict(size=11, color="rgba(255,255,255,0.72)"))
    height = 30px per coin + 40px
```

## Components

| Component | Spec |
| --- | --- |
| Panel | bg.panel fill, NO border, 8px radius, 20px padding, no shadow. Panels separate from the page by fill color only. Title (16/600) + one-line muted description. Controls row sits under the description, left-aligned, then the chart or table. Streamlit: st.container(border=True) restyled by CSS (set its border to none). |
| Metric tile | bg.panel fill, 8px radius, 16px padding. No border. Label 12px muted → value 24px/500 → context 12px. Do not use Streamlit delta arrows; context text is colored gain/loss only when it is a return. |
| Table | No outer border inside the panel. Header 36px, 12px/500 muted, 1px border below. Rows 40px, 1px row divider rgba(255,255,255,0.06). Numbers right-aligned with tabular numerals. Dollars 2 decimals; weights 1 decimal (2 on Rebalance); drift in pp with sign. Use the true minus sign (−). |
| Badge | 4px radius, 1px 6px padding (status) or 3px 8px (mode), 11px/600 uppercase. FILLED: gain text on gain.bg. SKIPPED: muted text, 1px border, faint fill. BUY/SELL: gain/loss text, no fill. ENTERING gain, LEAVING loss, STAYING secondary on rgba(255,255,255,0.06). OVER x.x: drift text on rgba(255,176,32,0.14). |
| Mode badge | Shown twice: in the fixed bottom status bar (larger, 5px 10px; always visible) and at the top right of every page header. BACKTEST outline, PAPER tint, LIVE solid red with a white dot. |
| Buttons | Primary: #6633FF fill, white 14px/600, 36px, 4px radius. Secondary: transparent, 1px rgba(255,255,255,0.20) border, text.primary. Disabled: bg.raised, muted text. One primary per screen. No trade, order or execute buttons anywhere. |
| Segmented control | 28px buttons, 4px radius, 4px gap. Active: bg.raised, text.primary. Inactive: transparent, 1px border, text.secondary. Used for 1Y/3Y/All and Linear/Log. |
| Filter inputs | 32px high, bg.raised, 1px border, 4px radius, 13px text, 12px muted label above. Date range = two date inputs (From, To). Coin = multiselect, default All coins. Status = All / Filled / Skipped. |
| Top nav | Full width, bar.bg background, no border line. Left: "Crypto Index Fund" 16/600. Then 5 page tabs (Overview, Holdings, Performance, Trade log, Next rebalance): 32px, 4px radius, 14px; inactive text.secondary on no fill; active text.primary 500 on bar.navActive. Streamlit: st.navigation(pages, position="top") (1.46+), sidebar hidden. |
| Bottom status bar | Fixed to the bottom of the window, full width, bar.bg background, no border line. Left to right: STATUS label, mode badge, Last refresh value, Next rebalance value; pushed right: "API budget · Nov", 120px progress bar (accent.3 fill on rgba(255,255,255,0.12)), "142 / 1,000 requests", then the Refresh data primary button. Streamlit: st.container(key="statusbar") with CSS on .st-key-statusbar: position fixed, bottom 0, left 0, right 0, z-index 100. |
| Refresh confirmation | st.dialog titled "Refresh data?". Lists planned calls by group and a total, shows budget after refresh as a two-part bar, says "No orders are placed." Buttons: Cancel (secondary) and "Pull N calls" (primary). If N exceeds remaining budget: primary disabled, red explanation. During pull: button reads "Pulling data…" and is disabled; on success close and st.toast("Data refreshed · N calls"); on error show an error panel and keep old data. |
| Preview banner | Rebalance page only. Full width, 8px radius, no border, rgba(102,51,255,0.10) fill. Solid PREVIEW tag + "Nothing has been traded…" + muted "This dashboard cannot place orders." |

## Empty and edge states

| State | Treatment |
| --- | --- |
| No data yet | Before the first pull: tiles show "—" with context "No data yet". Charts are replaced by a 200px box (no border): small chart icon, "No data yet", "Press Refresh data in the bottom bar to pull prices for the first time." Last refresh reads "Never". |
| No trades yet | Trade log and Overview's Last rebalance table: same dashed box, "No trades yet", "Orders appear here after the first rebalance. Next rebalance: YYYY-MM-DD." Tiles show 0 and $0.00. |
| Skipped trade row | Whole row muted (text.muted), faint rgba(255,255,255,0.025) row tint, side shown as plain muted text (no color), quantity, fill price and fee shown as "—", SKIPPED badge, reason in italic text.secondary: exactly "under $2" or "below venue minimum". |
| High-drift holdings row | |current − target| > threshold (default 2.0 pp, set by the Drift threshold select): row background drift.bg, drift value bold in drift color, OVER 2.0 badge after it. Matching bar in the weights chart turns #FFB020. |
| Filter returns nothing | Table area shows "No orders match these filters." with a secondary Clear filters button. |
| Over API budget | Bottom-bar budget numbers turn loss color when ≥ 90% used; dialog blocks the pull (see Refresh confirmation). |
| Stale data | If last refresh is older than 36 hours, the Last refresh value shows in drift color with "(stale)". |

See the Components and states artboard for drawn versions.

## Where Streamlit may not match exactly ("close enough" is fine)

- Tables: st.dataframe draws on a canvas, so fonts, 40px row height, row dividers and pill badges will not match exactly. Use pandas Styler for cell/row colors and text colors; render badges as colored text (e.g. "FILLED" in gain color on gain.bg). For the monthly-returns table and the small preview tables, a static HTML table via st.markdown(unsafe\_allow\_html=True) matches the mockup exactly; accept that it is not sortable.
- Panel controls row: Streamlit puts widget labels above widgets and adds its own spacing. Use label\_visibility="collapsed" and st.columns for the row; small spacing differences are fine.
- Segmented 1Y/3Y/All: use st.segmented\_control (Streamlit 1.40+) or st.radio(horizontal=True). Close enough if it looks like radio pills.
- Legend row above charts: drawing it in HTML is closest; using Plotly's own horizontal legend is acceptable.
- Mode badge in the page header: st.columns + st.markdown HTML. Exact vertical alignment with the title may differ by a few px.
- Top nav: st.navigation(position="top") gives Streamlit's own header tabs; restyle the background and active tab with CSS on [data-testid="stHeader"]. Exact tab shapes may differ. Before Streamlit 1.46, use st.columns of st.page\_link styled as tabs.
- Refresh confirmation: st.dialog has its own overlay, close button, width presets and title style. Match colors and contents; the frame can differ.
- Background glow: apply the bg.glow CSS to the main area, e.g. [data-testid="stMain"] (or [data-testid="stAppViewContainer"] on older versions), and keep the top nav and bottom bar on bar.bg. The selector name varies by Streamlit version; if the glow sits slightly off, that is close enough.
- ASCII background: in CSS on [data-testid="stMain"] use background: radial-gradient(1200px 640px at 0% 0%, rgba(102,51,255,0.08), rgba(102,51,255,0) 70%), linear-gradient(rgba(18,18,18,0.75), rgba(18,18,18,0.75)), url(data:image/png;base64,) center bottom / 100% auto no-repeat, #121212; plus background-attachment: fixed so the mountain stays at the bottom of the window above the status bar. Streamlit cannot serve a local file to CSS by path, so embed the PNG as base64 (or enable static file serving). Exact crop at 1280px can differ.
- Fonts: load Open Sans via [theme] font settings in .streamlit/config.toml (recent Streamlit) or a Google Fonts @import in injected CSS. Plotly uses the browser font, so it follows once Open Sans is loaded. Load Arimo (weight 400) from Google Fonts alongside Open Sans and style page titles with CSS on h1. Title caret: render the title with st.markdown as <h1>Overview<span class="caret" aria-hidden="true"></span></h1> and inject this CSS: .caret{display:inline-block;width:6px;height:72px;margin-left:16px;vertical-align:-10px;border-radius:2px;background:#9F9AFF;animation:caret-throb 1.2s ease-in-out infinite} @keyframes caret-throb{0%,100%{opacity:1}50%{opacity:0.2}} @media (prefers-reduced-motion: reduce){.caret{animation:none}}. It is pure CSS, no JavaScript. This is the only animation in the app.
- Tooltip: Plotly "x unified" hover looks close but not identical to the mockup box.
- Borders and radius on st.metric, st.container, inputs and buttons rely on CSS targeting data-testid selectors, which can change between Streamlit versions. Pin the Streamlit version.
- Fixed bottom bar: CSS position:fixed on a keyed container (Streamlit 1.39+ adds .st-key- classes). If it wraps to two lines at 1280px, that is acceptable; keep the mode badge on the first line.

```python
# .streamlit/config.toml
[theme]
base = "dark"
primaryColor = "#6633FF"
backgroundColor = "#121212"
secondaryBackgroundColor = "#1A1A1A"
textColor = "#F4F4F4"
font = "Open Sans"            # or load via CSS @import if your version lacks custom fonts
```

## About the mockup data

- Real figures from the brief: end values $245.05 / $1,174.68 / $220.63, max drawdown −93.0%, fees $73.55, cash 0%, holdings weights on 2025-10-31, and every number on the Next rebalance page.
- Derived from those: total return +145.05%, vs BTC −929.63 pp, vs S&P 500 +24.42 pp, CAGR +18.3%.
- Illustrative, replace with real data: the shape of the value lines between start and end, every monthly return cell, target weights and units on Holdings, all Trade log rows and their counts, API budget 142 / 1,000 and the 18 planned calls.

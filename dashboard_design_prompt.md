# Prompt for Claude Design: crypto index fund dashboard

Paste everything below the line into Claude Design.

---

Design a dashboard for a personal crypto index fund. I will hand your design to a developer who builds it as a local Streamlit app with Plotly charts, so I need a design spec the developer can follow exactly, plus mockups of each page.

## What the product is

A rules-based crypto index fund run by one person with $100 of his own money. Each month it picks the 10 highest-scoring eligible coins, weights them by score with a 20% cap per coin, and rebalances on the 1st. The dashboard is a single local page for one user to monitor holdings, returns, trades and the next rebalance. It is read-only: it never places orders, and there must be no "place orders" or "trade" button anywhere.

## Look and feel

Follow the look of the Blockworks Research analytics dashboards (app.blockworks.com/analytics): dark, quiet, chart-first. This is a look to follow, not a brand to copy: do not use the Blockworks name, logo or chart watermark anywhere. The fund has no logo; use plain text "Crypto Index Fund" as the title.

Measured from the Blockworks analytics pages:

- **Theme:** dark only. No light mode, no toggle.
- **Backgrounds:** page `#121212`; panels and cards `#1A1A1A`; raised or selected items (active tab, selected nav row, inputs) `#2D2D2D`.
- **Borders:** 1px `rgba(255,255,255,0.10)` around every panel. No drop shadows.
- **Corner radius:** 8px on panels, 4px on buttons, tabs, inputs and badges.
- **Text:** primary `#F4F4F4`; secondary `rgba(255,255,255,0.72)`; muted `rgba(255,255,255,0.50)`.
- **Accent:** purple `#6633FF` for the primary button and key highlights; lighter purples `#7B63FF` and `#9F9AFF` for lines, links and icons on dark.
- **Font:** Inter throughout, 14px base. Page title 28px at regular weight (400), not bold. Panel titles about 16 to 18px, semibold, with a one-line muted description under each, as Blockworks does ("Projects: Revenue" / "Total revenue from onchain projects").
- **Section labels:** small uppercase, letter-spaced, muted (like "ANALYTICS", "MARKETS").
- **Layout pattern:** left sidebar for page navigation, a small uppercase label above the page title, then a grid of bordered chart panels. Each panel has its title, description, small controls on the left under the title, then the chart.
- **Charts:** dark plot area matching the panel, thin horizontal grid lines only, axis labels in muted text, no chart border. Saturated series colors on dark (Blockworks uses a strong blue, orange and green).

Density: balanced. Each page has one row of key numbers at the top, then one or two charts and one table. Not terminal-dense, not sparse.

## Build limits the design must respect

- Streamlit app with Plotly charts, running locally in a desktop browser. Design for 1440px wide; it should still work at 1280px. No mobile layout needed.
- Streamlit gives: a left sidebar, columns, tabs, metric tiles, tables, buttons, date and select inputs, and custom CSS for colors, fonts, borders and radius. Avoid anything that needs custom JavaScript: no drag and drop, no hover-only menus, no animated transitions.
- Tables are plain rows and columns. Cell coloring and simple badges are possible; charts inside cells are not.
- Every chart is a Plotly chart, so give exact Plotly-friendly styling: series colors as hex, line widths, grid color, font sizes, hover tooltip format, legend position.

## Things that appear on every page

- **Mode badge:** BACKTEST, PAPER or LIVE, always visible, so paper and live are never confused. Give each mode a clearly different color.
- **Last refresh time** and **next rebalance date**.
- **"Refresh data" button.** Pressing it first shows the planned number of API calls and asks for confirmation before any real pull. Design that confirmation step.
- **API budget used this month** (requests made to the data provider), shown small, in the sidebar or footer.

## Pages

**1. Overview.** Portfolio value, total return, return vs BTC, return vs S&P 500, max drawdown, fees paid to date, cash %, mode badge, last refresh time, next rebalance date.

**2. Holdings.** A table with: coin, units, USD value, current weight, target weight, drift (current minus target). Rows where drift is above a set threshold are highlighted. Include a USD cash row. Add one chart of current vs target weight per coin.

**3. Performance.** A line chart of portfolio value vs BTC buy-and-hold vs S&P 500, all rebased to $100. Under it, a monthly return table (years as rows, months as columns), with positive and negative months colored.

**4. Trade log.** A table of every order: timestamp, coin, side (buy or sell), quantity, fill price, fee, status, and for skipped trades the reason ("under $2" or "below venue minimum"), plus the mode. Filters for date range and coin. Skipped trades must look clearly different from filled ones.

**5. Next rebalance preview.** Coins entering, leaving and staying; current weight and new target weight; planned trade in USD; estimated fees. Display only. Make it obvious this is a preview and that nothing has been traded.

## Realistic content for the mockups

Use these real figures so the mockups look right:

- Backtest from 2020-07-01 to 2025-10-31, $100 start: portfolio $245.05, BTC buy-and-hold $1,174.68, S&P 500 $220.63. Max drawdown -93.0%. Fees paid $73.55. Cash 0%.
- Holdings on 2025-10-31: DOGE 17.9%, SOL 15.9%, SUI 13.5%, ETH 12.4%, AVAX 10.8%, LINK 10.5%, PEPE 6.7%, XRP 5.1%, LTC 4.1%, AAVE 2.9%.
- Next rebalance preview for 2026-11-01, starting from $100 cash: NEAR 19.27% (+$19.10), HYPE 13.73% (+$13.61), ZEC 12.35% (+$12.24), SOL 12.35% (+$12.24), SUI 10.97% (+$10.87), UNI 9.59% (+$9.50), ETH 6.82% (+$6.76), PEPE 6.82% (+$6.76), ADA 4.05% (+$4.02), DOGE 4.05% (+$4.02). Estimated fees $0.89.
- Amounts are small (a $100 fund), so show dollars to two decimals and weights to one or two decimals.

## What I need back

1. A mockup of each of the 5 pages at 1440px wide, in the dark theme.
2. A written design spec the developer can follow without seeing this conversation:
   - color tokens with hex values and where each is used, including the three mode badge colors, gain and loss colors, the drift highlight, and one fixed color per chart series (portfolio, BTC, S&P 500), used the same way on every page;
   - type scale: size, weight and color for page title, section label, panel title, panel description, metric value, metric label, table header, table cell;
   - spacing: page padding, gap between panels, panel padding, table row height;
   - the layout of each page as a grid (which panels, in which order, how many columns each spans);
   - Plotly styling for each chart type;
   - the look of each component: metric tile, panel, table, badge, button, filter inputs, sidebar navigation, the refresh confirmation;
   - empty and edge states: no trades yet, no data yet, a skipped trade row, a holdings row with high drift.
3. A short list of anything in the design that Streamlit may not be able to match exactly, so the developer knows where "close enough" is acceptable.

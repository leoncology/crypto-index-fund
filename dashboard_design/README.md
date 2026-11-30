# Crypto Index Fund dashboard: design handoff

Design for a local, read-only Streamlit + Plotly dashboard that monitors a $100 rules-based crypto index fund. Build it to match the mockups and follow the spec.

## Start here

1. Read `spec/developer_spec.md` (same content as `spec/developer_spec.pdf`). It has every color, font size, spacing value, page layout, Plotly setting and component rule.
2. Use the PNGs in `mockups/` as the visual target. They are 1440px wide, shown at 2x.
3. Copy `assets/.streamlit/` into the app's root folder, and keep `assets/ascii-fuji.png` for the page background.

## What's in this folder

| File | What it is |
| --- | --- |
| `spec/developer_spec.md` | Full design spec (Markdown) |
| `spec/developer_spec.pdf` | Same spec as a PDF |
| `mockups/01_overview.png` | Overview page |
| `mockups/02_holdings.png` | Holdings page |
| `mockups/03_performance.png` | Performance page |
| `mockups/04_trade_log.png` | Trade log page |
| `mockups/05_next_rebalance_preview.png` | Next rebalance preview page |
| `mockups/06_components_and_states.png` | Refresh confirmation, badges, buttons, inputs, empty states, skipped-trade row, high-drift row |
| `assets/ascii-fuji.png` | Background image (keep the attribution line in its corner) |
| `assets/.streamlit/config.toml` | Streamlit dark theme with the spec's colors and font |

## Rules that matter most

- **Read-only.** No button anywhere places, executes or simulates an order.
- **Mode badge always visible.** It sits in the fixed bottom status bar on every page. BACKTEST, PAPER and LIVE each have their own style (see the spec).
- **Refresh data asks first.** Pressing it shows the planned API call count and waits for confirmation before any real pull.
- **Fixed series colors on every chart:** Portfolio `#9F9AFF`, BTC `#F7931A`, S&P 500 `#3B82F6`.
- **Where Streamlit can't match exactly,** section 8 of the spec says what counts as close enough.

## Notes on the mockups

- Pages 1 to 4 show BACKTEST and page 5 shows PAPER only to demonstrate two badge styles. The real app shows the one current mode on every page.
- In the mockups the bottom status bar sits at the end of the page. In the app it is fixed to the bottom of the window.
- The page-title cursor bar pulses in the app (CSS only). The PNGs show it still.
- Some mockup numbers are placeholders. Section 9 of the spec lists which numbers are real and which to replace with live data.

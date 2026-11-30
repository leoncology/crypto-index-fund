# Data Sources

## Needed fields (per coin, daily)
- Close price (USD), circulating supply, market cap, daily USD volume
- First trading date (for seasoning)
- Category flags (stablecoin, wrapped, staked)

## Sources
| Need | Source | Status |
|---|---|---|
| Market data, history | Blockworks API | Have key. Free, 2,500 requests/month. Depth and fields UNTESTED. Test first. |
| On-chain / backup history | Allium | Have access. Coverage UNTESTED. |
| Execution, product list, min order size, first candle date | Coinbase API | Live data. Verify endpoints when built. |
| S&P 500 benchmark | FRED series SP500 via `requests` CSV download, or a manual CSV | UNTESTED. Index level, not total return. |
| Fallback history | CoinGecko free Demo | About 1 year of history only. Cannot support a multi-year backtest. Paid long-history tier exceeds budget. |

## Coverage test (do this before any strategy code)
Run on Blockworks, then on Allium. Pass means:
- Daily market cap, volume, and circulating supply available for BTC and 9 other large coins
- Earliest date returned for each (this sets the backtest start)
- Request count used per run is known
- A pull of 100 coins fits inside the monthly request budget

The result decides the backtest start date. Do not assume 2020 or 2022 until tested.

## Rules
- CSV files only. Cache every API pull to disk so nothing is downloaded twice.
- Raw data stays untouched. Cleaned data goes in a separate folder.
- Blockworks gives 2,500 requests a month. Every test run counts. Use DRY_RUN and the call cap (see `03_engineering_architecture.md`).
- Point-in-time only: the universe on a date uses only data known on that date.
- Historical top-100 lists are probably not provided directly. They may have to be rebuilt from daily market caps across a broad coin set. Confirm data supports this.
- First trading date: use the first candle date from Coinbase or the data provider. Confirm which is available.
- Data must start 12 months before the backtest start (seasoning).
- Keys in `.env`: `BLOCKWORKS_API_KEY`, `ALLIUM_API_KEY`, Coinbase keys.

## Quality checks after every pull
- No missing days for held coins
- No zero or negative prices
- Market cap approximately equals price times circulating supply
- Flag extreme one-day moves for review

# Data Quality Report
Window: 2019-07-01 to 2026-10-31. Source: Blockworks daily, cached pull. Built by `data/quality_checks.py`.
## Overview
- Candidates: 400 (today's top 400 by rank, plus LUNC, FTT if missing).
- Price and supply pulled for 145 coins (not stablecoin, not wrapped, with a Coinbase USD pair).
- `marketcap_daily.csv`: 468,492 rows, 400 assets.
- `prices_daily.csv`: 236,060 rows, 145 assets.
- `supply_daily.csv`: 229,933 rows, 145 assets.
- Candidates with no market-cap data at all: 0.

## Market-cap coverage on key dates
The 2020-07-01 backtest start needs broad coverage from 2019-07 (12 months of seasoning).

- 2019-07-01: 50 coins have a positive market cap.
- 2020-06-30: 65 coins have a positive market cap.

First market-cap date by year (number of coins): 2019: 59, 2020: 34, 2021: 27, 2022: 22, 2023: 32, 2024: 58, 2025: 108, 2026: 60.
Coins whose data starts after 2019-07-01 mostly launched later, but this can't be told apart from late coverage by the data source.

## 1. Missing days
- market cap: 400 assets, 145 with gaps, 29880 missing asset-days in total.
- market cap, price-pull coins only: 145 assets, 20 with gaps, 1522 missing asset-days in total.
- price: 145 assets, 15 with gaps, 1066 missing asset-days in total.

Worst price gaps:

| symbol | asset_id | min | max | missing |
|---|---|---|---|---|
| S | e7295c9e-0687-4e3a-a186-64fe28182c76 | 2023-07-20 | 2026-10-31 | 523 |
| AERO | 5edb183a-d74c-4a51-acc6-31f62a1ba265 | 2026-02-19 | 2026-10-31 | 232 |
| geod | fd51d0bc-4711-4e49-af0c-1265e856ec43 | 2022-09-07 | 2026-10-31 | 173 |
| prime | 039f6bed-c7b2-47fe-ae48-6bf7b6493fef | 2026-01-27 | 2026-10-31 | 69 |
| SHIB | 8c4f84a7-6484-4074-8c17-fe363a243e7f | 2020-07-31 | 2026-10-31 | 52 |
| FIL | 75526795-8e92-4513-907a-81cc1c77a278 | 2019-07-18 | 2026-10-31 | 3 |
| RENDER | 1e389c02-0a09-4b57-9c50-3a74bca12e4f | 2020-06-18 | 2026-10-31 | 3 |
| APT | d056cfae-d8fc-40c6-b84f-395d640203df | 2022-01-11 | 2026-10-31 | 2 |
| COW | d57d3f3b-8dbc-4a32-a1fc-7e85d5c4c7ec | 2022-03-28 | 2026-10-31 | 2 |
| WLFI | 173cbd8f-44d3-4b25-a12e-0379af5e9ce5 | 2025-06-18 | 2026-10-31 | 2 |
| MSOL | 3d4f4f45-1cc9-46c8-a4d5-e05d20fac3fd | 2021-08-06 | 2026-10-31 | 1 |
| GMT | 713e760e-6dab-4e22-b0a3-2c1ed2caa5d0 | 2021-05-15 | 2026-10-31 | 1 |
| lseth | d0114774-e7fa-47ea-b129-a569593f3fdc | 2023-03-07 | 2026-10-31 | 1 |
| LPT | 80e0afa8-d453-48c9-b6aa-e3a00e3feff1 | 2019-07-01 | 2026-10-31 | 1 |
| jitosol | b322510b-6e8a-4129-afad-a602b6d3c51c | 2022-10-31 | 2026-10-31 | 1 |

- supply: 145 assets, 101 with gaps, 1738 missing asset-days in total.

## 2. Zero, negative or missing prices
- Rows with a zero, negative or missing price: 0 across 0 assets.

_none_

- Market-cap rows that are zero or negative: 19,866 across 110 assets; of these, 2,630 rows across 32 price-pull coins.

Most zero market caps (all candidates):

| symbol | name | zero_days |
|---|---|---|
| WBNB | Wrapped BNB | 1398 |
| WAVAX | Wrapped AVAX | 1182 |
| ADA | Binance-Peg Cardano | 1168 |
| XRP | Binance-Peg XRP | 1168 |
| DOGE | Binance-Peg Dogecoin | 1141 |
| WNEAR | Wrapped Near | 1047 |
| wstETH | Wrapped stETH | 1003 |
| SOL | Wrapped Solana | 950 |
| jitosol | Jito Staked SOL | 629 |
| metal | Metal Blockchain | 593 |
| GMT | GoMining Token | 589 |
| BDX | Beldex | 543 |
| SHX | Stronghold | 531 |
| GRAM | Gram | 433 |
| TRX | Wrapped Tron | 417 |

## 3. Market cap vs price x circulating supply
- Asset-days compared: 225,714. Outside +/-5%: 19 (0.0%).
- Coins with more than 10% of days off: 0 of 145.

Coins with any day off:

| symbol | days | median_ratio | pct_days_off |
|---|---|---|---|
| AKT | 2055 | 1 | 0.9246 |

## 4. Extreme one-day moves (|close change| > 50%)
- Flagged moves: 330 across 91 coins. These need review, not automatic removal: crashes like LUNC are real.

| symbol | date | close | move_pct |
|---|---|---|---|
| APT | 2022-10-19 | 7.303 | 1.046e+05 |
| TAO | 2023-03-03 | 100.6 | 1.046e+05 |
| POL | 2023-10-25 | 0.633 | 7734 |
| PEPE | 2023-04-15 | 7.513e-09 | 3921 |
| SHIB | 2021-01-30 | 5.176e-09 | 3519 |
| TRUMP | 2025-01-18 | 28.51 | 719.2 |
| FIL | 2019-10-02 | 3.125 | 677.4 |
| WIF | 2023-12-08 | 0.0008739 | 658.9 |
| SHIB | 2021-01-31 | 3.175e-08 | 513.3 |
| SHIB | 2021-05-08 | 1.572e-05 | 457.5 |
| DOGE | 2021-01-28 | 0.03623 | 386.6 |
| SPX | 2023-08-18 | 0.001154 | 324.5 |
| S | 2024-12-23 | 0.9994 | 288.8 |
| SHIB | 2021-03-14 | 7.4e-08 | 236.9 |
| BONK | 2022-12-28 | 7.509e-08 | 235.5 |
| JASMY | 2021-07-13 | 0.04007 | 233.7 |
| fartcoin | 2024-10-19 | 0.0116 | 221.6 |
| PEPE | 2023-04-17 | 6.556e-08 | 215.8 |
| YFI | 2020-07-19 | 1096 | 201.1 |
| NMR | 2020-08-12 | 55.54 | 193.2 |

## Known biases and gaps
- **Survivorship:** candidates are today's top 400 plus LUNC and FTT. Coins that were big in 2019-2022 and later died or fell out of the top 400 are missing, which flatters the backtest.
- **Coinbase pairs:** only today's Coinbase products are known, so coins that had a Coinbase pair in the past but were delisted are missing from the price pull.
- **Ticker matching:** Blockworks assets are matched to Coinbase by ticker; only the best-ranked asset per ticker gets the match.

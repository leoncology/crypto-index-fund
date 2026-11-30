# Coverage Report (2026-11-10)

| Field | Coinbase | Blockworks | Allium |
|---|---|---|---|
| Close price | yes | yes | unknown |
| Daily volume | yes (coin units, unverified) | yes (USD) | unknown |
| Market cap | no (today only) | yes (circulating + FDV) | unknown |
| Circulating supply | no | yes | unknown |
| First trading date | yes (first candle) | partial (first data point) | unknown |

Allium was skipped (no API key).

## Earliest usable date
- **Coinbase:** BTC 2015-07-20. Most altcoins start 2021. XRP is wrong (stops at its 2021-23 suspension).
- **Blockworks:** market cap broadly from 2019-06-22. ADA and LUNC start there although ADA prices go back to 2017.

Crashed coins (LUNC, FTT) are kept. Coins that stopped trading entirely are untested.

## Requests used
Coinbase 87 (public, free). Blockworks 7 (2 rejected with 401, 1 ping, 4 data). Allium 0.

## Recommended backtest start
**2020-07-01, provisional.** Data starts 2019-07 for 12 months of seasoning. Only 10 coins were tested, so confirm broad market-cap coverage on the first full pull.

## Notes
- Blockworks API is `/query/...` on `docs.blockworks.com`, header `X-Blockworks-API-Key`. The old `/v1` spec returned 401.
- **Decision B:** keep only coins that were ever in the top 30 after screens. This departs from `01_strategy_scoring_model.md`, which ranks all N eligible coins. It may miss high-turnover mid-caps.
- Coinbase only lists current products, so whether a delisted coin had a Coinbase pair back then is still unknown.

## Open decisions answered
- **#1:** provisionally 2020-07-01.
- **#2:** answered.
- **#3:** not answered (no Allium key).
- **#8:** not tested.
- **#9:** rebuilding monthly rankings from daily market caps is supported.

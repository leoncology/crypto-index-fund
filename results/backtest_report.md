# Backtest report (baseline)
Period 2020-07-01 to 2025-10-31 (the holdout from 2025-11-01 is untouched). $100 start, monthly rebalance on the 1st, decision on the prior-day close, trades at the close of the 1st. Base costs: taker 0.90% plus slippage 0.10% (market-cap rank <= 10) or 0.30%, on traded notional only; trades under $2 or the venue minimum skipped. Universe: screens 1-6 with a $10,000,000 volume floor, staked tokens MSOL, cbeth, jitosol, lseth excluded, top 30.
## Warnings first
- **Survivorship bias (large, flatters results):** the coin list is today's top 400 by market cap (plus LUNC and FTT), and only coins with a Coinbase USD pair TODAY can enter. Coins that were big in 2020-22 and later died or were delisted are missing.
- **2020-21 numbers are the least reliable:** the universe had only 12-13 coins in 2020-07 to 2020-12 and stayed under 30 every month until 2021-10. With 10 holdings out of 13, the strategy was close to 'hold almost everything that survived'.
- **S&P 500 is the price index, not total return** (dividends of roughly 1.5% a year are left out), so that line is slightly too low.
- **Costs are placeholders** (fee tier and slippage unverified). See the sensitivity table.
- **Stablecoin, wrapped and staked flags are today's values** applied to the past.
- **Lookahead:** decisions use only data up to the prior-day close (the engine checks this).

## Full period
| line | total_return | cagr | ann_volatility | sharpe | sortino | max_drawdown | recovery_days | pct_months_beating_btc | beta_btc | beta_sp500 | avg_monthly_turnover |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Strategy | 145.0% | 18.3% | 84.7% | 0.63 | 0.89 | -93.0% | n/a | 35.9% | 1.16 | 1.81 | 19.9% |
| BTC buy-and-hold | 1074.7% | 58.6% | 58.9% | 1.08 | 1.62 | -76.7% | 469 | 0.0% | 1.00 | 1.22 | n/a |
| Equal-weight top 10 | 220.9% | 24.4% | 79.6% | 0.68 | 0.96 | -85.3% | n/a | 40.6% | 1.12 | 1.71 | n/a |
| S&P 500 (price index) | 120.6% | 16.0% | 17.1% | 0.96 | 1.38 | -25.4% | 464 | 43.8% | 0.10 | 1.00 | n/a |

Recovery days = days from the worst point back to the old peak; n/a = not recovered by the end. Turnover = average one-way monthly turnover, first (all-cash) month left out.

## Sub-period 2020-21
| line | total_return | cagr | ann_volatility | sharpe | sortino | max_drawdown | recovery_days | pct_months_beating_btc | beta_btc | beta_sp500 | avg_monthly_turnover |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Strategy | 386.5% | 186.3% | 104.2% | 1.54 | 2.24 | -68.6% | n/a | 38.9% | 1.08 | 1.68 | 21.9% |
| BTC buy-and-hold | 395.2% | 189.7% | 73.3% | 1.82 | 2.80 | -53.1% | 91 | 0.0% | 1.00 | 1.23 | n/a |
| Equal-weight top 10 | 443.1% | 208.0% | 98.1% | 1.65 | 2.38 | -65.2% | n/a | 44.4% | 1.04 | 1.70 | n/a |
| S&P 500 (price index) | 53.7% | 33.1% | 14.3% | 2.06 | 3.01 | -9.6% | 51 | 44.4% | 0.05 | 1.00 | n/a |

## Sub-period 2022
| line | total_return | cagr | ann_volatility | sharpe | sortino | max_drawdown | recovery_days | pct_months_beating_btc | beta_btc | beta_sp500 | avg_monthly_turnover |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Strategy | -80.1% | -80.1% | 88.7% | -1.36 | -1.76 | -81.0% | n/a | 33.3% | 1.20 | 2.00 | 24.1% |
| BTC buy-and-hold | -64.2% | -64.2% | 64.1% | -1.28 | -1.68 | -67.0% | n/a | 0.0% | 1.00 | 1.49 | n/a |
| Equal-weight top 10 | -76.6% | -76.6% | 83.4% | -1.31 | -1.69 | -77.8% | n/a | 50.0% | 1.16 | 1.89 | n/a |
| S&P 500 (price index) | -19.4% | -19.5% | 24.2% | -0.78 | -1.07 | -25.4% | n/a | 58.3% | 0.21 | 1.00 | n/a |

## Sub-period 2023 to Oct 2025
| line | total_return | cagr | ann_volatility | sharpe | sortino | max_drawdown | recovery_days | pct_months_beating_btc | beta_btc | beta_sp500 | avg_monthly_turnover |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Strategy | 153.6% | 38.8% | 70.4% | 0.82 | 1.19 | -62.7% | n/a | 35.3% | 1.23 | 1.67 | 17.4% |
| BTC buy-and-hold | 562.5% | 94.8% | 46.9% | 1.65 | 2.67 | -28.2% | 40 | 0.0% | 1.00 | 0.95 | n/a |
| Equal-weight top 10 | 152.9% | 38.7% | 66.0% | 0.83 | 1.21 | -60.0% | n/a | 35.3% | 1.18 | 1.53 | n/a |
| S&P 500 (price index) | 78.2% | 22.6% | 15.2% | 1.42 | 2.12 | -18.9% | 80 | 38.2% | 0.09 | 1.00 | n/a |

![Value of $100](chart_value.png)

![Drawdown](chart_drawdown.png)

## Trading
- Executed trades: 575; skipped: 115 (under $2: 115). Fees paid: $73.55.

## Cost sensitivity
| case | final_value | cagr | sharpe | max_drawdown | fees_paid | eqw_final_value | eqw_cagr |
|---|---|---|---|---|---|---|---|
| Base: taker 0.90%, 1x slippage | 245.05 | 18.3% | 0.63 | -93.0% | 73.55 | 320.86 | 24.4% |
| Maker 0.50%, 1x slippage | 271.33 | 20.6% | 0.65 | -92.7% | 42.98 | 340.24 | 25.8% |
| Taker 0.90%, fees and slippage x2 | 188.22 | 12.6% | 0.57 | -93.7% | 128.05 | 272.46 | 20.6% |

eqw = the equal-weight top 10 benchmark under the same costs. BTC buy-and-hold ends at $1174.68 (base costs).

Edge check (strategy CAGR minus each benchmark's CAGR, same costs): Base: taker 0.90%, 1x slippage: vs equal-weight -6.1%; Maker 0.50%, 1x slippage: vs equal-weight -5.2%; Taker 0.90%, fees and slippage x2: vs equal-weight -8.1%. Versus BTC at base costs: -40.3%.

## Does it depend on 1 or 2 coins?
Total profit $145.05. Per-coin profit = market P&L while held (units x price change between rebalances) minus that coin's fees and slippage; the coins add up exactly to the total. Top 10 contributors:

| coin | profit_usd | market_pnl_usd | fees_usd | slippage_usd | rebalances_held |
|---|---|---|---|---|---|
| XRP | 165.60 | 173.45 | 7.07 | 0.79 | 55 |
| ETC | 129.33 | 135.49 | 4.61 | 1.54 | 30 |
| ETH | 125.48 | 130.39 | 4.42 | 0.49 | 55 |
| SOL | 58.46 | 63.21 | 4.22 | 0.53 | 49 |
| BTC | 38.71 | 41.72 | 2.71 | 0.30 | 39 |
| DASH | 26.34 | 28.71 | 1.78 | 0.59 | 15 |
| SUI | 18.41 | 19.77 | 1.02 | 0.34 | 13 |
| CHZ | 15.19 | 16.94 | 1.31 | 0.44 | 5 |
| APT | 9.85 | 10.47 | 0.47 | 0.16 | 1 |
| LINK | 5.77 | 13.78 | 6.10 | 1.92 | 61 |

Bottom 5:

| coin | profit_usd |
|---|---|
| AVAX | -34.60 |
| DOGE | -35.90 |
| PEPE | -48.06 |
| ATOM | -74.03 |
| SHIB | -163.99 |

Two ways to take the top coins out:
- *Set aside*: final value = $100 + total profit - those coins' profit. Simple subtraction; ignores that the money would have sat in other coins.
- *Removed and rerun*: the engine is rerun with those coins never in the universe (the 31st coin is not promoted, so some months score 28-29 coins).

The set-aside figure can even go below $0: dollar profits earned late, on a bigger portfolio, are larger than the money that earned them at the start. The rerun is the fairer test.

| removed | set_aside_final_value | rerun_final_value | rerun_cagr | rerun_sharpe | rerun_max_drawdown |
|---|---|---|---|---|---|
| XRP | 79.45 | 254.20 | 19.1% | 0.64 | -92.2% |
| XRP, ETC | -49.88 | 231.29 | 17.0% | 0.62 | -92.5% |

## Assumptions
Engine assumptions A1-A13 are listed at the top of `backtest/run_backtest.py`; metric definitions at the top of `backtest/metrics.py`. Main points: daily values at the UTC close; S&P weekends and holidays forward-filled; risk-free rate 0%; crypto annualized with 365 days, S&P alone with 252; beta to the S&P uses S&P trading days only; a coin worth under $2 that leaves the universe cannot be sold and stays held; buys are scaled down together so fees fit the cash; the equal-weight benchmark pays the same costs and follows the same $2 rule.

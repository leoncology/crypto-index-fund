# Execution and Risk

## Venue
Coinbase Advanced only, USD pairs. (Alpaca and Phantom dropped: Alpaca's coin list is too short and has a $10 minimum order; Phantom has no trading API.)

## Fees (verify in the Coinbase order preview)
Entry tier: maker 0.50%, taker 0.90%. Use post-only limit orders to get the maker rate. At $100, drag is roughly 1% to 5% a year depending on turnover. Minimums are per product: read `quote_min_size` from the API.

## Execution plan
1. Coverage test, then backtest.
2. Paper trade a few months (log intended trades, place no orders).
3. Live with $100, manual approval of every trade list.
4. Automate only after several clean cycles.

## API safety checklist (manual, not code)
- Keys in `.env`, never in code or chat.
- Trade-only permission. Withdrawals disabled.
- Separate keys for paper and live.
- Limit orders where possible. Skip trades under $2 or under the venue minimum.
- Log every order and fill.

## Risk
- Max 20% in any coin.
- Review at -30% drawdown: pause and decide manually. Do not auto-sell.
- Exchange risk: keep only what you can afford to lose on the venue ($100 is the whole fund).
- Decide in advance what happens if a held coin is delisted mid-month: sell at next rebalance unless Coinbase forces earlier.

## Tax and records
Every rebalance sale is a taxable event. Log date, quantity, cost basis, proceeds. Confirm treatment with a tax professional.

## Not financial or legal advice.

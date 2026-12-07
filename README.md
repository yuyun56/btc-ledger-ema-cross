# btc-ledger-ema-cross

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/yuyun56/btc-ledger-ema-cross/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/yuyun56/btc-ledger-ema-cross/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

**A BTC Ledger bot that follows EMA crossovers and minds the drawdown.** One
program, `main.py`, reads 15-minute candles of ETH, SOL and RAY quoted in BTC
from stdin, one JSON line at a time, and answers each with one decision line:
a hold, or a buy or sell of a percent of total holdings. It starts with 1 BTC
of paper money; every trade fills at the asset's next candle open and pays a
0.3% fee.

## How it decides

Per asset, two exponential moving averages of the close - fast (span 12
candles) and slow (span 24) - kept as plain integers in pBTC, so every
comparison is exact and every run answers the same:

- fast crosses **above** slow, clearing a 0.25% hysteresis band: **buy 60%**
  of total holdings
- fast crosses **below** slow: **sell everything**
- close falls **5% under the fill price**: **sell everything**, averages or not
- nothing at all until an asset has shown a full slow span of candles, and no
  new position in the window's last few candles

The score is final BTC × (1 − worst drawdown), so the bot is built to be out
of the way when an asset falls and in size when one rises. The full reasoning,
with practice-window numbers against the house momentum baseline, is in
[STRATEGY.md](STRATEGY.md).

## Run it

```
python3 main.py < candles.ndjson > decisions.ndjson
```

Python 3, standard library only. One line out per line in, flushed as it goes;
a line it cannot read is answered with a hold.

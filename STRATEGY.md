# Strategy: EMA crossover, sized for the drawdown multiplier

The score is the BTC the bot finishes with, multiplied by one minus its worst drawdown.
That formula shapes everything below: a strategy that ends 6% up after dipping 20% scores
worse than one that ends 4% up and never dips more than 3%. So this bot's first job is to
not be holding when an asset falls; its second job is to be holding, in size, while one
rises.

## The signal

For each of ETH, SOL and RAY, independently, the bot keeps two exponential moving averages
of the 15-minute close, both as plain integers in pBTC:

- **fast**: span 12 candles (3 hours)
- **slow**: span 24 candles (6 hours)

updated as `ema += (close - ema) * 2 // (span + 1)`. Integer averages make every comparison
exact: the two graded runs of the bot see the same numbers and answer the same, to the unit.

- **Golden cross** - the fast average was at or below the slow average (within the band)
  and is now above it by more than the band: **buy 60% of total holdings** in that asset.
- **Death cross** - the mirror image: **sell 100%** of that asset.
- The **band** is 0.25%: a cross must clear it on both sides, so averages that merely touch
  in choppy, sideways candles do not trigger a trade. Every fill pays 0.3%, so a trade that
  does not mark a real trend change is a small, certain loss.
- **Stop-loss**: a held position whose close falls to 5% under the open it filled at is
  sold in full, whatever the averages say. A death cross can lag a fast drop; the stop
  cannot.

## The discipline around the signal

- **Warm-up.** No decision is taken until an asset has shown 24 candles, a full slow span,
  so the averages mean something before money follows them.
- **One position per asset, all-or-nothing exits.** The bot is either flat or long an
  asset; it never averages down, never pyramids, and never holds two views on the same
  asset. Buys are 60% of total holdings at the moment of the decision, so the three assets
  together can be fully invested but the first cross never takes the whole balance: cash
  is what keeps the drawdown shallow when a cross turns out wrong.
- **Late-window guard.** No new position is opened after an asset's 280th candle (of 288):
  a fill there would be sold back at the window's end almost immediately, paying the fee
  for a few candles of exposure.
- **Fills are tracked, not assumed.** An order decided on a candle fills at the next
  candle's open only when that candle is exactly one step later; the bot settles its
  pending order on the asset's next line by that rule, so its picture of what it holds
  matches the ledger's, including the case where the asset had no next candle and the
  order never filled.

## Why not the alternatives

- **Holding** keeps the starting 1 BTC exactly, but an entry with no filled trade ranks
  below every entry that traded and takes no prize.
- **One-candle momentum** (the house baseline's shape: buy any up candle, sell any down
  candle) trades hundreds of times in a window; at 0.3% a fill, the fees and the whipsaw
  dominate. On the practice window it finishes near 0.79 BTC with a 21% worst drawdown.
- **Buy and hold** wins a rising window outright, but it wears the whole of any fall: the
  drawdown multiplier is applied to its worst dip, with no exit at all. The crossover's
  reason to exist is the other windows - the falling and the sideways ones - where it
  spends most of its time in BTC.

## Practice window (2026-12-01 to 2026-12-04, the kit's dev dataset)

Replayed through a local ledger built to the competition's stated rules (integer amounts,
next-open fills, 0.3% fee, closing sale at the end):

- this bot: final 1.0239 BTC, worst drawdown 3.05%, score **992,611,776,232** pBTC, 5 trades
- house momentum baseline, same replay: final 0.7880 BTC, drawdown 21.20%, score
  620,892,344,722 pBTC, 440 trades

The same parameters were also replayed on the practice window time-reversed and on
shuffled candles as rough falling and sideways regimes; in both the bot lost far less than
buy-and-hold and the momentum baseline, which is the behaviour the parameters were chosen
for. They are round, robust numbers - spans of 3 and 6 hours, a 60% size, a quarter-percent
band, a 5% stop - not the peak of a fit to the practice window.

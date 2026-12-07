# BTC Ledger bot: an EMA-crossover trend follower for ETH, SOL and RAY quoted in BTC.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON candle per line on stdin (15-minute
# steps, prices as integer strings in pBTC, 10^-12 BTC, per whole unit), answered by exactly
# one decision line on stdout before the next line is sent:
#   {"action":"hold"}  |  {"action":"buy","pct":N}  |  {"action":"sell","pct":N}
# with N a whole number from 20 to 100, a percent of total holdings. A trade fills at the
# asset's next candle open and pays a 0.3% fee. The bot starts with 1 BTC of paper money and
# is scored on the BTC it finishes with, discounted by its worst drawdown.
#
# The strategy, in one paragraph (STRATEGY.md carries the full note): per asset, keep two
# exponential moving averages of the close - a fast one (span 12 candles, 3 hours) and a slow
# one (span 24, 6 hours) - as plain integers in pBTC, so every comparison is exact and every
# run answers the same. Buy 60% of holdings when the fast average crosses above the slow one
# by more than a small hysteresis band; sell everything when it crosses back below the band;
# sell everything, whatever the averages say, when the close falls 5% under the price the
# position filled at. Do nothing until an asset has shown a full slow span of candles, and
# open no new position in the window's last few candles, where a fill would be sold again
# almost at once.
#
# Positions are tracked per asset with the fill rule the harness states: an order decided on
# a candle fills at the next candle's open, so when the asset's next line closes exactly one
# step later the order filled; a later line means the asset had no candle at the next step
# and the order did not fill.
#
# Python 3, standard library only. Lines are read until end of input, each answered and
# flushed before the next is read; a line that cannot be read is answered with a hold, so the
# bot stays in lockstep whatever comes.

import json
import sys

STEP_MS = 15 * 60_000

# The strategy's fixed parameters (see STRATEGY.md for why these).
FAST_SPAN = 12         # fast EMA span, in candles (3 hours)
SLOW_SPAN = 24         # slow EMA span, in candles (6 hours)
BUY_PCT = 60           # percent of total holdings a golden cross buys
SELL_PCT = 100         # a death cross or a stop closes the whole position
BAND_BPS = 25          # crossover hysteresis band, in hundredths of a percent
STOP_PCT = 5           # stop-loss: this far under the fill price, in percent
LAST_BUY_CANDLE = 280  # of the window's 288 candles per asset: no new positions after this

HOLD = {"action": "hold"}


class Position:
    """One asset's tracked state: the two averages now and one candle ago (the cross is a
    change of their order), whether a position is held, the order waiting to fill, and the
    open the held position filled at."""

    __slots__ = ("seen", "fast", "slow", "was_fast", "was_slow", "held", "pending", "entry")

    def __init__(self):
        self.seen = 0
        self.fast = None
        self.slow = None
        self.was_fast = None
        self.was_slow = None
        self.held = False
        self.pending = None  # None or (side, t of the candle the order was decided on)
        self.entry = None    # fill open of the held position, in pBTC


class Bot:
    """The strategy itself: decide() answers one candle of one asset."""

    def __init__(self):
        self.positions = {}

    def _position(self, asset):
        p = self.positions.get(asset)
        if p is None:
            p = self.positions[asset] = Position()
        return p

    def _settle_pending(self, p, t, open_):
        """Apply the fill rule to the order decided on this asset's previous candle."""
        if p.pending is None:
            return
        side, decided_t = p.pending
        if t == decided_t + STEP_MS:
            p.held = side == "buy"
            p.entry = open_ if side == "buy" else None
        p.pending = None

    def _update_averages(self, p, close):
        p.was_fast, p.was_slow = p.fast, p.slow
        if p.fast is None:
            p.fast = p.slow = close
            return
        # ema += (close - ema) * 2 / (span + 1), kept in integers: deterministic to the unit.
        p.fast += (close - p.fast) * 2 // (FAST_SPAN + 1)
        p.slow += (close - p.slow) * 2 // (SLOW_SPAN + 1)

    @staticmethod
    def _crossed(p):
        """(golden, death): did the fast average cross the slow one on this candle, clearing
        the hysteresis band on both sides of the cross? Compared in cross-multiplied
        integers, so the band is exact."""
        band = BAND_BPS
        golden = (
            p.was_fast * 10000 <= p.was_slow * (10000 + band)
            and p.fast * 10000 > p.slow * (10000 + band)
        )
        death = (
            p.was_fast * 10000 >= p.was_slow * (10000 - band)
            and p.fast * 10000 < p.slow * (10000 - band)
        )
        return golden, death

    def decide(self, asset, t, open_, high, low, close):
        p = self._position(asset)
        self._settle_pending(p, t, open_)
        self._update_averages(p, close)
        p.seen += 1
        if p.seen <= SLOW_SPAN or p.was_fast is None:
            return HOLD
        # A position 5% under water is closed whatever the averages say.
        if p.held and p.entry is not None and close * 100 <= p.entry * (100 - STOP_PCT):
            p.pending = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        golden, death = self._crossed(p)
        if golden and not p.held and p.seen <= LAST_BUY_CANDLE:
            p.pending = ("buy", t)
            return {"action": "buy", "pct": BUY_PCT}
        if death and p.held:
            p.pending = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        return HOLD


def parse_line(line):
    """A candle line as (asset, t, open, high, low, close) with integer prices, or None when
    the line is not a well-formed candle (never sent by the harness, but answered with a
    hold so the bot stays in lockstep)."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    prices = []
    for key in ("open", "high", "low", "close"):
        v = c.get(key)
        if not (isinstance(v, str) and v.isascii() and v.isdigit()) or len(v) > 20:
            return None
        prices.append(int(v))
    return asset, t, prices[0], prices[1], prices[2], prices[3]


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too, with a hold) with
    one decision line on stdout, flushed at once, until end of input."""
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        parsed = parse_line(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
        decision = HOLD if parsed is None else bot.decide(*parsed)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()

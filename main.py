# btc-ledger-bot: a deterministic trend-following bot for make.fun's
# "BTC Ledger: Trade 14 Assets, Keep the Most BTC" (btc-ledger/v1).
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line per 15 minutes per
# asset (ETH, SOL, RAY, quoted in BTC, prices as decimal integer strings in
# pBTC per whole unit), one JSON decision back per line, then exit at EOF.
#   in:  {"asset":"ETH","t":<close ms>,"open":"…","high":"…","low":"…","close":"…","volume":"0"}
#   out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N a whole number 20..100.
#
# Strategy (see STRATEGY.md for the full write-up and the practice numbers):
# per asset, ride the trend and cut the drawdown. An asset is bought only
# while its close sits more than 1% above its 16-candle (4-hour) moving
# average, in slices of 33% of total holdings, so the book can hold all three
# assets at once but never goes all-in on one signal. A holding is sold in
# full when its close falls more than 2% below that average. On top, a
# portfolio guard sells everything when estimated total holdings fall more
# than 4% below their running peak, because the score is final BTC times
# (1 - worst drawdown): a deep drawdown costs more than the upside it chases.
# Every comparison is exact integer arithmetic on the pBTC strings; there is
# no float, no randomness, no network, no clock, so two runs decide alike.
#
# What the bot tracks, mirroring the replay engine's rules so its own view of
# the book stays exact:
#   - A buy or sell decided on an asset's line fills at the open of that
#     asset's next candle, so when the asset's next line arrives the pending
#     order is applied first, using this line's open, before any decision.
#   - A buy spends floor(E * pct / 100) of total holdings E (BTC balance plus
#     positions at latest closes, no fee) and is refused when the spend tops
#     the BTC balance less the spends of buys still waiting to fill; a sell of
#     100% always closes the whole position. The bot never issues an order it
#     expects the engine to refuse.
#
# Python 3.13 standard library only. Reads lines until EOF, then exits.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
START_PBTC = PBTC

FAST_N = 16            # moving-average window, in 15-minute candles (4 hours)
ENTER_BP = 100         # buy only while close > SMA * (1 + 1%)
EXIT_BP = 200          # sell in full when close < SMA * (1 - 2%)
BUY_PCT = 33           # each entry buys 33% of total holdings
GUARD_BP = 400         # sell everything when holdings fall 4% below their peak
GUARD_COOLDOWN = 32    # after a guard sale, no new buys for 32 steps (8 hours):
                       # a crash that trips the guard is not a dip to buy at once

HOLD = {"action": "hold"}


class AssetState:
    """One asset's view: its close history, whether the book holds it, and the
    order decided on its last line that has not filled yet."""

    __slots__ = ("closes", "qty", "pending", "pending_step")

    def __init__(self):
        self.closes = []        # closes, oldest first, as ints (pBTC per unit)
        self.qty = 0            # units held, in 10^-12 units
        self.pending = None     # None, or ("buy", spend_pbtc) / ("sell", qty)
        self.pending_step = -1  # step index the pending order was decided on


class Bot:
    def __init__(self):
        self.btc = START_PBTC   # BTC balance, pBTC
        self.assets = {}        # asset -> AssetState
        self.latest = {}        # asset -> latest close (pBTC per unit)
        self.step = -1          # step index of the line being answered
        self.last_t = None      # close time of the previous line
        self.peak_e = START_PBTC  # running peak of estimated total holdings
        self.guard_step = -10 ** 9  # step of the last guard-triggered sale

    # -- bookkeeping -----------------------------------------------------

    def equity(self):
        """Estimated total holdings E: BTC balance plus positions at latest
        closes, no fee. A pending buy's BTC is still BTC until it fills, and
        a position whose buy has not filled yet is not counted twice."""
        e = self.btc
        for asset, st in self.assets.items():
            if st.qty > 0:
                e += (st.qty * self.latest[asset]) // PBTC
        return e

    def pending_buy_spend(self):
        return sum(st.pending[1] for st in self.assets.values()
                   if st.pending is not None and st.pending[0] == "buy")

    def apply_pending(self, asset, open_price):
        """Apply the order decided on this asset's previous line, which fills
        at this candle's open when this is the very next step. A gap (the
        asset had no candle at the next step) means the order was rejected."""
        st = self.assets[asset]
        if st.pending is None:
            return
        side, amount = st.pending
        st.pending = None
        if self.step != st.pending_step + 1:
            return  # no_candle: rejected, nothing changed
        if side == "buy":
            qty = ((amount * 9970 // 10_000) * PBTC) // open_price
            if qty == 0:
                return  # zero_qty: rejected, takes no BTC
            self.btc -= amount
            st.qty += qty
        else:
            gross = (amount * open_price) // PBTC
            self.btc += gross * 9970 // 10_000
            st.qty -= amount

    # -- the decision ----------------------------------------------------

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset = c.get("asset")
        t = c.get("t")
        open_ = c.get("open")
        close = c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        # A U64 has at most 20 digits; longer strings compare nonsense.
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        if o <= 0 or k <= 0:
            return HOLD

        if self.last_t is None or t > self.last_t:
            self.step += 1
        self.last_t = t
        st = self.assets.setdefault(asset, AssetState())
        self.latest[asset] = k
        self.apply_pending(asset, o)
        st.closes.append(k)

        e = self.equity()
        if e > self.peak_e:
            self.peak_e = e

        # Portfolio guard: holdings more than 4% below their running peak.
        # Sell this asset in full; the other assets' lines follow in this
        # same step and sell theirs too.
        if e * 10_000 < self.peak_e * (10_000 - GUARD_BP):
            if st.qty > 0 and st.pending is None:
                self.guard_step = self.step
                st.pending = ("sell", st.qty)
                st.pending_step = self.step
                return {"action": "sell", "pct": 100}
            return HOLD

        if len(st.closes) < FAST_N:
            return HOLD
        sma = sum(st.closes[-FAST_N:]) // FAST_N

        if st.qty == 0 and st.pending is None:
            # Not holding: enter only on a confirmed uptrend, and never in
            # the 8 hours after a guard sale.
            if (self.step - self.guard_step >= GUARD_COOLDOWN
                    and k * 10_000 > sma * (10_000 + ENTER_BP)):
                spend = (e * BUY_PCT) // 100
                if spend <= self.btc - self.pending_buy_spend():
                    st.pending = ("buy", spend)
                    st.pending_step = self.step
                    return {"action": "buy", "pct": BUY_PCT}
            return HOLD

        if st.qty > 0 and st.pending is None:
            # Holding: exit in full when the trend breaks.
            if k * 10_000 < sma * (10_000 - EXIT_BP):
                st.pending = ("sell", st.qty)
                st.pending_step = self.step
                return {"action": "sell", "pct": 100}
            return HOLD

        return HOLD


def main():
    """Answer every line on stdin with one decision line on stdout, flushed
    at once, until end of input."""
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()

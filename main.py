"""BTC scalp race bot: anchor + shuttle on 1-minute cbBTC bars.

Strategy (long only, $1,000 paper, one position):
- Anchor: 88% of equity. Bought once the run starts (bar 10) and held through
  the window; it only exits on a catastrophic signal (EMA(8)-EMA(21) gap below
  -80 bps, or the close 8% under its peak since entry) and re-enters on the
  next EMA(8)/EMA(21) cross up. The anchor rides the market drift; it does
  not churn on 1-minute noise.
- Shuttle: the remaining 12% of equity, flipped by the fast EMA(2)/EMA(5)
  gap (long when the gap is positive, flat when negative), with at least 5
  bars between flips. The shuttle is what makes the 20 trades the guardrails
  ask for; each of its trades is small (about $120) so its fees stay low.
- Every rebalance moves the position toward its target weight and only
  trades when the delta is at least $100 (the minimum notional).

All indicators are seeded with the first close, so they are usable from the
first bars of the short 4-hour race window (there is no warm-up). The bot is
deterministic: float64 arithmetic on the bars alone, no clock, no randomness,
no network, no files outside the repository.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
MIN_NOTIONAL = 100_000_000  # $100 in micro-USDC
ANCHOR_BPS = 8800           # 88% of equity
SHUTTLE_BPS = 1200          # 12% of equity
START_BAR = 10              # anchor buys from this batch on
ESCAPE_GAP_BPS = -80.0      # EMA(8)-EMA(21) gap that exits the anchor
TRAILING_STOP = 0.08        # 8% under the peak close since anchor entry
SHUTTLE_COOLDOWN = 7        # bars between shuttle flips
MAX_SLIPPAGE_BPS = 100


class Ema:
    """An EMA seeded with the first close it sees (usable from bar 0)."""

    def __init__(self, span):
        self.alpha = 2.0 / (span + 1)
        self.value = None

    def push(self, close):
        if self.value is None:
            self.value = close
        else:
            self.value += self.alpha * (close - self.value)
        return self.value


class Bot:
    def __init__(self):
        self.fast8 = Ema(8)
        self.slow21 = Ema(21)
        self.shuttle_fast = Ema(2)
        self.shuttle_slow = Ema(5)
        self.prev_gap821 = None
        self.anchor_bps = 0
        self.shuttle_bps = 0
        self.peak = 0.0
        self.last_flip = -10 ** 9
        self.seen_t = None
        self.bought = False

    def on_batch(self, state, batch):
        bar = state.latest.get(SYMBOL)
        if bar is None or state.t == self.seen_t:
            return []
        self.seen_t = state.t
        close = int(bar["c"]) / 1e5
        f8 = self.fast8.push(close)
        s21 = self.slow21.push(close)
        sf = self.shuttle_fast.push(close)
        ss = self.shuttle_slow.push(close)
        gap821 = (f8 - s21) / close * 10000.0
        cross_up = self.prev_gap821 is not None and self.prev_gap821 <= 0.0 and gap821 > 0.0
        self.prev_gap821 = gap821

        held = state.positions.get(SYMBOL)
        qty = held.qty if held else 0
        eq = state.equity

        # Anchor exit: catastrophic trend break or trailing stop.
        if self.anchor_bps > 0 and qty > 0:
            if close > self.peak:
                self.peak = close
            if gap821 < ESCAPE_GAP_BPS or close <= self.peak * (1.0 - TRAILING_STOP):
                self.anchor_bps = 0
                self.shuttle_bps = 0
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]

        # Anchor entry: once from bar 10, then on a cross up after an exit.
        if self.anchor_bps == 0:
            if not self.bought and state.seq >= START_BAR:
                self.bought = True
                self.anchor_bps = ANCHOR_BPS
                self.peak = close
            elif self.bought and cross_up:
                self.anchor_bps = ANCHOR_BPS
                self.peak = close

        # Shuttle flips while anchored, with a cooldown between flips.
        if self.anchor_bps > 0 and state.seq - self.last_flip >= SHUTTLE_COOLDOWN:
            gap25 = (sf - ss) / close * 10000.0
            want_shuttle = SHUTTLE_BPS if gap25 > 0.0 else 0
            if want_shuttle != self.shuttle_bps:
                self.shuttle_bps = want_shuttle
                self.last_flip = state.seq

        target_bps = self.anchor_bps + self.shuttle_bps
        want = target_bps * eq // 10000
        have = state.value(SYMBOL, qty) if qty > 0 else 0
        delta = want - have
        if delta >= MIN_NOTIONAL:
            amount = min(delta, state.cash, state.weight_room(SYMBOL))
            if amount >= MIN_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": amount,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        if delta <= -MIN_NOTIONAL:
            if target_bps == 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            sell_qty = qty * (-delta) // have if have > 0 else 0
            if sell_qty > 0 and sell_qty < qty:
                if state.value(SYMBOL, sell_qty) >= MIN_NOTIONAL:
                    return [{"side": "sell", "symbol": SYMBOL, "qty": sell_qty,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        return []


makefun_bars.run(Bot().on_batch)

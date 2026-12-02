"""BTC 24h race bot: slow trend rider for cbBTC/USDC.

Idea, in one sentence: minute-level noise on this pool is ~7 bps while a
full round trip costs ~26 bps, so the bot only trades multi-hour trends --
it buys the whole stack when the trailing 4-hour return turns positive and
sits out (or exits) when it turns negative, with a hard stop and a
take-profit to cap the damage of a reversal.

Rules (all evaluated on 1-minute closes, fills happen at the next bar's
open, one bar of latency):
  * ENTER (flat, no cooldown active):
      - once 240 bars of history exist: trailing 240-minute return > +0.20%
      - before that (bars 60..239): trailing 60-minute return > +0.40%
        (catches a rally that starts right at the open of the window)
      - buys 100% of cash in a single order.
  * EXIT (long):
      - trailing 240-minute return < -0.20% (trend has reversed), or
      - close >= entry close x 1.03 (take profit), or
      - close <= entry close x 0.985 (hard stop).
      - sells the whole position in a single order.
  * COOLDOWN: no re-entry within 60 bars of an exit, so a whipsaw cannot
    make the bot buy back into the same slide it just stopped out of.
  * max_slippage_bps is 100 on every order: minute moves on this pool are
    far smaller, so this only guards against a freak gap, it never binds
    in normal trading.

Everything is a pure function of the closes seen so far plus the account
state the harness reports, so two runs on the same data produce the same
orders. No clock, no environment, no randomness, no network, standard
library only (plus the kit's own SDK shim vendored under vendor/).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (fractions, not bps) ---
TREND_BARS = 240          # lookback for the trend return
TREND_ENTER = 0.002       # +0.20% trailing 4h return to enter
TREND_EXIT = -0.002       # -0.20% trailing 4h return to exit
EARLY_BARS = 60           # lookback before 240 bars of history exist
EARLY_ENTER = 0.004       # +0.40% trailing 1h return to enter early
TAKE_PROFIT = 0.03        # +3.0% from entry close
STOP_LOSS = 0.015         # -1.5% from entry close
COOLDOWN_BARS = 60        # bars to wait after an exit before re-entering
MAX_SLIPPAGE_BPS = 100    # 1%: far above any 1-minute move seen on this pool


class Bot:
    def __init__(self):
        self.closes = []        # CBBTC closes, in the order the bars arrived
        self.last_bar_t = None  # t of the last bar appended (skip duplicates)
        self.entry_close = None  # close of the bar where the position appeared
        self.exit_bar = -10 ** 9  # closes-count at the last exit decision

    def on_batch(self, state, batch):
        if state.warming_up:
            return []

        close = state.close(SYMBOL)
        bar = state.latest.get(SYMBOL)
        t = bar["t"] if bar else None
        if close is not None and t != self.last_bar_t:
            self.closes.append(close)
            self.last_bar_t = t
        n = len(self.closes)
        if close is None or n == 0:
            return []

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        if qty > 0:
            # Long: latch the entry reference the first bar the position shows.
            if self.entry_close is None:
                self.entry_close = close
            if self._should_exit(close, n):
                self.exit_bar = n
                self.entry_close = None
                return [{
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            return []

        # Flat.
        self.entry_close = None
        if n - self.exit_bar < COOLDOWN_BARS:
            return []
        if self._should_enter(n):
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": state.cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []

    def _ret(self, bars, n):
        """Simple return of the latest close vs the close `bars` minutes ago."""
        if n <= bars:
            return None
        return self.closes[-1] / self.closes[-1 - bars] - 1.0

    def _should_enter(self, n):
        if n > TREND_BARS:
            r = self._ret(TREND_BARS, n)
            if r is not None and r > TREND_ENTER:
                return True
        elif n > EARLY_BARS:
            r = self._ret(EARLY_BARS, n)
            if r is not None and r > EARLY_ENTER:
                return True
        return False

    def _should_exit(self, close, n):
        if n > TREND_BARS:
            r = self._ret(TREND_BARS, n)
            if r is not None and r < TREND_EXIT:
                return True
        if self.entry_close is not None:
            if close >= self.entry_close * (1.0 + TAKE_PROFIT):
                return True
            if close <= self.entry_close * (1.0 - STOP_LOSS):
                return True
        return False


def main():
    makefun_bars.run(Bot().on_batch)


if __name__ == "__main__":
    main()

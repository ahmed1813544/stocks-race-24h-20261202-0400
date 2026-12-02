"""Multi-asset 60-minute momentum bot for the tokenized-stocks race.

Strategy, in plain terms: a trend follower on 1-minute bars. For each of the
four symbols it watches the return over the last 60 closes. When that return
turns clearly positive (above ENTRY_BPS) and the last 10 closes confirm the
move is still rising, it buys a slice of equity (SIZE_BPS). While a trend
keeps strengthening it pyramids: every further PYRAMID_BPS of 60-bar return
adds another slice, up to the 50%-of-equity position cap. When the 60-bar
return turns clearly negative (below EXIT_BPS) it sells the whole position
and waits COOLDOWN bars before that symbol can be entered again. Sells and
buys are never sent in the same reply: buys are only decided on a batch with
no sells, because a sell's proceeds never fund a buy of the same reply.

Everything is deterministic: no clock, no network, no files, no randomness.
All decisions come from the bars in the batches themselves.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

# --- Tuned on the published dev window (see README) -------------------------
LOOKBACK_BARS = 60      # momentum window, in 1-minute bars
ENTRY_BPS = 35          # enter when the 60-bar return tops this, in bps
EXIT_BPS = -40          # exit when the 60-bar return drops under this, in bps
CONFIRM_BARS = 20       # short-term confirmation window, in bars
CONFIRM_BPS = 0         # the 20-bar return must top this to enter
SIZE_BPS = 1500         # each buy: this share of equity, in bps (15%)
PYRAMID_BPS = 40        # add a slice each further rise of this, in bps
COOLDOWN_BARS = 30      # bars to wait after an exit before re-entering
MAX_SLIPPAGE_BPS = 2000  # wide guard against a gap at the next open
BPS = 10_000


def _ret_bps(closes, bars_back):
    """Return of the latest close against the close `bars_back` bars ago, in bps."""
    if len(closes) <= bars_back:
        return None
    now = closes[-1]
    then = closes[-1 - bars_back]
    return (now / then - 1.0) * BPS


class MomentumBot:
    def __init__(self):
        # Per-symbol close history, newest last; only bars actually received.
        self.closes = {}
        # 60-bar return (bps) at the last buy decision for a held symbol.
        self.entry_ret = {}
        # Batch seq of the last sell decision per symbol.
        self.last_exit_seq = {}

    def on_hello(self, state):
        for symbol in state.symbols:
            self.closes[symbol] = []
            self.last_exit_seq[symbol] = -10 ** 9

    def on_batch(self, state, batch):
        # Fold in only the bars this batch actually carries, so a missing bar
        # never counts as a flat one in the lookbacks.
        for bar in batch["bars"]:
            symbol = bar["symbol"]
            self.closes.setdefault(symbol, []).append(int(bar["c"]))
        if state.warming_up:
            return []

        sells = []
        for symbol, holding in state.positions.items():
            ret60 = _ret_bps(self.closes.get(symbol, []), LOOKBACK_BARS)
            if ret60 is not None and ret60 < EXIT_BPS:
                sells.append(
                    {
                        "side": "sell",
                        "symbol": symbol,
                        "qty": holding.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                )

        # Buys and sells are never sent in the same reply: buys are only
        # decided on a batch with no sells, so a sell's proceeds (which land
        # at the next open) can never be counted on to fund a buy.
        buys = []
        if not sells:
            cash_left = state.cash
            for symbol in state.symbols:
                closes = self.closes.get(symbol, [])
                ret60 = _ret_bps(closes, LOOKBACK_BARS)
                if ret60 is None:
                    continue
                if symbol in state.positions:
                    # Pyramid: the trend strengthened since the last buy.
                    last = self.entry_ret.get(symbol)
                    if last is not None and ret60 > last + PYRAMID_BPS:
                        amount = self._buy_amount(state, symbol, SIZE_BPS, cash_left)
                        if amount is not None:
                            buys.append(self._buy(symbol, amount))
                            cash_left -= amount
                            self.entry_ret[symbol] = ret60
                    continue
                if state.seq - self.last_exit_seq.get(symbol, -10 ** 9) < COOLDOWN_BARS:
                    continue
                if ret60 <= ENTRY_BPS:
                    continue
                ret20 = _ret_bps(closes, CONFIRM_BARS)
                if ret20 is None or ret20 <= CONFIRM_BPS:
                    continue
                amount = self._buy_amount(state, symbol, SIZE_BPS, cash_left)
                if amount is not None:
                    buys.append(self._buy(symbol, amount))
                    cash_left -= amount
                    self.entry_ret[symbol] = ret60

        if sells:
            for order in sells:
                self.last_exit_seq[order["symbol"]] = state.seq
        return sells if sells else buys

    def _buy_amount(self, state, symbol, size_bps, cash_left):
        """Notional for a buy of `size_bps` of equity, inside every cap."""
        amount = state.equity * size_bps // BPS
        room = state.weight_room(symbol)
        if room < amount:
            amount = room
        if cash_left < amount:
            amount = cash_left
        if amount < int(state.hello["fees"]["min_notional_quote_units"]):
            return None
        return amount

    @staticmethod
    def _buy(symbol, amount):
        return {
            "side": "buy",
            "symbol": symbol,
            "notional_quote_units": amount,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }


def main():
    bot = MomentumBot()
    makefun_bars.run(bot.on_batch, on_hello=bot.on_hello)


if __name__ == "__main__":
    main()

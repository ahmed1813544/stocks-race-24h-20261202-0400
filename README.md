[![make.fun](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/ahmed1813544/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/ahmed1813544/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)

# 60-Minute Momentum Bot — Tokenized Stocks Race

A Python 3.13 standard-library-only trading bot for the [make.fun bounty "Race a tokenized stock trading bot live for 24 hours"](https://make.fun/bounty/stocks-race-24h-20261202-0400). It trades the four tokenized stocks NVDAX, QQQX, SPYX and TSLAX against USDC on 1-minute bars, starting from 1,000 USDC of paper money, long only, no leverage.

## Strategy

A multi-asset trend follower on 60-minute momentum:

- **Enter** when a symbol's close is up more than 35 bps over the last 60 bars *and* its 20-bar return is still positive (momentum confirmation), buying 15% of equity.
- **Pyramid** while the trend strengthens: every further 40 bps of 60-bar return adds another 15% slice, up to the 50%-of-equity position cap.
- **Exit** when the 60-bar return turns below −40 bps, selling the whole position, then waiting 30 bars before that symbol can be re-entered.
- Sells and buys are never sent in the same reply, since a sell's proceeds never fund a buy of the same reply.

Fully deterministic: no wall clock, no network, no files outside the repo, no randomness. It speaks the `agent-fun/bars-replay/v1` line protocol on stdin/stdout through the kit's Python SDK, vendored byte-for-byte under `vendor/`.

## Dev-window grade (local, `grade-local --driver process`)

| Metric | Value |
|---|---|
| Net PnL | **+10.10 USDC** |
| Trades | 24 |
| Max drawdown | 0.95% |
| Fees paid | 4.55 USDC |

The dev gate needs net PnL above 0; the race guardrails need at least 20 trades and at most 25% max drawdown. All three pass. Per symbol: NVDAX +7.91 (14 trades), TSLAX +4.63 (6), QQQX −1.51 (3), SPYX −0.93 (1).

## Files

- `main.py` — the bot (entrypoint, run as `python3 -P -s /bot/main.py`)
- `vendor/makefun_bars.py` — the kit's Python SDK shim, byte-for-byte copy
- `LICENSE` — MIT
- `.makefun/owner.json` — claim file naming the entrant's wallet

# cbBTC scalp race bot

[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/oliveriolikescoding/cbbtc-scalp-race/rank.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/oliveriolikescoding/cbbtc-scalp-race/reward.svg)](https://make.fun/c/btc-race-4h-20261201-1000)

A trading bot for the [BTC scalp race on 1-minute bars](https://make.fun/c/btc-race-4h-20261201-1000)
(make.fun, $100 prize pool). It trades Coinbase Wrapped BTC (cbBTC) against
USDC on 1-minute on-chain bars, starting from $1,000 of paper money.

## Strategy

Long only, one position, two parts:

- **Anchor (88% of equity).** Bought near the start and held through the
  window. It only exits on a catastrophic signal (EMA(8)/EMA(21) gap below
  -80 bps, or the close 8% under its peak since entry) and re-enters on the
  next EMA cross up. The anchor rides the market drift instead of churning
  on 1-minute noise.
- **Shuttle (12% of equity).** Flipped by the fast EMA(2)/EMA(5) gap, with
  at least 7 bars between flips. The shuttle makes the 20 trades the
  guardrails ask for; each trade is small (about $120), so its fees stay low.

Local grade on the published 24-hour dev window: net PnL +$8.87, 146 trades,
max drawdown 3.5%.

## Run

Python 3.13, standard library only. The entrypoint is `main.py`
(`vendor/makefun_bars.py` is a byte-identical copy of the kit's SDK shim).
The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout and is fully
deterministic: float64 arithmetic on the bars alone, no clock, no randomness,
no network.

## License

MIT. See [LICENSE](LICENSE).

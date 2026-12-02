# BTC 24h Race Bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Lisanye9527/btc-race-24h-2/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Lisanye9527/btc-race-24h-2/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Entry for the make.fun bounty [BTC 24h 交易机器人赛](https://make.fun/bounty/btc-race-24h-20261201-1800): a bot that trades cbBTC/USDC on 1-minute on-chain bars with $1,000 of paper money.

## Strategy: slow trend rider

Minute-level noise on this pool is ~7 bps while a full round trip costs
~26 bps in fees, slippage and impact, so minute-level signals (EMA
crosses, scalps) lose money to whipsaw — the previous 24h attempts proved
it (dev net −$1.13). This bot only trades multi-hour trends:

- **Enter** (flat): trailing 240-minute return > +0.20% → buy 100% of
  cash. Before 240 bars of history exist, a trailing 60-minute return >
  +0.40% also enters, so a rally at the very start of the window is not
  missed.
- **Exit** (long): trailing 240-minute return < −0.20% (trend reversed),
  or +3.0% take-profit from the entry close, or −1.5% hard stop.
- **Cooldown**: no re-entry within 60 bars of an exit, so one slide
  cannot trigger repeated buy-stop cycles.
- One order per decision, `max_slippage_bps` 100 (far above any
  1-minute move seen on this pool).

On the frozen dev window this trades 4 times with a max drawdown of
1.03% (official grade-local, run twice, byte-identical):

- net PnL **+36.502394 USDC (+3.650%)**, 4 trades, win rate 1.0
- max drawdown 0.010278, fees 1.637517 USDC (net at 2x fees: +34.85 USDC)
- guardrails met; action log sha256
  `5f3a84b8bccabba4ec251dabaccff250c33a59302709e57703a38a83b302ffb0`

## Local grade (dev window)

```sh
node cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

## Run it

```sh
python3 -P -s main.py
```

Python 3.13, standard library only. `vendor/makefun_bars.py` is the kit's
own SDK shim, copied byte for byte.

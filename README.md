# Solana Hourly Bars — momentum rotation

[![bounty](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/chenqingxu1/solana-hourly-bars-1217/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/chenqingxu1/solana-hourly-bars-1217/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)

Bounty: https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e

Entry for the make.fun bounty "Free Solana Hourly Bars Sprint: 72h Net
PnL (Top 10 Paid)" (solana-bars-1h template, bars-replay/v1).

`main.py` is a deterministic, long-only hourly bot over FARTCOIN,
JITOSOL, POPCAT, RAY, SOL, WETH and WIF:

- Ranks symbols every six bars by a blend of 6/12/24-hour returns and a
  fast/slow EMA gap, damped by realised volatility.
- Holds the top four positive-trend names at the 25% weight cap; when
  the median symbol trends down it halves exposure to the top two, and
  when nothing trends up it stays in cash.
- Exits a held name between rebalances if its trend score breaks below
  a negative threshold; hysteresis avoids fee-burning near-tie switches.
- No fresh buys in the final 12 bars, so end-of-window flattening does
  not tax a brand-new position.
- No clock, network, environment or randomness: two sandbox runs
  produce identical action logs.

Local check on the kit dev window (64 warmup + 72 scored bars, fills at
next open, 10bp fee + 5bp slippage + pool impact): net PnL about
-$213 versus about -$290 for buy-and-hold SOL in that falling window,
17 trades, max drawdown about 2.1%. The final window is unknown at
submission; the dev number is a sanity check, not a promise.

`vendor/makefun_bars.py` is the kit's Python shim, vendored as its
header instructs. License: MIT, see `LICENSE`.

![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/chenqingxu1/solana-hourly-bars-1217/rank.svg)
![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/chenqingxu1/solana-hourly-bars-1217/reward.svg)



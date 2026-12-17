"""Hourly momentum rotation bot for the solana-bars-1h replay.

Idea, in one paragraph: over a 72-hour scored window the only durable
edge a long-only bot can harvest is trend persistence across a small
universe. Every three bars the bot ranks each symbol by a blend of
6/12/24-hour returns plus a fast/slow EMA gap, damped by realised
volatility so smooth climbers outrank jumpy ones. It holds the top
four positive-trend names at the 25% cap each, sits in cash when
nothing trends up (which is how it can beat buy-and-hold in a
selloff), and exits a name early if its trend score turns negative.
Hysteresis on switches and a three-bar cadence keep the 15bp
round-trip cost from eating the edge. Everything is deterministic:
no clock, no network, no randomness, sorted iteration everywhere.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

MAX_WEIGHT = 0.25
TOP_N = 4
CADENCE = 6
MIN_SCORE = 0.006
EXIT_SCORE = -0.004
SWITCH_GAP = 0.004
LAST_BUY_BAR = 60  # no fresh buys in the final 12 bars: flattening eats them
SLIPPAGE_CAP_BPS = 400
MIN_NOTIONAL = 1_000_000  # quote units ($1 at 6 decimals)
DUST_FRACTION = 0.02      # ignore rebalances smaller than 2% of equity

closes = {}
orders_sent = 0


def pct_change(series, lookback):
    if len(series) <= lookback or series[-lookback - 1] <= 0:
        return None
    return series[-1] / series[-lookback - 1] - 1.0


def ema(series, span):
    step = 2.0 / (span + 1.0)
    acc = series[0]
    for price in series[1:]:
        acc += step * (price - acc)
    return acc


def realised_vol(series, lookback=24):
    window = series[-(lookback + 1):]
    if len(window) < 5:
        return None
    moves = [math.log(window[i] / window[i - 1])
             for i in range(1, len(window)) if window[i - 1] > 0]
    if len(moves) < 4:
        return None
    avg = sum(moves) / len(moves)
    return math.sqrt(sum((m - avg) ** 2 for m in moves) / len(moves))


def trend_score(series):
    fast = pct_change(series, 6)
    mid = pct_change(series, 12)
    if fast is None or mid is None:
        return None
    slow = pct_change(series, 24)
    score = 0.5 * fast + 0.3 * mid + 0.2 * (slow if slow is not None else mid)
    slow_ema = ema(series, 18)
    if slow_ema > 0:
        score += 0.5 * (ema(series, 6) / slow_ema - 1.0)
    vol = realised_vol(series)
    if vol:
        score /= 1.0 + 8.0 * vol
    return score


def choose_targets(held):
    scored = {}
    for symbol in sorted(closes):
        value = trend_score(closes[symbol])
        if value is not None:
            scored[symbol] = value
    ranked = sorted(scored, key=lambda s: (-scored[s], s))
    # Regime filter: when the median name trends down, halve exposure
    # (top two only) instead of filling all four slots into a selloff.
    values = sorted(scored.values())
    median = values[len(values) // 2] if values else 0.0
    slots = TOP_N if median > 0 else 2
    picks = [s for s in ranked if scored[s] > MIN_SCORE][:slots]
    # Hysteresis: keep a held name that only just missed the cut when it
    # is within SWITCH_GAP of the weakest pick, saving a round trip.
    for symbol in ranked:
        if symbol in picks or symbol not in held or scored[symbol] <= MIN_SCORE:
            continue
        if len(picks) == slots:
            weakest = min(picks, key=lambda s: scored[s])
            if weakest not in held and scored[symbol] + SWITCH_GAP >= scored[weakest]:
                picks[picks.index(weakest)] = symbol
    if not picks:
        return {}, scored
    share = min(MAX_WEIGHT, 1.0 / len(picks))
    return {symbol: share for symbol in picks}, scored


def on_batch(state, batch):
    global orders_sent
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(float(bar["c"]))
    if state.warming_up:
        return []
    bar_index = state.seq - state.warmup_bars
    held = {s: h for s, h in state.positions.items() if h.qty > 0}
    targets, scored = choose_targets(set(held))
    # Between cadence bars, only act on a held name whose trend broke.
    broken = [s for s in held if scored.get(s, 0.0) <= EXIT_SCORE]
    if bar_index % CADENCE != 0 and not broken:
        return []
    if bar_index % CADENCE != 0:
        targets = {s: w for s, w in targets.items() if s in held and s not in broken}
    equity = state.equity
    if equity <= 0:
        return []
    orders = []
    # Sells first: full exits, then trims. Proceeds cannot fund buys in
    # the same reply, so buys below are sized against current cash.
    for symbol in sorted(held):
        position = held[symbol]
        worth = state.value(symbol, position.qty)
        want = int(targets.get(symbol, 0.0) * equity)
        if symbol not in targets:
            orders.append({"side": "sell", "symbol": symbol,
                           "qty": position.qty,
                           "max_slippage_bps": SLIPPAGE_CAP_BPS})
        elif worth - want > DUST_FRACTION * equity and worth > 0:
            trim = position.qty * (worth - want) // worth
            if trim > 0:
                orders.append({"side": "sell", "symbol": symbol,
                               "qty": trim,
                               "max_slippage_bps": SLIPPAGE_CAP_BPS})
    cash = state.cash
    for symbol in sorted(targets) if bar_index <= LAST_BUY_BAR else []:
        position = held.get(symbol)
        worth = state.value(symbol, position.qty) if position else 0
        want = int(targets[symbol] * equity)
        gap = want - worth
        if gap <= DUST_FRACTION * equity and position:
            continue
        spend = min(gap, cash, state.weight_room(symbol))
        # Leave a hair under the 25% cap: prices move before the fill.
        spend = min(spend, int(0.245 * equity) - worth) if worth else spend
        if spend >= MIN_NOTIONAL:
            orders.append({"side": "buy", "symbol": symbol,
                           "notional_quote_units": spend,
                           "max_slippage_bps": SLIPPAGE_CAP_BPS})
            cash -= spend
    orders_sent += len(orders)
    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)

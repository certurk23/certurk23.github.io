"""The twelve rules and the measures of the protocol. Arrays are days x industries.

state(name, price)   1 when the rule wants to be in the market after that close
positions(state)     what is held during each day, after the trading delay
timing(...)          daily timing gain, the protocol's main measure
"""
from __future__ import annotations

import numpy as np

DELAY = 1                 # extra days between the signal close and the trade
COST = 0.0005             # per purchase and per sale
BLOCK, BOOT, SEED = 21, 2000, 20270102


# ---- indicators, closes only ----------------------------------------------------
def sma(p, n):
    c = np.cumsum(np.vstack([np.zeros((1, p.shape[1])), p]), axis=0)
    out = np.full_like(p, np.nan)
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def ema(p, n):
    out, a = np.empty_like(p), 2 / (n + 1)
    out[0] = p[0]
    for t in range(1, len(p)):
        out[t] = out[t - 1] + a * (p[t] - out[t - 1])
    return out


def rsi(p, n):
    """Wilder's RSI: first average is the plain mean of n changes, then 1/n smoothing."""
    d = np.diff(p, axis=0)
    up, dn = np.maximum(d, 0), np.maximum(-d, 0)
    out = np.full_like(p, np.nan)
    u, w = up[:n].mean(0), dn[:n].mean(0)
    for t in range(n, len(p)):
        if t > n:
            u, w = u + (up[t - 1] - u) / n, w + (dn[t - 1] - w) / n
        with np.errstate(divide='ignore', invalid='ignore'):
            out[t] = np.where(u + w > 0, 100 * u / (u + w), 50.0)
    return out


def rolling_sd(p, n):
    m, s = sma(p, n), sma(p * p, n)
    return np.sqrt(np.maximum(s - m * m, 0) * n / (n - 1))


def extreme(p, n, f):
    """Highest or lowest close of the last n days, today included."""
    out = np.full_like(p, np.nan)
    w = np.lib.stride_tricks.sliding_window_view(p, n, axis=0)
    out[n - 1:] = f(w, axis=-1)
    return out


def hold(enter, leave):
    """In from an entry signal until an exit signal. An exit on the same day wins."""
    on, out = np.zeros(enter.shape[1], bool), np.zeros(enter.shape, bool)
    for t in range(len(enter)):
        on = (on | enter[t]) & ~leave[t]
        out[t] = on
    return out


def crossover(p, fast, slow):
    return (p if fast == 1 else sma(p, fast)) > sma(p, slow)


def reversal(p, n, low, high):
    r = rsi(p, n)
    return hold(r < low, r > high)


def breakout(p, n, m):
    return hold(p >= extreme(p, n, np.max), p <= extreme(p, m, np.min))


def momentum(p, n):
    out = np.zeros(p.shape, bool)
    out[n:] = p[n:] > p[:-n]
    return out


def macd(p, a=12, b=26, c=9):
    line = ema(p, a) - ema(p, b)
    return line > ema(line, c)


def bollinger(p, n=20, k=2):
    m = sma(p, n)
    return hold(p < m - k * rolling_sd(p, n), p > m)


RULES = {
    'RSI(14) reversal': lambda p: reversal(p, 14, 30, 50),
    'RSI(2) reversal': lambda p: reversal(p, 2, 10, 50),
    'Bollinger reversal': bollinger,
    'SMA 10/50': lambda p: crossover(p, 10, 50),
    'SMA 20/100': lambda p: crossover(p, 20, 100),
    'SMA 50/200': lambda p: crossover(p, 50, 200),
    'Price over SMA 200': lambda p: crossover(p, 1, 200),
    'Price over EMA 20': lambda p: p > ema(p, 20),
    'MACD(12,26,9)': macd,
    'Donchian 20/10': lambda p: breakout(p, 20, 10),
    'Momentum 21': lambda p: momentum(p, 21),
    'Momentum 252': lambda p: momentum(p, 252),
}


# ---- trading ----------------------------------------------------------------------
def positions(state, delay=DELAY):
    """Held during day t: the state of the close 1 + delay days earlier. So no
    position uses its own day's return, nor, with the delay, the day before."""
    k = 1 + delay
    out = np.zeros(state.shape)
    out[k:] = state[:-k]
    return out


def timing(pos, excess, cost=COST):
    """Daily timing gain averaged over industries: (position - its mean) * excess
    return, minus cost for every change of position. Both arrays cover the same days."""
    turn = np.abs(np.diff(np.vstack([pos[:1] * 0, pos]), axis=0))
    return ((pos - pos.mean(0)) * excess - cost * turn).mean(1)


def strategy(pos, excess, cost=COST):
    """Daily excess return of the equally weighted strategy, cash when out."""
    turn = np.abs(np.diff(np.vstack([pos[:1] * 0, pos]), axis=0))
    return (pos * excess - cost * turn).mean(1)


def turnover(pos):
    """Purchases plus sales per industry and year."""
    return np.abs(np.diff(pos, axis=0)).sum(0).mean() / (len(pos) / 252)


def sharpe(x):
    s = x.std(ddof=1)
    return float(x.mean() / s * np.sqrt(252)) if s > 0 else float('nan')


# ---- uncertainty --------------------------------------------------------------------
def block_means(x, block=BLOCK, reps=BOOT, seed=SEED):
    """Bootstrap distribution of the mean of a daily series (days x anything)."""
    x = np.asarray(x, float).reshape(len(x), -1)
    n, k = len(x), -(-len(x) // block)
    c = np.cumsum(np.vstack([np.zeros((1, x.shape[1])), x]), axis=0)
    full = c[block:] - c[:-block]                           # sum of every block
    rng = np.random.default_rng(seed)
    out = np.empty((reps, x.shape[1]))
    short = n - (k - 1) * block                             # the last block is cut to fit
    for r in range(reps):
        s = rng.integers(0, n - block + 1, k)
        out[r] = (full[s[:-1]].sum(0) + c[s[-1] + short] - c[s[-1]]) / n
    return out


def estimate(x, scale=252.0):
    """Mean of a daily series with a 95% interval and a two-sided p-value."""
    m, b = float(np.mean(x)), block_means(x)[:, 0]
    lo, hi = np.quantile(b, [.025, .975])
    p = (1 + np.sum(np.abs(b - b.mean()) >= abs(m))) / (1 + len(b))
    return dict(value=m * scale, low=float(lo) * scale, high=float(hi) * scale, p=float(p))


def holm(ps):
    """Holm-adjusted p-values, in the original order."""
    order, out, worst = np.argsort(ps), np.empty(len(ps)), 0.0
    for i, k in enumerate(order):
        worst = max(worst, min(1.0, (len(ps) - i) * ps[k]))
        out[k] = worst
    return out.tolist()


def trades(pos, excess, total, cost):
    """Every round trip: (entry day, exit day, industry, net total return). Positions open at the end
    are left out, because their result is not known."""
    out = []
    step = np.diff(np.vstack([np.zeros((1, pos.shape[1])), pos]), axis=0)
    growth = np.cumsum(np.log1p(total), axis=0)
    for j in range(pos.shape[1]):
        a, b = np.flatnonzero(step[:, j] > 0), np.flatnonzero(step[:, j] < 0)
        for s, e in zip(a, b):                              # held on days s ... e-1
            g = growth[e - 1, j] - (growth[s - 1, j] if s else 0.0)
            out.append((s, e, j, np.exp(g) * (1 - cost) ** 2 - 1))
    return out

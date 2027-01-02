"""Monte Carlo simulation of a trading account, and exact answers to check it.

A path starts at 1. Each trade multiplies it by 1 + r. Drawdown is measured from
the highest value so far, the start included. Touching a floor counts even if the
path recovers. Nothing stops a path except a loss of everything.

Three ways to draw trades from a list, and one from a win rate:
    iid(list)      independent draws with replacement
    blocks(list)   moving blocks of neighbouring trades, with replacement
    shuffled(list) every trade once, in random order
    winloss(...)   independent wins and losses of fixed size
"""
from __future__ import annotations

import itertools
from fractions import Fraction

import numpy as np

CHUNK = 10_000


# ---- drawing trades: each yields arrays of returns, paths x trades --------------------
def _chunks(paths):
    return [min(CHUNK, paths - i) for i in range(0, paths, CHUNK)]


def winloss(p, up, down, n, paths, seed):
    rng = np.random.default_rng(seed)
    for k in _chunks(paths):
        yield np.where(rng.random((k, n)) < p, up, down)


def iid(trades, n, paths, seed):
    rng, x = np.random.default_rng(seed), np.asarray(trades, float)
    for k in _chunks(paths):
        yield x[rng.integers(0, len(x), (k, n))]


def blocks(trades, n, b, paths, seed):
    rng, x = np.random.default_rng(seed), np.asarray(trades, float)
    for k in _chunks(paths):
        start = rng.integers(0, len(x) - b + 1, (k, -(-n // b)))
        yield x[(start[..., None] + np.arange(b)).reshape(k, -1)[:, :n]]


def shuffled(trades, paths, seed):
    rng, x = np.random.default_rng(seed), np.asarray(trades, float)
    for k in _chunks(paths):
        yield rng.permuted(np.tile(x, (k, 1)), axis=1)


def markov(p, rho, up, down, n, paths, seed):
    """Wins and losses that cluster. Overall win rate p, correlation rho between neighbours."""
    rng = np.random.default_rng(seed)
    for k in _chunks(paths):
        u, win = rng.random((k, n)), np.empty((k, n), bool)
        win[:, 0] = u[:, 0] < p
        for t in range(1, n):
            win[:, t] = u[:, t] < p * (1 - rho) + rho * win[:, t - 1]
        yield np.where(win, up, down)


# ---- measuring ---------------------------------------------------------------------------
def measure(draws, floor=0.5):
    """final value, maximum drawdown, lowest value, longest losing run; one entry per path."""
    out = []
    for r in draws:
        e = np.cumprod(np.maximum(1 + r, 0), axis=1)
        e = np.hstack([np.ones((len(e), 1)), e])
        dd = (1 - e / np.maximum.accumulate(e, axis=1)).max(axis=1)
        run = best = np.zeros(len(r), int)
        for t in range(r.shape[1]):
            run = np.where(r[:, t] < 0, run + 1, 0)
            best = np.maximum(best, run)
        out.append((e[:, -1], dd, e.min(axis=1), best))
    final, dd, low, streak = (np.concatenate(x) for x in zip(*out))
    return dict(final=final, drawdown=dd, low=low, streak=streak, floor=floor)


TOL = 1e-12


def summary(m):
    f, d, s = m['final'], m['drawdown'], np.sort(m['final'])
    k = int(np.ceil(0.05 * len(f) - 1e-9))
    share = lambda x: float(np.mean(x))
    return dict(paths=len(f), mean=float(f.mean()), median=float(np.median(f)), p05=float(np.quantile(f, .05)), p95=float(np.quantile(f, .95)),
                below=share(f < 1 - 1e-9), touch=share(m['low'] <= m['floor'] + TOL), end_at_floor=share(f <= m['floor'] + TOL),
                dd_median=float(np.median(d)), dd_p95=float(np.quantile(d, .95)), deeper={str(x): share(d >= x - TOL) for x in (.1, .2, .3, .5)},
                lost={str(x): share(m['low'] <= 1 - x + TOL) for x in (.1, .2, .3, .5)}, shortfall=float(s[:k].mean() - 1),
                streak_median=int(np.quantile(m['streak'], .5, method='inverted_cdf')), streak_p95=int(np.quantile(m['streak'], .95, method='inverted_cdf')))


# ---- exact answers, no random numbers ---------------------------------------------------------
def exact_winloss(n, p, up, down, floor):
    """Only the number of wins matters, so paths recombine. Returns P(end below the start),
    P(ever at or below floor), P(end at or below floor), the mean and three percentiles."""
    lu, ld, lf = np.log1p(up), np.log1p(down), np.log(floor) + 1e-12
    live, every, hit = np.array([1.0]), np.array([1.0]), 0.0
    for t in range(1, n + 1):
        live, every = (np.append(a * (1 - p), 0) + np.append(0, a * p) for a in (live, every))
        w = np.arange(t + 1)
        gone = w * lu + (t - w) * ld <= lf
        hit += live[gone].sum()
        live[gone] = 0
    end = w * lu + (n - w) * ld
    at = lambda q: float(np.exp(end[np.searchsorted(np.cumsum(every), q - 1e-12)]))          # more wins, higher end: already in order
    return dict(median=at(.5), p05=at(.05), p95=at(.95), below=float(every[end < -1e-9].sum()), touch=float(hit), end_at_floor=float(every[end <= lf].sum()), mean=float((1 + p * up + (1 - p) * down) ** n))


def exact_drawdown(n, p, up, down, x):
    """P(maximum drawdown >= x). State: wins and losses since the last high."""
    lu, ld, lx = np.log1p(up), np.log1p(down), np.log1p(-x) + 1e-12
    size = n + 2
    i, j = np.ogrid[:size, :size]
    level = i * lu + j * ld
    high, gone = level >= -1e-12, level <= lx
    a, hit = np.zeros((size, size)), 0.0
    a[0, 0] = 1
    for _ in range(n):
        b = np.zeros_like(a)
        b[1:, :] += p * a[:-1, :]
        b[:, 1:] += (1 - p) * a[:, :-1]
        hit += b[gone].sum()
        b[gone] = 0
        top = b[high].sum()
        b[high] = 0
        b[0, 0] = top
        a = b
    return float(hit)


def exact_streak(q, k, n):
    """P(at least k losses in a row somewhere in n independent trades), loss rate q."""
    state, hit = np.zeros(k), 0.0
    state[0] = 1
    for _ in range(n):
        hit += state[-1] * q
        state = np.concatenate([[state.sum() * (1 - q)], state[:-1] * q])
    return float(hit)


def enumerate_all(sequences, floor):
    """Every equally likely sequence of returns, with exact fractions."""
    F, k = Fraction, 0
    floor, out = F(str(floor)), dict(below=0, touch=0, end_at_floor=0, dd20=0, dd30=0)
    drawdowns, finals = [], []
    for seq in sequences:
        e = peak = low = F(1)
        dd = F(0)
        for r in seq:
            e *= 1 + F(str(r))
            peak, low = max(peak, e), min(low, e)
            dd = max(dd, 1 - e / peak)
        k += 1
        out['below'] += e < 1
        out['touch'] += low <= floor
        out['end_at_floor'] += e <= floor
        out['dd20'] += dd >= F(1, 5)
        out['dd30'] += dd >= F(3, 10)
        drawdowns.append(dd)
        finals.append(e)
    drawdowns.sort()
    finals.sort()
    mid = lambda v: float((v[(k - 1) // 2] + v[k // 2]) / 2)
    return dict(sequences=k, mean=float(sum(finals) / k), median=mid(finals), dd_median=mid(drawdowns), dd_mean=float(sum(drawdowns) / k), **{a: float(F(b, k)) for a, b in out.items()})


def all_iid(trades, n):
    return itertools.product(trades, repeat=n)


def all_blocks(trades, n, b):
    starts = range(len(trades) - b + 1)
    return ([trades[s + i] for s in pick for i in range(b)][:n] for pick in itertools.product(starts, repeat=-(-n // b)))


def all_orders(wins, losses, up, down):
    n = wins + losses
    return ([up if i in w else down for i in range(n)] for w in map(set, itertools.combinations(range(n), wins)))

"""Runs the studies of PROTOCOL.md and writes outputs/<study>.json.

    python run.py             all six
    python run.py rsi         one of: rsi crossovers random backtests indicators slippage

Needs the internet once, for data.py. Every number on the study pages is read
from these files.
"""
from __future__ import annotations

import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

import data as D
import rules as R

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('QM_RULES_OUT') or os.path.join(HERE, 'outputs')


class World:
    """Returns, prices and the two periods."""

    def __init__(self, ind=None, rf=None):
        if ind is None:
            ind, rf = D.load()
        self.index = ind.index
        self.names = list(ind.columns)
        total = ind.fillna(0.0).to_numpy()
        self.price = np.cumprod(1 + total, axis=0)
        self.total = total
        self.excess = total - rf.to_numpy()[:, None]
        t = self.index
        self.dev = np.flatnonzero((t >= D.START) & (t < D.SPLIT))
        self.test = np.flatnonzero(t >= D.SPLIT)
        self.states = {}

    def state(self, rule):
        if rule not in self.states:
            self.states[rule] = R.RULES[rule](self.price)
        return self.states[rule]

    def cut(self, rule, days, delay=R.DELAY):
        """Positions and excess returns of one rule on the given days."""
        return R.positions(self.state(rule), delay)[days], self.excess[days]


def measure(w, rule, days, cost=R.COST, delay=R.DELAY):
    pos, ex = w.cut(rule, days, delay)
    return R.timing(pos, ex, cost)


def summary(w, rule, days):
    pos, ex = w.cut(rule, days)
    s, bh = R.strategy(pos, ex), ex.mean(1)
    return dict(exposure=float(pos.mean()), turnover=float(R.turnover(pos)), sharpe=R.sharpe(s), sharpe_buy_hold=R.sharpe(bh),
                excess_return=float(252 * s.mean()), excess_return_buy_hold=float(252 * bh.mean()))


def span(w, days):
    return [str(w.index[days[0]].date()), str(w.index[days[-1]].date()), int(len(days))]


# ---- 1 ---------------------------------------------------------------------------
def rsi(w):
    out = {'test': span(w, w.test), 'development': span(w, w.dev), 'rules': {}}
    names = ['RSI(14) reversal', 'RSI(2) reversal']
    for name in names:
        st, test = w.state(name), w.test
        low, n = (30, 14) if '14' in name else (10, 2)
        r = R.rsi(w.price, n)
        sig = np.zeros_like(st)
        sig[1:] = (r[1:] < low) & ~(r[:-1] < low)                       # first close below the line
        ahead = np.full(w.total.shape, np.nan)
        g = np.cumsum(np.log1p(w.total), axis=0)
        ahead[:-11] = np.exp(g[11:] - g[1:-10]) - 1                        # ten days, after the one-day delay
        ok = np.zeros(len(w.index), bool)
        ok[test] = True
        ok[-11:] = False
        m = ok[:, None] & sig
        by_day = np.where(m, ahead - np.nanmean(ahead[ok], axis=0), 0).sum(1)[test]
        count = m.sum(1)[test]
        boot = R.block_means(np.column_stack([by_day, count]))
        after = by_day.sum() / count.sum()
        decades = {}
        for a in (1970, 1980, 1990, 2000, 2010, 2020):
            d = np.flatnonzero((w.index.year >= a) & (w.index.year < a + 10) & (w.index >= D.START))
            decades[f'{a}s'] = dict(net=R.estimate(measure(w, name, d)), gross=252 * float(measure(w, name, d, 0).mean()))
        out['rules'][name] = dict(
            net=R.estimate(measure(w, name, test)), gross=R.estimate(measure(w, name, test, 0)), development=R.estimate(measure(w, name, w.dev)),
            immediate=R.estimate(measure(w, name, test, delay=0)), immediate_gross=R.estimate(measure(w, name, test, 0, 0)),
            immediate_gross_development=R.estimate(measure(w, name, w.dev, 0, 0)),
            signals=int(count.sum()), ten_day_excess=float(after), ten_day_interval=[float(v) for v in np.quantile(boot[:, 0] / boot[:, 1], [.025, .975])],
            ten_day_all=float(np.nanmean(ahead[ok])), ten_day_up=float(np.mean(ahead[m] > 0)), ten_day_up_all=float(np.mean(ahead[ok] > 0)),
            decades=decades, **summary(w, name, test))
    for name, p in zip(names, R.holm([out['rules'][n]['net']['p'] for n in names])):
        out['rules'][name]['p_holm'] = p
    return out


# ---- 2 ---------------------------------------------------------------------------
def crossovers(w):
    names = ['SMA 10/50', 'SMA 20/100', 'SMA 50/200', 'Price over SMA 200']
    out = {'test': span(w, w.test), 'rules': {}}
    for name in names:
        res = {}
        for label, days in (('test', w.test), ('development', w.dev)):
            pos, ex = w.cut(name, days)
            tr = R.trades(pos, ex, w.total[days], R.COST)
            ret, length = np.array([t[3] for t in tr]), np.array([t[1] - t[0] for t in tr])
            year = w.index[days].year.to_numpy()[[t[0] for t in tr]]
            ys = np.unique(year)
            f, c = np.array([(ret[year == y] < 0).sum() for y in ys]), np.array([(year == y).sum() for y in ys])
            pick = np.random.default_rng(R.SEED).integers(0, len(ys), (R.BOOT, len(ys)))
            b = f[pick].sum(1) / c[pick].sum(1)
            order = np.sort(ret)[::-1]
            res[label] = dict(trades=len(tr), failed=float((ret < 0).mean()), interval=[float(v) for v in np.quantile(b, [.025, .975])],
                              win=float(ret[ret >= 0].mean()), loss=float(ret[ret < 0].mean()), median_days=float(np.median(length)),
                              short=float((length <= 10).mean()), short_failed=float((ret[length <= 10] < 0).mean()), long_failed=float((ret[length > 10] < 0).mean()),
                              mean=float(ret.mean()), top5_share=float(order[:max(1, round(.05 * len(order)))].sum() / ret.sum()) if ret.sum() > 0 else None,
                              costs={str(k): float(np.mean([(1 + t[3]) / (1 - R.COST) ** 2 * (1 - k / 1e4) ** 2 - 1 < 0 for t in tr])) for k in (0, 5, 10, 20)})
        res['years'] = {int(y): [int(c[i]), round(float(f[i] / c[i]), 4)] for i, y in enumerate(ys)} if label == 'test' else None
        res['net'], res['gross'] = R.estimate(measure(w, name, w.test)), R.estimate(measure(w, name, w.test, 0))
        res['net_development'] = R.estimate(measure(w, name, w.dev))
        out['rules'][name] = {**res, **summary(w, name, w.test)}
    for name, p in zip(names, R.holm([out['rules'][n]['net']['p'] for n in names])):
        out['rules'][name]['p_holm'] = p
    return out


# ---- 3 ---------------------------------------------------------------------------
def all_shifts(pos, ex):
    """Gross annual timing gain for every circular shift of the positions, by FFT."""
    n = len(pos)
    a, b = np.fft.rfft(pos - pos.mean(0), axis=0), np.fft.rfft(ex, axis=0)
    return 252 * np.fft.irfft(np.conj(a) * b, n, axis=0).mean(1) / n


def random_entry(w, draws=1000):
    out = {'test': span(w, w.test), 'draws': draws, 'rules': {}}
    rng = np.random.default_rng(R.SEED)
    n = len(w.test)
    shifts = rng.integers(252, n - 252, draws)
    for name in R.RULES:
        pos, ex = w.cut(name, w.test)
        g = all_shifts(pos, ex)
        null = g[shifts]
        real = 252 * float(R.timing(pos, ex, 0).mean())
        assert abs(g[0] - real) < 1e-9
        out['rules'][name] = dict(gross=real, net=252 * float(R.timing(pos, ex).mean()), random_mean=float(null.mean()), random_5=float(np.quantile(null, .05)), random_95=float(np.quantile(null, .95)),
                                  beats=float((null < real).mean()), p=float((1 + (null >= real).sum()) / (1 + draws)), gross_development=252 * float(measure(w, name, w.dev, 0).mean()),
                                  net_development=252 * float(measure(w, name, w.dev).mean()), **summary(w, name, w.test))
    names = list(R.RULES)
    for name, p in zip(names, R.holm([out['rules'][k]['p'] for k in names])):
        out['rules'][name]['p_holm'] = p
    best = max(names, key=lambda k: out['rules'][k]['net_development'])
    out['best_in_development'] = dict(rule=best, development=out['rules'][best]['net_development'], test=R.estimate(measure(w, best, w.test)), rank_in_test=1 + sum(out['rules'][k]['net'] > out['rules'][best]['net'] for k in names))
    dev, test = [out['rules'][k]['net_development'] for k in names], [out['rules'][k]['net'] for k in names]
    rk = lambda v: np.argsort(np.argsort(v))
    out['rank_correlation'] = float(np.corrcoef(rk(dev), rk(test))[0, 1])
    return out


# ---- 4 ---------------------------------------------------------------------------
def variants():
    v = {}
    for a, b in itertools.product((1, 2, 5, 10, 15, 20, 30, 50), (20, 30, 50, 75, 100, 150, 200, 250)):
        if a < b:
            v[f'SMA {a}/{b}'] = lambda p, a=a, b=b: R.crossover(p, a, b)
    for n, lo, hi in itertools.product((2, 3, 5, 9, 14, 21), (10, 20, 30), (50, 70)):
        v[f'RSI({n}) {lo}/{hi}'] = lambda p, n=n, lo=lo, hi=hi: R.reversal(p, n, lo, hi)
    for n in (5, 10, 21, 42, 63, 126, 189, 252):
        v[f'Momentum {n}'] = lambda p, n=n: R.momentum(p, n)
    for n in (10, 20, 50, 100, 200):
        v[f'Donchian {n}/{n // 2}'] = lambda p, n=n: R.breakout(p, n, n // 2)
    return v


def backtests(w, draws=2000):
    V = variants()
    dev, test = [], []
    for f in V.values():
        pos = R.positions(f(w.price))
        dev.append(R.strategy(pos[w.dev], w.excess[w.dev]))
        test.append(R.strategy(pos[w.test], w.excess[w.test]))
    dev, test = np.array(dev).T, np.array(test).T
    sd, st = np.nan_to_num([R.sharpe(x) for x in dev.T]), np.nan_to_num([R.sharpe(x) for x in test.T])
    rng, m, rows = np.random.default_rng(R.SEED), len(V), []
    for k in [1, 2, 3, 5, 10, 20, 40, 70, m]:
        pick = [max(rng.choice(m, k, replace=False), key=lambda i: sd[i]) for _ in range(draws)]
        rows.append(dict(tried=k, development=float(sd[pick].mean()), test=float(st[pick].mean()), test_low=float(np.quantile(st[pick], .1)), test_high=float(np.quantile(st[pick], .9))))
    S, n = 16, len(dev) // 16
    a, q = np.array([dev[i * n:(i + 1) * n].sum(0) for i in range(S)]), np.array([(dev[i * n:(i + 1) * n] ** 2).sum(0) for i in range(S)])
    def sh(s, x):                                            # a variant that never traded sits in cash: zero
        v = (x - s * s / (8 * n)) / (8 * n - 1)
        return np.where(v > 1e-18, s / (8 * n) / np.sqrt(np.maximum(v, 1e-18)), 0.0)
    below = []
    for pick in itertools.combinations(range(S), 8):
        i = list(pick)
        o = [j for j in range(S) if j not in pick]
        inn, out = sh(a[i].sum(0), q[i].sum(0)), sh(a[o].sum(0), q[o].sum(0))
        b = int(np.argmax(inn))
        below.append(((out < out[b]).sum() + ((out == out[b]).sum() + 1) / 2) / (m + 1) <= .5)
    best = int(np.argmax(sd))
    names = list(V)
    bh = [R.sharpe(w.excess[d].mean(1)) for d in (w.dev, w.test)]
    return dict(test=span(w, w.test), development=span(w, w.dev), variants=m, never_traded=int((np.abs(dev).sum(0) == 0).sum()), rows=rows, pbo=float(np.mean(below)), splits=len(below), best=dict(name=names[best], development=float(sd[best]), test=float(st[best]), rank_in_test=int(1 + (st > st[best]).sum())),
                buy_hold=bh, rank_correlation=float(np.corrcoef(np.argsort(np.argsort(sd)), np.argsort(np.argsort(st)))[0, 1]), all={n: [round(float(x), 4), round(float(y), 4)] for n, x, y in zip(names, sd, st)})


# ---- 5 ---------------------------------------------------------------------------
def indicators(w, draws=200):
    names = list(R.RULES)[1:]
    st = np.array([w.state(k) for k in names])
    pos = np.array([R.positions(s)[w.test] for s in st])
    flat = pos.reshape(len(names), -1)
    C = np.corrcoef(flat)
    rng, rows, daily = np.random.default_rng(R.SEED), [], {}
    for k in (1, 3, 5, 7, 9, 11):
        every = list(itertools.combinations(range(len(names)), k))
        pick = every if len(every) <= draws else [every[i] for i in rng.choice(len(every), draws, replace=False)]
        t, s, e, tv = np.zeros(len(w.test)), [], [], []
        for c in pick:
            p = R.positions(st[list(c)].sum(0) * 2 > k)[w.test]
            x = R.timing(p, w.excess[w.test])
            t += x / len(pick)
            s.append(R.sharpe(R.strategy(p, w.excess[w.test])))
            e.append(p.mean())
            tv.append(R.turnover(p))
        daily[k] = t
        rows.append(dict(votes=k, sets=len(pick), net=R.estimate(t), sharpe=float(np.mean(s)), sharpe_low=float(np.quantile(s, .1)), sharpe_high=float(np.quantile(s, .9)), exposure=float(np.mean(e)), turnover=float(np.mean(tv))))
    return dict(test=span(w, w.test), rules=names, rows=rows, eleven_minus_one=R.estimate(daily[11] - daily[1]), mean_correlation=float(C[np.triu_indices(len(names), 1)].mean()),
                effective=float(len(names) ** 2 / (C ** 2).sum()), correlation=np.round(C, 3).tolist(), buy_hold=R.sharpe(w.excess[w.test].mean(1)))


# ---- 6 ---------------------------------------------------------------------------
def slippage(w):
    grid, out = (0, 1, 2, 5, 10, 20, 50), {}
    for name in R.RULES:
        pos, ex = w.cut(name, w.test)
        g0, one = 252 * R.timing(pos, ex, 0).mean(), 252 * (R.timing(pos, ex, 0) - R.timing(pos, ex, 1e-4)).mean()
        out[name] = dict(net={str(c): float(g0 - c * one) for c in grid}, gross=R.estimate(R.timing(pos, ex, 0)), break_even_bp=float(g0 / one), drag_per_bp=float(one), **summary(w, name, w.test),
                         sharpe_at={str(c): R.sharpe(R.strategy(pos, ex, c / 1e4)) for c in grid})
    return dict(test=span(w, w.test), grid=list(grid), rules=out, positive={str(c): sum(v['net'][str(c)] > 0 for v in out.values()) for c in grid})


STUDIES = dict(rsi=rsi, crossovers=crossovers, random=random_entry, backtests=backtests, indicators=indicators, slippage=slippage)


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    return round(v, 6) if isinstance(v, float) else v


def main(argv):
    w = World()
    os.makedirs(OUT, exist_ok=True)
    for name in argv or STUDIES:
        res = clean(STUDIES[name](w))
        with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(res, f, indent=1)
            f.write('\n')
        print('wrote', name + '.json')


if __name__ == '__main__':
    main(sys.argv[1:])

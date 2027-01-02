#!/usr/bin/env python3
"""Independent answers for assets/qm-series.js.

Nothing here is a port: pandas and scipy are used where they have the function,
overfitting is recomputed from full series rather than block sums, the portfolio
is tracked in units held rather than values, and ruin is solved with brentq.

    python scripts/series_references.py        (needs numpy, pandas, scipy)
"""
import itertools
import json
import math
import os

import numpy as np
import pandas as pd
from scipy import optimize, stats

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(20270102)
r = np.round(rng.standard_t(5, 90) * 1.7 + 0.5, 2)                       # one series, in %
X = np.round(rng.normal(size=(60, 4)) @ np.linalg.cholesky(np.array([[1, .6, -.2, 0], [.6, 1, .1, .3], [-.2, .1, 1, .2], [0, .3, .2, 1]])).T * [4, 5, 1.5, 3] + [.7, .6, .25, .4], 2)
X[5, 0] = X[9, 0]                                                          # a tie for the rank version
V = np.round(rng.normal(.1, 2, size=(80, 7)), 2)                           # seven no-skill versions


def series(r, ppy, target):
    s = pd.Series(r) / 100
    t = (1 + target) ** (1 / ppy) - 1
    eq = pd.concat([pd.Series([1.0]), (1 + s).cumprod()])
    down = math.sqrt((s - t).clip(upper=0).pow(2).mean())
    return dict(cagr=eq.iloc[-1] ** (ppy / len(s)) - 1, vol=s.std() * math.sqrt(ppy), sharpe=(s.mean() - t) / s.std() * math.sqrt(ppy),
                sortino=(s.mean() - t) / down * math.sqrt(ppy), maxDrawdown=(1 - eq / eq.cummax()).max())


def pbo(V, S):
    L = len(V) // S
    parts = [V[i * L:(i + 1) * L] for i in range(S)]
    bad, loss, n = 0, 0, 0
    for pick in itertools.combinations(range(S), S // 2):
        a = np.vstack([parts[i] for i in pick])
        b = np.vstack([parts[i] for i in range(S) if i not in pick])
        sa, sb = a.mean(0) / a.std(0, ddof=1), b.mean(0) / b.std(0, ddof=1)
        best = int(np.argmax(sa))
        w = stats.rankdata(sb)[best] / (V.shape[1] + 1)
        bad += math.log(w / (1 - w)) <= 1e-12
        loss += sb[best] < 0
        n += 1
    return dict(pbo=bad / n, loss=loss / n, splits=n)


def portfolio(R, w, every, cost):
    """Units of each asset at price 1, so drift needs no bookkeeping."""
    price = np.vstack([np.ones(R.shape[1]), np.cumprod(1 + R, axis=0)])
    w = np.array(w)
    units, cash = w * (1 - w.sum() * cost), (1 - w.sum()) * (1 - w.sum() * cost)
    eq = [1.0]
    for t in range(1, len(price)):
        val = units @ price[t] + cash
        if every and t % every == 0 and t < len(price) - 1:
            val -= cost * np.abs(units * price[t] - w * val).sum()
            units, cash = w * val / price[t], val * (1 - w.sum())
        eq.append(val)
    return eq


def exponent(p, up, down):
    return optimize.brentq(lambda R: p * up ** -R + (1 - p) * down ** -R - 1, 1e-6, 500)


roll = pd.Series(r) / 100
W = 12
trades = [float(x) for x in np.round(np.where(rng.random(50) < .5, rng.uniform(.3, 3, 50), -rng.uniform(.4, 1.6, 50)), 2)]
t = np.array(trades) - .1
growth = optimize.minimize_scalar(lambda f: -(.55 * math.log(1 + f * 1.45 / 1.05) + .45 * math.log(1 - f)), bounds=(1e-6, .99), method='bounded', options=dict(xatol=1e-12))

OUT = {
    'returns': r.tolist(), 'series': {'monthly5': series(r, 12, .05), 'daily0': series(r, 252, 0)},
    'rolling': {'total': ((1 + roll).rolling(W).apply(np.prod, raw=True) - 1).dropna().tolist(), 'vol': (roll.rolling(W).std() * math.sqrt(12)).dropna().tolist()},
    'table': X.tolist(), 'pearson': np.corrcoef(X.T).tolist(), 'spearman': stats.spearmanr(X).statistic.tolist(),
    'fisher': [float(v) for v in stats.pearsonr(X[:, 0], X[:, 1]).confidence_interval(.95)],
    'versions': V.tolist(), 'pbo8': pbo(V, 8), 'pbo10': pbo(V, 10), 'pbo4': pbo(V, 4),
    'portfolio': {'weights': [.4, .3, .2, 0], 'quarterly': portfolio(X / 100, [.4, .3, .2, 0], 3, .002), 'never': portfolio(X / 100, [.25] * 4, 0, 0)},
    'trades': trades, 'expectancy': dict(mean=float(t.mean()), sd=float(t.std(ddof=1)), t=float(stats.ttest_1samp(t, 0).statistic), pf=float(t[t > 0].sum() / -t[t < 0].sum()), rate=float((t > 0).mean())),
    'exponent': [[.45, 1.031, .979, exponent(.45, 1.031, .979)], [.55, 1.02, .98, exponent(.55, 1.02, .98)], [.3, 1.2, .95, exponent(.3, 1.2, .95)]],
    'kelly': {'args': [.55, 1.5, 1, .05], 'full': float(growth.x), 'growth': float(-growth.fun)},
}

if __name__ == '__main__':
    with open(os.path.join(HERE, 'series_references.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(OUT, f, separators=(',', ':'))
        f.write('\n')
    print('wrote scripts/series_references.json')

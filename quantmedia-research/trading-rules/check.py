"""A second calculation of the headline numbers, written separately from rules.py
and run.py: pandas throughout, a day-by-day ledger instead of matrix formulas, and
shifts done by rolling the array instead of by FFT. Exits with an error if any
number differs from outputs/.

    python check.py           needs the downloaded data and about a minute
"""
import json
import os

import numpy as np
import pandas as pd

import data as D

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('QM_RULES_OUT') or os.path.join(HERE, 'outputs')
load = lambda n: json.load(open(os.path.join(OUT, n + '.json')))

ind, rf = D.load()
ret = ind.fillna(0)
price = (1 + ret).cumprod()
ex = ret.sub(rf, axis=0)
test = ret.index >= D.SPLIT


def in_out(enter, leave):
    """Entry and exit signals to a 0/1 state, by forward fill."""
    s = pd.DataFrame(np.nan, index=enter.index, columns=enter.columns)
    s = s.mask(enter, 1.0).mask(leave, 0.0)
    return s.ffill().fillna(0.0)


def rsi(n):
    d = price.diff()
    out = {}
    for c in price:
        g, l = d[c].clip(lower=0).to_numpy(), (-d[c].clip(upper=0)).to_numpy()
        a, b = g[1:n + 1].mean(), l[1:n + 1].mean()
        r = [np.nan] * n + [100 * a / (a + b) if a + b else 50.0]
        for t in range(n + 1, len(g)):
            a, b = (a * (n - 1) + g[t]) / n, (b * (n - 1) + l[t]) / n
            r.append(100 * a / (a + b) if a + b else 50.0)
        out[c] = r
    return pd.DataFrame(out, index=price.index)


r14, r2 = rsi(14), rsi(2)
STATE = {
    'RSI(14) reversal': in_out(r14 < 30, r14 > 50), 'RSI(2) reversal': in_out(r2 < 10, r2 > 50),
    'SMA 50/200': (price.rolling(50).mean() > price.rolling(200).mean()).astype(float),
    'Price over EMA 20': (price > price.ewm(span=20, adjust=False).mean()).astype(float),
}


def net(state, cost):
    """Ledger, one industry at a time: what the rule earned minus what the same average exposure earned."""
    total = 0.0
    p = state.shift(2).fillna(0.0)[test]                       # signal at t, trade at t+1, first return t+2
    for c in p:
        held, x, paid, before, earned = p[c].to_numpy(), ex.loc[test, c].to_numpy(), 0.0, 0.0, 0.0
        for h, y in zip(held, x):
            paid += cost * abs(h - before)
            earned += h * y
            before = h
        total += (earned - held.mean() * x.sum() - paid) / len(x)
    return 252 * total / p.shape[1]


rand, r1, cx = load('random')['rules'], load('rsi')['rules'], load('crossovers')['rules']
worst = 0.0
for k, s in STATE.items():
    for label, cost in (('net', .0005), ('gross', 0.0)):
        a, b = net(s, cost), rand[k][label]
        worst = max(worst, abs(a - b))
        print(f'{k:20} {label:5} {100 * a:+.3f}%  published {100 * b:+.3f}%')

# Failed trades of the 50/200 crossover, counted from runs of equal positions.
p, fails, n = STATE['SMA 50/200'].shift(2).fillna(0.0)[test], 0, 0
for c in p:
    run = (p[c] != p[c].shift()).cumsum()
    for _, g in ret.loc[test, c].groupby(run):
        if p[c].loc[g.index[0]] == 1 and g.index[-1] != p.index[-1]:
            n += 1
            fails += (1 + g).prod() * .9995 ** 2 < 1
print(f'SMA 50/200: {fails} of {n} trades failed, {fails / n:.4%}, published {cx["SMA 50/200"]["test"]["failed"]:.4%}')
worst = max(worst, abs(fails / n - cx['SMA 50/200']['test']['failed']))

# Share of shifted versions that RSI(14) beats, with different random shifts.
P, E = STATE['RSI(14) reversal'].shift(2).fillna(0.0)[test].to_numpy(), ex[test].to_numpy()
P = P - P.mean(0)
rng = np.random.default_rng(99)
null = [(np.roll(P, s, 0) * E).mean() * 252 for s in rng.integers(252, len(P) - 252, 400)]
beat = float(np.mean(np.array(null) < (P * E).mean() * 252))
print(f'RSI(14) beats {beat:.1%} of random shifts, published {rand["RSI(14) reversal"]["beats"]:.1%} (other random draws)')
assert worst < 1e-6 and abs(beat - rand['RSI(14) reversal']['beats']) < .05, worst
assert abs(r1['RSI(14) reversal']['net']['value'] - rand['RSI(14) reversal']['net']) < 1e-6
print('all headline numbers reproduced')

"""Quoted, effective and realized spreads, and Roll's estimate from prices alone,
checked on a synthetic tape whose true costs are set in advance.

The tape
    midpoint     m[t+1] = m[t] + theta * q[t] + noise
    trade price  p[t]   = m[t] + c * q[t]
with q = +1 for a buy and -1 for a sell. c is the half-spread; theta is how far
the midpoint moves, for good, after a trade. Then in expectation

    effective spread              2c
    realized spread               2c - 2*theta*S     S = 1 + rho + ... + rho^(h-1)
    price impact                  2*theta*S
    Roll's estimate               2*sqrt(c*(c - theta))   for independent signs

rho is the autocorrelation of trade signs, h the horizon in trades.

Run:  python spreads.py        (writes outputs/spreads.csv; numpy and pandas only)
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, N = 20270101, 400_000


def compute_spreads(df: pd.DataFrame, horizon: int = 5) -> pd.DataFrame:
    """Per-trade spreads. Needs bid, ask, trade_price and trade_sign (+1/-1).
    The last `horizon` rows have no future midpoint and stay empty."""
    out = df.copy()
    out['mid'] = (out['bid'] + out['ask']) / 2
    out['quoted_spread'] = out['ask'] - out['bid']
    out['effective_spread'] = 2 * out['trade_sign'] * (out['trade_price'] - out['mid'])
    out['realized_spread'] = 2 * out['trade_sign'] * (out['trade_price'] - out['mid'].shift(-horizon))
    out['price_impact'] = out['effective_spread'] - out['realized_spread']
    return out


def roll_spread(prices) -> float:
    """Roll (1984): 2*sqrt(-cov) of successive price changes. NaN when that
    covariance is positive, which happens and must not be hidden as a zero."""
    d = np.diff(np.asarray(prices, dtype=float))
    cov = float(np.cov(d[1:], d[:-1])[0, 1])
    return 2 * np.sqrt(-cov) if cov < 0 else float('nan')


def tape(c=0.01, theta=0.0, rho=0.0, noise=0.005, n=N, seed=SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    keep = rng.random(n) < (1 + rho) / 2          # P(same sign as last trade)
    q = np.where(keep, 1, -1)
    q[0] = 1
    q = np.cumprod(q).astype(float)
    m = 100 + np.concatenate([[0.0], np.cumsum(theta * q + noise * rng.standard_normal(n))[:-1]])
    return pd.DataFrame({'bid': m - c, 'ask': m + c, 'trade_sign': q, 'trade_price': m + c * q})


def expected(c, theta, rho, h):
    s = sum(rho ** k for k in range(h))
    return {'effective': 2 * c, 'realized': 2 * c - 2 * theta * s, 'impact': 2 * theta * s}


CASES = [('No information in trades', dict(theta=0.0, rho=0.0)),
         ('Informed trades', dict(theta=0.004, rho=0.0)),
         ('Informed, and buys follow buys', dict(theta=0.004, rho=0.3)),
         ('Impact larger than the half-spread', dict(theta=0.012, rho=0.0))]


def main():
    rows = []
    for name, k in CASES:
        t = tape(**k)
        s = compute_spreads(t)
        e = expected(0.01, k['theta'], k['rho'], 5)
        rows.append({'case': name, 'quoted': s['quoted_spread'].mean(), 'effective': s['effective_spread'].mean(),
                     'realized': s['realized_spread'].mean(), 'realized_expected': e['realized'],
                     'impact': s['price_impact'].mean(), 'impact_expected': e['impact'], 'roll': roll_spread(t['trade_price'])})
    out = pd.DataFrame(rows).round(5)
    os.makedirs(os.path.join(HERE, 'outputs'), exist_ok=True)
    out.to_csv(os.path.join(HERE, 'outputs', 'spreads.csv'), index=False, lineterminator='\n')
    print(out.to_string(index=False))


if __name__ == '__main__':
    main()

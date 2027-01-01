#!/usr/bin/env python3
"""Independent reference values for the calculators.

Writes scripts/tool_references.json, which scripts/test_tools.js compares with
assets/qm-math.js. Nothing here is a port of the JavaScript: the normal
distribution comes from Python's statistics module, portfolio risk from numpy
matrix algebra, the equal-risk portfolio is checked by its defining property,
and streak probabilities by enumerating every outcome.

    python scripts/tool_references.py        (needs numpy)
"""
import itertools
import json
import math
import os
from statistics import NormalDist, stdev

import numpy as np

N = NormalDist()
HERE = os.path.dirname(os.path.abspath(__file__))


def psr(sr, bench, n, skew, kurt):
    return N.cdf((sr - bench) * math.sqrt(n - 1) / math.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr ** 2))


def expected_max(trials, sd):
    g = 0.5772156649015328606
    return sd * ((1 - g) * N.inv_cdf(1 - 1 / trials) + g * N.inv_cdf(1 - 1 / (trials * math.e)))


def min_trl(sr, bench, skew, kurt, conf):
    """By search on PSR itself rather than by the closed form."""
    lo, hi = 1.0000001, 1e9
    v = 1 - skew * sr + (kurt - 1) / 4 * sr ** 2
    for _ in range(300):
        mid = (lo + hi) / 2
        if N.cdf((sr - bench) * math.sqrt(mid - 1) / math.sqrt(v)) < conf:
            lo = mid
        else:
            hi = mid
    return hi


def annualise(q, rho):
    """Variance of a q-period sum of an AR(1) from its full covariance matrix."""
    i = np.arange(q)
    cov = rho ** np.abs(i[:, None] - i[None, :]) if rho else np.eye(q)
    return q / math.sqrt(cov.sum())


def streak(p, k, n):
    """Every win/loss sequence of length n."""
    total = 0.0
    for seq in itertools.product((0, 1), repeat=n):
        run = best = 0
        for s in seq:
            run = run + 1 if s else 0
            best = max(best, run)
        if best >= k:
            total += p ** sum(seq) * (1 - p) ** (n - sum(seq))
    return total


w = np.array([0.5, 0.3, 0.2])
v = np.array([0.16, 0.06, 0.20])
C = np.array([[1, -0.2, 0.6], [-0.2, 1, 0.1], [0.6, 0.1, 1]])
S = np.outer(v, v) * C
pv = math.sqrt(w @ S @ w)
rets = [0.02, -0.05, 0.01, -0.10, 0.04, 0.03, 0.09, -0.02, 0.06]
eq = np.concatenate([[1], np.cumprod(1 + np.array(rets))])
peak = np.maximum.accumulate(eq)
z99 = N.inv_cdf(0.99)
# Expected shortfall by integrating the quantile function, not the closed form.
u = (np.arange(200000) + 0.5) / 200000 * 0.05
es95 = -float(np.mean([N.inv_cdf(x) for x in u[::20]]))

REF = {
    'normCdf': [[x, N.cdf(x)] for x in (-8, -3.3, -1.96, -0.5, 0, 0.1, 1, 2.8949208628, 5)],
    'normInv': [[p, N.inv_cdf(p)] for p in (1e-9, 0.001, 0.025, 0.3, 0.5, 0.8, 0.975, 0.999999)],
    'psr': [[a, psr(*a)] for a in ([1.5, 0, 24, -1.2, 7], [1.5, 1, 24, -1.2, 7], [1.5, 0, 24, 0, 3],
                                   [0.0630, 0, 1260, -0.4, 5.5], [0.433012701892, 0, 24, -1.2, 7])],
    'expectedMax': [[a, expected_max(*a)] for a in ([10, 0.5], [100, 0.5], [1000, 0.5], [45, 0.031])],
    'dsr': [[a, psr(a[0], expected_max(a[4], a[5]), a[1], a[2], a[3])]
            for a in ([1.5, 120, -0.8, 6, 10, 0.5], [1.5, 120, -0.8, 6, 100, 0.5], [1.5, 120, -0.8, 6, 1000, 0.5],
                      [0.09, 1260, -0.3, 5, 100, 0.03])],
    'minTrackRecord': [[a, min_trl(*a)] for a in ([0.0630, 0, -0.4, 5.5, 0.95], [0.3, 0.1, 0, 3, 0.99])],
    'annualise': [[a, annualise(*a)] for a in ([12, 0], [12, 0.3], [252, 0.05], [52, -0.1])],
    'portfolio': {'vol': pv, 'share': list(w * (S @ w) / pv ** 2), 'dr': float(w @ v / pv), 'effective': float(1 / (w @ w))},
    'normalLoss': {'var99_10d': z99 * 0.18 * math.sqrt(10 / 252), 'es95_1d': es95 * 0.18 / math.sqrt(252)},
    'streak': [[a, streak(*a)] for a in ([0.5, 3, 12], [0.45, 4, 14], [0.6, 5, 15])],
    'drawdown': {'returns': rets, 'max': float((1 - eq / peak).max()), 'trough': int((1 - eq / peak).argmax()),
                 'ulcer': float(np.sqrt(np.mean((1 - eq / peak) ** 2))), 'total': float(eq[-1] - 1)},
    'recovery': [[d, float(np.log(1 / (1 - d)) / np.log(1.01))] for d in (0.1, 0.25, 0.5)],
    'cost': {'perSide': 2 + 0.7 * 0.02 * math.sqrt(0.01) * 1e4 + 0.02 * math.sqrt(0.25 / 23400) * 1e4},
    'sd': [[0.1, 0.4, -0.2, 0.9], stdev([0.1, 0.4, -0.2, 0.9])],
}

if __name__ == '__main__':
    with open(os.path.join(HERE, 'tool_references.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(REF, f, indent=1)
        f.write('\n')
    print('wrote scripts/tool_references.json')

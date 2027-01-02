#!/usr/bin/env python3
"""Exact answers for the Monte Carlo simulator, without simulating.

Small cases are enumerated: every win/loss sequence, every bootstrap sample,
every choice of blocks, every ordering. Each outcome is walked with exact
fractions and weighted by its probability. scripts/test_mc.js then requires the
JavaScript simulation to land within sampling error of these numbers.

    python scripts/mc_references.py        (standard library only)
"""
import itertools
import json
import os
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))


def walk(factors, ruin):
    e = peak = low = Fr(1)
    dd, run, best = Fr(0), 0, 0
    for f in factors:
        e = max(Fr(0), e * f)
        peak, low = max(peak, e), min(low, e)
        dd = max(dd, 1 - e / peak)
        run = run + 1 if f < 1 else 0
        best = max(best, run)
        if e == 0:
            break
    return e, dd, low <= ruin, best


def collect(weighted, ruin):
    """weighted: (probability, sequence of multipliers)."""
    r = dict(below=Fr(0), ruin=Fr(0), mean=Fr(0), drawdown_mean=Fr(0), dd20=Fr(0), streak3=Fr(0))
    total = Fr(0)
    for p, seq in weighted:
        e, dd, hit, best = walk(seq, ruin)
        total += p
        r['below'] += p * (e < 1)
        r['ruin'] += p * hit
        r['mean'] += p * e
        r['drawdown_mean'] += p * dd
        r['dd20'] += p * (dd >= Fr(1, 5))
        r['streak3'] += p * (best >= 3)
    assert total == 1
    return {k: float(v) for k, v in r.items()}


def parametric(n, p, win, loss, cost, risk, ruin):
    up, down = 1 + risk * (win - cost) / loss, 1 - risk * (loss + cost) / loss
    return collect((((p ** sum(s)) * (1 - p) ** (n - sum(s)), [up if x else down for x in s])
                    for s in itertools.product((1, 0), repeat=n)), ruin)


def samples(trades, n, how, block=1):
    f = [1 + t for t in trades]
    m = len(f)
    if how == 'bootstrap':
        for s in itertools.product(range(m), repeat=n):
            yield Fr(1, m ** n), [f[i] for i in s]
    elif how == 'block':
        k = -(-n // block)
        for s in itertools.product(range(m - block + 1), repeat=k):
            yield Fr(1, (m - block + 1) ** k), [f[j + i] for j in s for i in range(block)][:n]
    else:
        perms = list(itertools.permutations(range(m)))
        for s in perms:
            yield Fr(1, len(perms)), [f[i] for i in s]


F = lambda s: Fr(str(s))
TR = [F(x) for x in ('0.12', '-0.08', '-0.15', '0.20', '-0.05', '0.09')]
OUT = {
    'parametric': [dict(n=14, winRate=.45, win=1.8, loss=1, cost=.05, risk=.1, ruin=.6,
                        want=parametric(14, F('.45'), F('1.8'), Fr(1), F('.05'), F('.1'), F('.6'))),
                   dict(n=12, winRate=.5, win=1, loss=1, cost=0, risk=.25, ruin=.5,
                        want=parametric(12, Fr(1, 2), Fr(1), Fr(1), Fr(0), Fr(1, 4), Fr(1, 2)))],
    'trades': [float(t) for t in TR],
    'bootstrap': dict(n=7, ruin=.75, want=collect(samples(TR, 7, 'bootstrap'), F('.75'))),
    'block': dict(n=8, block=3, ruin=.75, want=collect(samples(TR, 8, 'block', 3), F('.75'))),
    'shuffle': dict(n=6, ruin=.8, want=collect(samples(TR, 6, 'shuffle'), F('.8'))),
}

if __name__ == '__main__':
    with open(os.path.join(HERE, 'mc_references.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(OUT, f, indent=1)
        f.write('\n')
    print('wrote scripts/mc_references.json')

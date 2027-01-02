"""Tests for monte-carlo-trading/. Exact answers are checked against enumeration with
fractions, simulations against exact answers, and the published file against both.
Run: python tests/test_monte_carlo_trading.py
"""
import csv
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, '..', 'monte-carlo-trading')
sys.path.insert(0, PKG)

import numpy as np  # noqa: E402

import mc  # noqa: E402
import run as X  # noqa: E402

RES = json.load(open(os.path.join(PKG, 'outputs', 'results.json'), encoding='utf-8'))
near = lambda a, b, tol=1e-9: abs(a - b) <= tol * max(1, abs(b))


def within(got, want, n, z=4.5):
    """A simulated share of n paths against its exact value."""
    return abs(got - want) <= z * max(want * (1 - want), 1 / n) ** .5 / n ** .5


def t_reference_case_has_its_known_values():
    e, s = RES['reference']['enumerated'], RES['reference']['simulated']
    assert near(e['mean'], 1) and near(e['median'], .9509900499) and near(e['below'], .623046875) and near(e['touch'], .34375)
    assert near(e['end_at_floor'], .171875) and near(e['dd_median'], .271) and e['sequences'] == 1024
    assert near(RES['reference']['all_wins'], 2.5937424601) and near(RES['reference']['all_losses'], .3486784401)
    f = RES['reference']['shuffled_enumerated']
    assert f['sequences'] == 252 and near(f['touch'], 45 / 252) and near(f['median'], .9509900499) and near(f['mean'], f['median'])
    for k in ('below', 'touch', 'end_at_floor'):
        assert within(s[k], e[k], s['paths']), k
    assert within(RES['reference']['shuffled']['touch'], 45 / 252, X.PATHS) and near(RES['reference']['shuffled']['p05'], RES['reference']['shuffled']['p95'])


def t_exact_formulas_match_enumeration():
    up, down, n = .05, -.04, 12
    dd, touch, below, streak, ends = 0.0, 0.0, 0.0, 0.0, []
    for s in itertools.product((1, 0), repeat=n):
        p = .45 ** sum(s) * .55 ** (n - sum(s))
        e = np.cumprod([1.0] + [1 + (up if x else down) for x in s])
        dd += p * ((1 - e / np.maximum.accumulate(e)).max() >= .15 - 1e-12)
        touch += p * (e.min() <= .9 + 1e-12)
        below += p * (e[-1] < 1 - 1e-12)
        streak += p * ('000' in ''.join(map(str, s)))
        ends.append((e[-1], p))
    x = mc.exact_winloss(n, .45, up, down, .9)
    ends.sort()
    cdf = np.cumsum([p for _, p in ends])
    for a, q in (('p05', .05), ('median', .5), ('p95', .95)):
        assert near(x[a], ends[int(np.searchsorted(cdf, q))][0]), a
    assert near(x['touch'], touch) and near(x['below'], below) and near(mc.exact_drawdown(n, .45, up, down, .15), dd) and near(mc.exact_streak(.55, 3, n), streak)


def t_every_published_scenario_agrees_with_its_exact_answer():
    worst = 0
    for k in ('edges', 'costs', 'sizes', 'horizons'):
        for s in RES[k]:
            for a, b in (('below', s['exact']['below']), ('touch', s['exact']['touch']), ('end_at_floor', s['exact']['end_at_floor'])):
                assert within(s[a], b, s['paths']), (k, s['inputs'], a)
                worst = max(worst, abs(s[a] - b))
            assert within(s['deeper']['0.3'], s['exact']['dd30'], s['paths']), (k, s['inputs'])
            i = s['inputs']
            step = (1 + i['risk'] * (i['payoff'] - i['cost'])) / (1 - i['risk'] * (1 + i['cost']))
            for a in ('median', 'p05', 'p95'):                       # one more or fewer win is the smallest possible difference
                assert 1 / step - 1e-6 <= s[a] / s['exact'][a] <= step + 1e-6, (k, i, a)
    assert worst < .008, worst


def t_same_seed_same_result():
    a, b = (mc.summary(mc.measure(mc.winloss(.45, .03, -.02, 50, 3000, [1, 2]))) for _ in range(2))
    assert a == b and a != mc.summary(mc.measure(mc.winloss(.45, .03, -.02, 50, 3000, [1, 3])))


def t_published_scenario_can_be_repeated():
    """One published row, run again from its seed."""
    a, b = X.clean(X.case(402, n=200)), RES['horizons'][2]
    assert a['inputs'] == b['inputs'] and near(a['median'], b['median'], 1e-7) and near(a['deeper']['0.3'], b['deeper']['0.3'], 1e-7), (a['median'], b['median'])


def t_the_two_lists_hold_the_same_trades():
    assert sorted(X.A) == sorted(X.B) and X.A != X.B
    for name, d in (('dataset_a_alternating', X.A), ('dataset_b_clustered', X.B)):
        rows = list(csv.DictReader(open(os.path.join(PKG, 'datasets', name + '.csv'))))
        assert [float(r['return_pct']) / 100 for r in rows] == d
    a, b = RES['order']['A'], RES['order']['B']
    assert a['iid']['enumerated'] == b['iid']['enumerated'] and a['shuffled']['enumerated'] == b['shuffled']['enumerated']      # these methods cannot see order
    for x in (a, b):
        for k in ('iid', 'block2', 'block5', 'shuffled'):
            for m in ('touch', 'below', 'end_at_floor'):
                assert within(x[k][m], x[k]['enumerated'][m], X.PATHS), (k, m)


def t_markov_process_has_the_stated_win_rate_and_correlation():
    w = np.vstack(list(mc.markov(.45, .3, 1, -1, 200, 20_000, 5))) > 0
    assert abs(w.mean() - .45) < .003 and abs(np.corrcoef(w[:, 50:-1].ravel(), w[:, 51:].ravel())[0, 1] - .3) < .005


def t_blocks_keep_neighbours_together():
    x = np.arange(30.)
    r = next(mc.blocks(x, 20, 5, 50, 1)).reshape(-1, 5)
    assert (np.diff(r, axis=1) == 1).all()


def t_precision_follows_the_square_root_law():
    for r in RES['precision']['rows']:
        assert .6 < r['spread'] / r['formula'] < 1.6, r
    assert near(RES['precision']['unseen']['100000'], 2.99569e-5, 1e-5)


if __name__ == '__main__':
    tests = [(k, v) for k, v in list(globals().items()) if k.startswith('t_')]
    for k, v in tests:
        v()
        print('  [ ok ]', k)
    print(f'{len(tests)} passed')

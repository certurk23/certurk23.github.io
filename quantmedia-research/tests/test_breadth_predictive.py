"""Tests for breadth-predictive-test/analysis.py.

They pin the registered protocol, the absence of look-ahead and the statistics
against independent implementations. They do not pin the sign or size of the
result: a test that fails when the finding is inconvenient would be worthless.
Run: python tests/test_breadth_predictive.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, '..', 'breadth-predictive-test')
sys.path.insert(0, PKG)

import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

import analysis as A  # noqa: E402

passed = 0
OBS, RET, BUYS = A.load()


def test(name, fn):
    global passed
    fn()
    passed += 1
    print('  [ ok ]', name)


def t_protocol():
    assert (A.BLOCK, A.N_REG, A.B) == (5, 85, 10_000)
    published = [r for r in OBS if r['published_pct'] != '']
    p1 = A.pairs(published[:A.N_REG], RET, 1)
    assert len(p1) == 85 and len(A.pairs(published[:A.N_REG], RET, 5)) == 85
    # The registered sample is the series as published, wrong stamps included.
    assert any(r['status'] != 'verified' for r in published[:A.N_REG])


def t_no_lookahead():
    cal = sorted(RET)
    d = cal[10]
    before = A.forward_return(RET, d, 5)
    # Changing the return ON day t, or any earlier one, must change nothing.
    tampered = dict(RET)
    for x in cal[:11]:
        tampered[x] = 99.0
    assert A.forward_return(tampered, d, 5) == before
    assert abs(A.forward_return(RET, d, 1) - RET[cal[11]]) < 1e-9
    want = np.prod([1 + RET[x] / 100 for x in cal[11:16]]) - 1
    assert abs(before / 100 - want) < 1e-12
    assert A.forward_return(RET, cal[-1], 1) is None
    assert A.forward_return(RET, cal[-5], 5) is None


def t_spearman_matches_scipy():
    rng = np.random.default_rng(0)
    for _ in range(20):
        x, y = rng.integers(0, 12, 60), rng.normal(size=60)      # ties included
        assert abs(A.spearman(x, y) - spearmanr(x, y)[0]) < 1e-12
    X, Y = rng.normal(size=(5, 40)), rng.normal(size=(5, 40))
    v = A._rows_spearman(X, Y)
    assert all(abs(v[i] - spearmanr(X[i], Y[i])[0]) < 1e-12 for i in range(5))


def t_bootstrap():
    rng = np.random.default_rng(1)
    x = rng.normal(size=300)
    y = 0.8 * x + 0.6 * rng.normal(size=300)
    b = A.block_bootstrap(x, y, block=1, b=4000)
    # Against the large-sample normal-theory error of a rank correlation.
    r = A.spearman(x, y)
    assert abs(b.std() - np.sqrt((1 - r * r) ** 2 * (1 + r * r / 2) / 300)) < 0.006
    assert np.array_equal(A.block_bootstrap(x, y, b=50), A.block_bootstrap(x, y, b=50))
    # Blocks really are contiguous runs of the original pairs.
    n = 20
    t = np.arange(n, dtype=float)
    assert np.allclose(A.block_bootstrap(t, t, block=5, b=30), 1.0)


def t_inputs_consistent():
    published = [r for r in OBS if r['published_pct'] != '']
    assert len(OBS) == 95 and len(published) == 93 and set(BUYS) == {r['market_date'] for r in published}
    for r in published:
        assert len(BUYS[r['market_date']]) == int(r['published_buys'])
        assert abs(float(r['published_pct']) - 100 * int(r['published_buys']) / int(r['scored'])) < 0.051
        assert (r['status'] == 'prior_bar') == (r['bar_date'] not in ('', r['market_date']))
    site = json.load(open(os.path.join(HERE, '..', '..', 'data', 'breadth_history.json'), encoding='utf-8'))
    site = {r['market_date']: r['buy_signals'] for r in site['series']}
    assert all(site.get(r['market_date'], int(r['published_buys'])) == int(r['published_buys']) for r in published)


def t_same_on_every_machine():
    """C libraries disagree in the last digit of exp(). Results must not."""
    real, rng = np.exp, np.random.default_rng(5)
    seen = {'next_session': -0.09, 'five_sessions': -0.46}
    want = A.null_calibration(OBS, RET, seen, worlds=60, b=60)
    try:
        A.np.exp = lambda x: np.nextafter(real(x), np.where(rng.random(np.shape(x)) < .5, np.inf, -np.inf))
        assert A.null_calibration(OBS, RET, seen, worlds=60, b=60) == want
    finally:
        A.np.exp = real


def t_outputs_match():
    """The committed outputs are what this code produces from these inputs."""
    out = A.run()[0]
    with open(os.path.join(PKG, 'outputs', 'summary.json'), encoding='utf-8') as f:
        assert json.loads(json.dumps(out)) == json.load(f), 'outputs/summary.json is out of date'


if __name__ == '__main__':
    for name, fn in [('the registered protocol: 85 observations, block 5, as published', t_protocol),
                     ('forward returns never touch day t or earlier', t_no_lookahead),
                     ('Spearman agrees with scipy, ties included', t_spearman_matches_scipy),
                     ('block bootstrap: known error, contiguous blocks, deterministic', t_bootstrap),
                     ('inputs agree with each other and with the published site data', t_inputs_consistent),
                     ('results do not depend on the last digit of a C library', t_same_on_every_machine),
                     ('committed outputs reproduce exactly', t_outputs_match)]:
        test(name, fn)
    print(f'{passed} passed')

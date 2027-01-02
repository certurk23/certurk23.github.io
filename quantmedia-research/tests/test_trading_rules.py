"""Tests for trading-rules/. They use synthetic prices, so they need no download.

They pin the indicators against pandas, the absence of look-ahead, the cost
arithmetic and the statistics. They do not pin any result of the studies.
Run: python tests/test_trading_rules.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, '..', 'trading-rules')
sys.path.insert(0, PKG)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import rules as R  # noqa: E402
import run as X  # noqa: E402

rng = np.random.default_rng(5)
RET = rng.normal(.0003, .012, (1500, 4))
P = np.cumprod(1 + RET, axis=0)
DF = pd.DataFrame(P)


def t_indicators_match_pandas():
    assert np.allclose(R.sma(P, 50)[49:], DF.rolling(50).mean().to_numpy()[49:])
    assert np.allclose(R.ema(P, 20), DF.ewm(span=20, adjust=False).mean().to_numpy())
    assert np.allclose(R.rolling_sd(P, 20)[19:], DF.rolling(20).std().to_numpy()[19:], atol=1e-9)
    assert np.allclose(R.extreme(P, 20, np.max)[19:], DF.rolling(20).max().to_numpy()[19:])
    d = DF.diff().iloc[1:]
    n = 14                                                  # Wilder: seed with a plain mean, then ewm with alpha 1/n
    def wilder(x):
        s = x.iloc[n - 1:].copy()
        s.iloc[0] = x.iloc[:n].mean()
        return s.ewm(alpha=1 / n, adjust=False).mean()
    u, w = wilder(d.clip(lower=0)), wilder(-d.clip(upper=0))
    assert np.allclose(R.rsi(P, n)[n:], (100 * u / (u + w)).to_numpy())


def t_rsi_known_values():
    up = np.cumsum(np.ones((30, 1)), axis=0)
    assert R.rsi(up, 14)[-1, 0] == 100 and R.rsi(up[::-1], 14)[-1, 0] == 0
    assert R.rsi(np.ones((30, 1)), 14)[-1, 0] == 50


def t_no_look_ahead():
    """Changing prices after day t must not change any position up to day t + delay + 1."""
    cut = 900
    Q = P.copy()
    Q[cut + 1:] *= np.cumprod(1 + rng.normal(0, .05, Q[cut + 1:].shape), axis=0)
    for name, f in R.RULES.items():
        a, b = R.positions(f(P)), R.positions(f(Q))
        assert np.array_equal(a[:cut + 3], b[:cut + 3]), name
        assert not np.array_equal(a, b), name


def t_delay_is_one_full_day():
    s = np.zeros((6, 1), bool)
    s[1] = True
    assert R.positions(s).ravel().tolist() == [0, 0, 0, 1, 0, 0]
    assert R.positions(s, 0).ravel().tolist() == [0, 0, 1, 0, 0, 0]


def t_hold_enters_and_leaves():
    e = np.array([[0], [1], [0], [0], [1], [0]], bool)
    x = np.array([[0], [0], [0], [1], [1], [0]], bool)
    assert R.hold(e, x).ravel().tolist() == [False, True, True, False, False, False]


def t_timing_gain_identities():
    ex = RET - .0001
    always = np.ones_like(ex)
    assert abs(R.timing(always, ex, 0).mean()) < 1e-15                      # always invested earns no timing gain
    seer = (ex > 0).astype(float)
    assert R.timing(seer, ex, 0).mean() > .003                                # perfect foresight earns a lot
    pos = R.positions(R.RULES['SMA 10/50'](P))
    per = R.timing(pos, ex, 0) - R.timing(pos, ex, .0005)
    changes = np.abs(np.diff(np.vstack([pos[:1] * 0, pos]), axis=0))
    assert np.allclose(per, .0005 * changes.mean(1))


def t_random_rules_have_no_gain():
    """Positions unrelated to returns: 95% intervals should cover zero about 95% of the time."""
    hit = 0
    for k in range(60):
        g = np.random.default_rng(1000 + k)
        ex = g.normal(.0003, .01, (1200, 3))
        pos = (np.cumsum(g.normal(0, 1, (1200, 3)), axis=0) > 0).astype(float)
        e = R.estimate(R.timing(pos, ex, 0))
        hit += e['low'] <= 0 <= e['high']
    assert hit >= 51, hit


def t_bootstrap_and_holm():
    x = rng.normal(.001, .01, 2000)
    b = R.block_means(x, 1, 4000)[:, 0]
    assert abs(b.std() - .01 / np.sqrt(2000)) < 1.5e-5 and abs(b.mean() - x.mean()) < 2e-5
    assert np.allclose(R.holm([.01, .04, .03]), [.03, .06, .06]) and R.holm([.9, .8]) == [1.0, 1.0]


def t_trades_add_up():
    pos = np.array([0, 1, 1, 0, 1, 0, 0, 1], float)[:, None]
    tot = np.array([.1, .02, -.01, .5, -.03, .1, .1, .1])[:, None]
    tr = R.trades(pos, tot, tot, .001)
    assert [(a, b) for a, b, *_ in tr] == [(1, 3), (4, 5)]                    # the open trade is left out
    assert np.isclose(tr[0][3], 1.02 * .99 * .999 ** 2 - 1) and np.isclose(tr[1][3], .97 * .999 ** 2 - 1)


def t_shift_test():
    """The FFT equals shifting by hand, and a planted rule is found."""
    ex = RET - .0001
    pos = R.positions(R.RULES['Momentum 21'](P))
    g = X.all_shifts(pos, ex)
    for s in (0, 7, 800):
        assert np.isclose(g[s], 252 * R.timing(np.roll(pos, s, 0), ex, 0).mean(), atol=1e-10)
    seer = np.vstack([(ex > 0)[:-1], [[0] * 4]]).astype(float)
    g = X.all_shifts(seer * (rng.random(seer.shape) < .9), np.vstack([ex[:-1], [[0] * 4]]))
    assert g[0] > np.quantile(g[252:-252], .999)


def t_published_files_follow_the_protocol():
    """The committed results must cover the registered sample and every registered rule."""
    for name in os.listdir(os.path.join(PKG, 'outputs')):
        d = json.load(open(os.path.join(PKG, 'outputs', name)))
        assert d['test'][:2] == ['2000-01-03', '2026-10-30'], name
        if name == 'random.json':
            assert list(d['rules']) == list(R.RULES) and d['draws'] == 1000


if __name__ == '__main__':
    tests = [(k, v) for k, v in list(globals().items()) if k.startswith('t_')]
    for k, v in tests:
        v()
        print('  [ ok ]', k)
    print(f'{len(tests)} passed')

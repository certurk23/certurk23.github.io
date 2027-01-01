"""Tests for spread-decomposition/spreads.py against closed-form answers.
Run: python tests/test_spreads.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, '..', 'spread-decomposition')
sys.path.insert(0, PKG)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import spreads as S  # noqa: E402

passed = 0


def test(name, fn):
    global passed
    fn()
    passed += 1
    print('  [ ok ]', name)


def t_by_hand():
    df = pd.DataFrame({'bid': [9.98, 10.00], 'ask': [10.02, 10.04], 'trade_price': [10.02, 10.01], 'trade_sign': [1, -1]})
    r = S.compute_spreads(df, horizon=1).iloc[0]
    # Buy at 10.02 with the midpoint at 10.00, which then moves to 10.02.
    assert np.allclose([r.quoted_spread, r.effective_spread, r.realized_spread, r.price_impact], [0.04, 0.04, 0.0, 0.04])


def t_matches_theory():
    for theta, rho, h in ((0, 0, 5), (0.004, 0, 5), (0.004, 0.3, 5), (0.004, 0.3, 1)):
        s = S.compute_spreads(S.tape(theta=theta, rho=rho), horizon=h)
        e = S.expected(0.01, theta, rho, h)
        se = 2 * 0.005 * np.sqrt(h) / np.sqrt(S.N / h)
        assert abs(s.effective_spread.mean() - e['effective']) < 1e-12
        assert abs(s.realized_spread.mean() - e['realized']) < 5 * se, (theta, rho, h)
        assert abs((s.realized_spread + s.price_impact - s.effective_spread).dropna()).max() < 1e-12


def t_roll():
    assert abs(S.roll_spread(S.tape().trade_price) - 0.02) < 0.0003
    want = 2 * np.sqrt(0.01 * 0.006)
    assert abs(S.roll_spread(S.tape(theta=0.004).trade_price) - want) < 0.0003
    assert np.isnan(S.roll_spread(S.tape(theta=0.012).trade_price))      # impact beats the half-spread
    assert np.isnan(S.roll_spread(np.cumsum(np.arange(50.0))))           # a trend


def t_no_future_no_number():
    s = S.compute_spreads(S.tape(n=100), horizon=5)
    assert s.realized_spread.isna().sum() == 5 and s.realized_spread.iloc[-5:].isna().all()


def t_outputs_match():
    have = open(os.path.join(PKG, 'outputs', 'spreads.csv')).read()
    S.main()
    assert open(os.path.join(PKG, 'outputs', 'spreads.csv')).read() == have


if __name__ == '__main__':
    for name, fn in [('two trades worked by hand', t_by_hand), ('effective, realized and impact match the closed form', t_matches_theory),
                     ('Roll: right, biased and undefined where theory says so', t_roll), ('no future midpoint, no realized spread', t_no_future_no_number),
                     ('committed output reproduces exactly', t_outputs_match)]:
        test(name, fn)
    print(f'{passed} passed')

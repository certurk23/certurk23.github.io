#!/usr/bin/env python3
"""The scan stage on synthetic price frames. Needs numpy and pandas, no network.

Each test rebuilds a condition the live feed has produced, so the two faults of
2026 (a stale bar under a new date, a partial bar scored as a close) stay fixed.

    python scripts/test_scan.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np            # noqa: E402
import pandas as pd           # noqa: E402

import daily_update as P      # noqa: E402
import qm_config as C         # noqa: E402

DAYS = pd.DatetimeIndex(C.trading_days('2025-11-03', '2026-12-16'))
T1, T0 = '2026-12-15', '2026-12-14'


def frame(seed=7):
    """A full universe of random walks in the shape yfinance returns."""
    rng = np.random.default_rng(seed)
    n, k = len(DAYS), len(P.TICKERS)
    close = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, (n, k)), axis=0))
    wide = np.abs(rng.normal(0, 0.006, (n, k))) + 0.004
    parts = {'Close': close, 'High': close * (1 + wide), 'Low': close * (1 - wide), 'Open': close,
             'Volume': rng.integers(1_000_000, 9_000_000, (n, k)).astype(float)}
    return pd.concat({f: pd.DataFrame(v, index=DAYS, columns=P.TICKERS) for f, v in parts.items()}, axis=1)


RAW = frame()
UPTO = RAW[RAW.index <= T1]
passed = 0


def ok(name, cond, detail=''):
    global passed
    assert cond, f'{name} {detail}'
    passed += 1
    print('  [ ok ]', name)


rows, excluded = P.scan_session(UPTO, T1)
by = {r['s']: r for r in rows}
ok('a complete session scores the whole list', len(rows) == P.UNIVERSE_N and not excluded)
ok('the score is the production scorer on that session', all(
    by[s]['sc'] == P.score_ticker(UPTO.xs(s, level=1, axis=1)[lambda d: d.index >= pd.Timestamp(T1) - pd.DateOffset(years=1)])[0] for s in ('AAPL', 'F', 'NEM')))

# 16 nights in 2026: the feed had a row for the new date, with empty cells.
stale = UPTO.copy()
late = P.TICKERS[:40]
stale.loc[T1, (slice(None), late)] = np.nan
rows, excluded = P.scan_session(stale, T1)
ok('a name still on the previous bar is excluded, not scored under the new date',
   len(rows) == P.UNIVERSE_N - 40 and all(x['reason'] == 'stale_bar' and x['last_bar'] == T0 for x in excluded))

waits, calls = [], []


def feed(frames):
    it = iter(frames)
    def get(session):
        calls.append(session)
        return next(it)
    return get


try:
    P.compute_quantum_signals(T1, feed([stale] * 3), waits.append)
    raised = ''
except P.FetchError as e:
    raised = str(e)
ok('too many stale names: nothing is published, and the reason is stated', '40 still on an earlier bar' in raised and '140/180' in raised, raised)
ok('it retried a bounded number of times, waiting in between', len(calls) == P.MAX_ATTEMPTS and len(waits) == P.MAX_ATTEMPTS - 1)
payload, _ = P.compute_quantum_signals(T1, feed([stale, UPTO]), lambda s: None)
ok('the feed catching up on a retry publishes normally', payload['market_date'] == T1 and payload['coverage_pct'] == 100.0)

# 2 and 15 December 2026: a partial bar for the next session in the download.
partial = RAW.copy()
partial.loc['2026-12-16'] = partial.loc['2026-12-16'] * 1.3
rows2, _ = P.scan_session(partial, T1)
ok('a partial bar after the session cannot change any score', {r['s']: (r['sc'], r['p']) for r in rows2} == {s: (r['sc'], r['p']) for s, r in by.items()})

few = UPTO.copy()
few.loc[DAYS[:-30], (slice(None), 'F')] = np.nan
few = few.drop(columns=[c for c in few.columns if c[1] == 'CFLT'])
_, excluded = P.scan_session(few, T1)
ok('short history and no data are told apart', {x['s']: x['reason'] for x in excluded} == {'F': 'short_history', 'CFLT': 'no_data'})

audit = {'rows': [{'market_date': d, 'status': 'verified'} for d in ('2026-12-11', T1)]}
gaps = P.repair_missing(audit, UPTO, T1)
row = next(r for r in audit['rows'] if r['market_date'] == T0)
want = sum(r['d'] == 'BUY' for r in P.scan_session(UPTO, T0)[0])
ok('a missed session is recomputed on its own closing bar and labelled', gaps == [T0] and row['status'] == 'missing'
   and row['published_buys'] is None and row['recomputed_buys'] == want)
print(f'{passed} passed')

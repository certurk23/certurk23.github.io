"""The 30 checks behind the daily scan, one by one.

The production scorer returns only a total. This script writes out each check
separately, proves on every stock-day that the 30 answers add up to the
production score, and measures how often each check passes and how much the
checks repeat one another.

    python anatomy.py            needs the network (yfinance); writes outputs/

"Effective number of checks" is the participation ratio of the correlation
matrix of the 30 pass/fail series, (sum of eigenvalues)^2 / sum of squares. It is
30 if the checks were unrelated and 1 if they always agreed.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, 'outputs')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
FIRST, LAST = '2026-08-17', '2026-12-31'

CHECKS = [
    ('Trend', 'Close above its 5-day average'), ('Trend', 'Close above its 10-day average'),
    ('Trend', 'Close above its 20-day average'), ('Trend', 'Close above its 50-day average'),
    ('Trend', '5-day average above 10-day'), ('Trend', '10-day average above 20-day'),
    ('Trend', '20-day average above 50-day'), ('Trend', '12-day EMA above 26-day EMA'),
    ('Trend', 'MACD above zero'), ('Trend', 'MACD above its 9-day signal line'),
    ('Momentum', 'RSI(14) between 35 and 65'), ('Momentum', 'RSI(7) above RSI(14)'),
    ('Momentum', 'RSI(21) above 45'), ('Momentum', 'RSI(14) crossed up through 40 today'),
    ('Bollinger', 'Close above the lower band'), ('Bollinger', 'Close below the upper band'),
    ('Bollinger', 'Below the lower band two days ago, above it now'),
    ('Volume', 'Volume above its 20-day average'), ('Volume', '5-day average volume above 20-day'),
    ('Volume', 'More volume on up days than down days, last 5'),
    ('Rate of change', '5-day return above 0%'), ('Rate of change', '10-day return above -3%'),
    ('Rate of change', '20-day return above -8%'), ('Rate of change', '5-day return below 15%'),
    ('52-week range', 'Between 20% and 80% of the range'), ('52-week range', 'Above 30% of the range'),
    ('Stochastic', '%K(14) above 20'), ('Stochastic', '%K above its 3-day average'),
    ('Volatility', 'ATR(14) below 5% of price'), ('Volatility', 'ATR(14) above 0.5% of price'),
]


def checks(df):
    """The 30 answers for the last bar of `df`, in the order of CHECKS."""
    import daily_update as P
    import pandas as pd
    c, v, h, lo = df['Close'], df['Volume'], df['High'], df['Low']
    x = lambda s: float(s.iloc[-1])
    last = x(c)
    m = {n: c.rolling(n).mean() for n in (5, 10, 20, 50)}
    e12, e26 = c.ewm(span=12).mean(), c.ewm(span=26).mean()
    macd = e12 - e26
    r7, r14, r21 = (P.compute_rsi(c, n) for n in (7, 14, 21))
    sd = c.rolling(20).std()
    low, up = m[20] - 2 * sd, m[20] + 2 * sd
    v20, v5, rose = v.rolling(20).mean(), v.rolling(5).mean(), (c.diff() > 0).astype(int)
    roc = lambda n: (last / float(c.iloc[-1 - n]) - 1) * 100
    win = min(252, len(df))
    hi52, lo52 = x(h.rolling(win).max()), x(lo.rolling(win).min())
    pos = (last - lo52) / (hi52 - lo52) if hi52 > lo52 else float('nan')
    rng = (h.rolling(14).max() - lo.rolling(14).min()).replace(0, float('nan'))
    k = (c - lo.rolling(14).min()) / rng * 100
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    atr = x(tr.rolling(14).mean()) / last
    return [bool(b) for b in (
        last > x(m[5]), last > x(m[10]), last > x(m[20]), last > x(m[50]),
        x(m[5]) > x(m[10]), x(m[10]) > x(m[20]), x(m[20]) > x(m[50]), x(e12) > x(e26),
        x(macd) > 0, x(macd) > x(macd.ewm(span=9).mean()),
        35 < x(r14) < 65, x(r7) > x(r14), x(r21) > 45, float(r14.iloc[-2]) < 40 < x(r14),
        last > x(low), last < x(up), float(c.iloc[-3]) < float(low.iloc[-3]) and last > x(low),
        x(v) > x(v20), x(v5) > x(v20), x((v * rose).rolling(5).mean()) > x((v * (1 - rose)).rolling(5).mean()),
        roc(5) > 0, roc(10) > -3, roc(20) > -8, roc(5) < 15,
        0.20 < pos < 0.80, pos > 0.30, x(k) > 20, x(k) > x(k.rolling(3).mean()),
        atr < 0.05, atr > 0.005)]


def _work(task):
    import daily_update as P
    import pandas as pd
    sym, days, df = task
    rows = []
    for d in days:
        end = pd.Timestamp(d)
        w = df[(df.index <= end) & (df.index >= end - pd.DateOffset(years=1))]
        if len(w) < P.MIN_SESSIONS or w.index[-1] != end:
            continue
        a = checks(w)
        assert sum(a) == P.score_ticker(w)[0], (sym, d, sum(a), P.score_ticker(w)[0])
        rows.append(a)
    return rows


def main():
    import daily_update as P
    import numpy as np
    import qm_config as C
    import yfinance as yf
    assert len(CHECKS) == C.ENGINE['n_signals']
    raw = yf.download(P.TICKERS, start='2025-07-01', end='2027-01-01', auto_adjust=True, progress=False, threads=8)
    days = C.trading_days(FIRST, LAST)
    tasks = []
    for s in P.TICKERS:
        try:
            tasks.append((s, days, P.frame_for(raw, s).dropna()))
        except KeyError:
            pass
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        A = np.array([r for rows in ex.map(_work, tasks, chunksize=6) for r in rows], dtype=float)
    score = A.sum(axis=1)
    buy = score >= C.ENGINE['confluence_min']
    live = A.std(axis=0) > 0
    R = np.corrcoef(A[:, live].T)
    ev = np.linalg.eigvalsh(R)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'check_rates.csv'), 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['check', 'family', 'description', 'passes_pct', 'passes_when_buy_pct', 'passes_when_not_buy_pct'])
        for i, (fam, name) in enumerate(CHECKS):
            w.writerow([i + 1, fam, name, *(f'{100 * v:.1f}' for v in (A[:, i].mean(), A[buy, i].mean(), A[~buy, i].mean()))])
    out = {'first_session': FIRST, 'last_session': LAST, 'sessions': len(days), 'stock_days': int(len(A)),
           'checks_sum_to_production_score_on_every_stock_day': True,
           'buy_share_pct': round(100 * float(buy.mean()), 1), 'mean_score': round(float(score.mean()), 2),
           'checks_passing_over_90pct': int((A.mean(axis=0) > 0.9).sum()), 'checks_passing_under_10pct': int((A.mean(axis=0) < 0.1).sum()),
           'effective_number_of_checks': round(float(ev.sum() ** 2 / (ev ** 2).sum()), 1),
           'variance_in_first_component_pct': round(100 * float(ev[-1] / ev.sum()), 1)}
    with open(os.path.join(OUT, 'summary.json'), 'w', newline='\n') as f:
        json.dump(out, f, indent=1)
        f.write('\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()

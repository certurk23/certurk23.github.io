"""Derive the study inputs. Needs the network, git history, pandas and yfinance.

analysis.py does NOT need this script: it reads the committed files in inputs/.
This is here so the derivation itself can be checked.

What it does
  1. Reads every scan ever committed (data/quantum_signals.json in git history).
     The last scan committed for a market_date is the observation the site showed.
  2. Downloads daily bars for the scan universe and the S&P 500 from the same
     source the pipeline uses.
  3. Dates each scan. A published row carries the name's one-day change; matching
     that change against the true daily changes identifies the bar it came from.
  4. Re-scores every session with the production scorer, imported unmodified from
     scripts/daily_update.py, so each published count has an independent check.

Status assigned to each observation
  verified   at least 90% of names carry the bar of the stamped session
  partial    the stamped session is the most common bar, but below 90% of names
  prior_bar  most names carry an EARLIER session's bar than the stamp says
  intraday   the names match no completed bar: the market was open at scan time
  missing    the exchange held the session and nothing was published

Run:  python build_inputs.py [--seed-site-data]
"""
from __future__ import annotations

import collections
import csv
import datetime
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
INPUTS = os.path.join(HERE, 'inputs')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

GIT = os.environ.get('GIT_EXE', 'git')
FIRST, LAST = '2026-08-17', '2026-12-30'
VERIFIED_SHARE = 0.90
CHANGE_TOLERANCE = 0.011          # published changes are rounded to 0.01


def git(*args) -> str:
    return subprocess.run([GIT, '-C', ROOT, *args], check=True,
                          capture_output=True).stdout.decode('utf-8')


def published_scans() -> dict:
    """market_date -> the last scan committed under that date."""
    out = {}
    for sha in git('log', '--reverse', '--since=2026-08-14', '--format=%h', 'HEAD',
                   '--', 'data/quantum_signals.json').split():
        j = json.loads(git('show', f'{sha}:data/quantum_signals.json'))
        if FIRST <= (j.get('market_date') or '') <= LAST:
            out[j['market_date']] = j
    return out


def _rescore(task):
    """Worker: (ticker, sessions, frame) -> {session: (score, change %)}."""
    import daily_update as P
    import pandas as pd
    sym, sessions, df = task
    out = {}
    for d in sessions:
        end = pd.Timestamp(d)
        w = df[(df.index <= end) & (df.index >= end - pd.DateOffset(years=1))]
        if len(w) >= P.MIN_SESSIONS and w.index[-1] == end:
            c = w['Close']
            out[d] = (int(P.score_ticker(w)[0]),
                      round((float(c.iloc[-1]) / float(c.iloc[-2]) - 1) * 100, 2))
    return sym, out


def main() -> int:
    import daily_update as P
    import qm_config as C
    import yfinance as yf

    scans = published_scans()
    raw = yf.download(P.TICKERS, start='2025-07-01', end='2027-01-01',
                      auto_adjust=True, progress=False, threads=8)
    spx = yf.download('^GSPC', start='2026-08-01', end='2027-01-01',
                      auto_adjust=False, progress=False)['Close'].squeeze().dropna()
    sessions = C.trading_days('2026-08-07', '2026-12-31')
    tasks = []
    for sym in P.TICKERS:
        try:
            tasks.append((sym, sessions, P.frame_for(raw, sym).dropna()))
        except KeyError:
            print('no history for', sym)
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        scored = dict(ex.map(_rescore, tasks, chunksize=6))

    rows = []
    for d in C.trading_days(FIRST, LAST):
        true = {s: v[d] for s, v in scored.items() if d in v}
        re_n = sum(sc >= C.ENGINE['confluence_min'] for sc, _ in true.values())
        row = {'market_date': d, 'status': 'missing', 'published_pct': '',
               'published_buys': '', 'scored': len(true), 'scanned_at': '',
               'bar_date': '', 'current_bar_pct': '', 'recomputed_buys': re_n,
               'recomputed_pct': round(100 * re_n / len(true), 1)}
        j = scans.get(d)
        if j:
            back = [x for x in sessions if x <= d][-6:]
            votes = collections.Counter()
            for r in j['signals']:
                hit = [x for x in back if x in scored.get(r['s'], {})
                       and abs(scored[r['s']][x][1] - r['chg']) <= CHANGE_TOLERANCE]
                votes[hit[0] if len(hit) == 1 else 'ambiguous' if hit else 'none'] += 1
            top, n = votes.most_common(1)[0]
            share = n / len(j['signals'])
            status = ('intraday' if top == 'none' else 'prior_bar' if top != d
                      else 'verified' if share >= VERIFIED_SHARE else 'partial')
            row.update(status=status, published_buys=j['buy_count'],
                       published_pct=round(100 * j['buy_count'] / j['total_count'], 1),
                       scored=j['total_count'], scanned_at=j['updated'],
                       bar_date='' if top == 'none' else top,
                       current_bar_pct=round(100 * votes.get(d, 0) / len(j['signals']), 1))
        rows.append(row)

    os.makedirs(INPUTS, exist_ok=True)
    with open(os.path.join(INPUTS, 'observations.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    ret = (spx / spx.shift(1) - 1).dropna() * 100
    with open(os.path.join(INPUTS, 'spx_returns.csv'), 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['session', 'close_to_close_return_pct'])
        w.writerows((str(i.date()), f'{v:.4f}') for i, v in ret.items()
                    if FIRST <= str(i.date()))
    buys = {d: sorted(r['s'] for r in j['signals'] if r['d'] == 'BUY')
            for d, j in sorted(scans.items())}
    with open(os.path.join(INPUTS, 'buy_lists.json'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(f'"{d}": {json.dumps(v)}' for d, v in buys.items()) + '\n}\n')
    print(collections.Counter(r['status'] for r in rows))

    if '--seed-site-data' in sys.argv:
        num = lambda v: None if v == '' else v
        audit = [{'market_date': r['market_date'], 'status': r['status'],
                  'published_buys': num(r['published_buys']), 'published_pct': num(r['published_pct']),
                  'scored': r['scored'], 'bar_date': num(r['bar_date']),
                  'current_bar_pct': num(r['current_bar_pct']), 'scanned_at': num(r['scanned_at']),
                  'recomputed_buys': r['recomputed_buys'], 'recomputed_pct': r['recomputed_pct']}
                 for r in rows]
        now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        P.write_json(P.AUDIT_REL, {
            'metric': 'QuantMedia Signal Breadth - observation audit',
            'statuses': {
                'verified': 'Scored on the bar of the stamped session.',
                'partial': 'Between 10% and 50% of names were still on an earlier bar.',
                'prior_bar': 'Most names were scored on an earlier session than the stamp says.',
                'intraday': 'Scored while the market was open; not a closing reading.',
                'missing': 'The exchange held the session and nothing was published.'},
            'note': ('published_* is what the site showed at the time. recomputed_* was '
                     'calculated later with the same scorer on the completed bar, and is '
                     'never copied into breadth_history.json.'),
            'updated_at': now, 'rows': audit})
        P.write_json(P.BUYS_REL, {
            'metric': 'QuantMedia BUY list by session, as published',
            'note': 'See data/breadth_audit.json for sessions whose stamp was wrong.',
            'updated_at': now, 'sessions': buys})
        print('seeded', P.AUDIT_REL, P.BUYS_REL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

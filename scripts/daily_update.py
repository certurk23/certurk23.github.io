#!/usr/bin/env python3
"""
QuantMedia Daily Update Pipeline
=================================
Runs after each US close via GitHub Actions (.github/workflows/daily-update.yml),
with two scheduled retries. A run that finds the latest session already
published exits without touching a file, so the retries are free.

What it produces
----------------
  data/quantum_signals.json            The latest scan, one row per scored name
  data/signal_breadth.json             Signal Breadth reading
  data/sector_confluence.json          Sector Confluence reading
  data/breadth_history.json            Breadth series EXACTLY as published
  data/breadth_audit.json              Which bars each observation used, and the
                                       recomputed value where one was wrong
  data/sector_confluence_history.json  Sector series
  data/buy_history.json                BUY list per published session
  data/*.csv                           Downloadable copies (derived values only)
  data/status.json                     Freshness ledger
  data/signal_config.json              Published engine parameters (from ENGINE)
  HTML                                 Server-rendered readings (render_data.py)

Rules (do not regress these)
----------------------------
1. A scan is stamped with the last SETTLED exchange session, taken from the
   trading calendar - never from the calendar date and never from the newest
   row in the download. Bars after that session are discarded before scoring.
2. A name is scored only if its own last bar IS that session. Otherwise it is
   excluded with a reason. Below C.MIN_BAR_COVERAGE nothing is published.
3. A failed scan never blanks anything: the previous scan stays, under its own
   date, and data/status.json says how far behind it is.
4. A session that was never scanned is never written into breadth_history.json.
   It can be recomputed later, and then lives in breadth_audit.json, labelled.
5. Files are written to a temporary name and renamed, so a killed run cannot
   leave half a JSON file behind. The commit makes the set atomic.

Signal engine (the single source of truth for all site copy)
------------------------------------------------------------
  Universe    180 liquid US-listed equities, hand-maintained, not an index.
  Eligibility >= 60 completed daily bars in the trailing year, the last of which
              is the session being scored.
  Signals     30 binary technical checks per ticker (see score_ticker).
  Decision    score >= 22 -> BUY, otherwise WATCH.
  Levels      stop = close - 2.0 x ATR(14); target = close + 1.5 x ATR(14).
"""

import datetime
import json
import os
import random
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qm_config as C

# Heavy dependencies are optional at import time so the stdlib-only test
# harness can import this module before they are installed.
try:
    import numpy as np
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

try:
    import yfinance as yf
    HAS_YF = HAS_PANDAS
except ImportError:
    HAS_YF = False

# ---- Config -----------------------------------------------------------------
ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, 'data')
NOW_UTC  = datetime.datetime.now(datetime.timezone.utc)
NOW_ISO  = NOW_UTC.strftime('%Y-%m-%dT%H:%M:%SZ')

# Identifies this run end-to-end: the Actions run id in CI, a timestamp locally.
RUN_ID = (os.environ.get('GITHUB_RUN_ID')
          or NOW_UTC.strftime('local-%Y%m%dT%H%M%SZ'))

SESSION_DATE = C.last_completed_session(NOW_UTC)

CONFLUENCE_MIN = C.ENGINE['confluence_min']
N_SIGNALS      = C.ENGINE['n_signals']
MIN_SESSIONS   = C.ENGINE['min_sessions']
HOLD_DAYS      = C.ENGINE['hold_days']
STOP_ATR       = C.ENGINE['stop_atr']
TARGET_ATR     = C.ENGINE['target_atr']

ERRORS = []      # human-readable stage failures, surfaced in status.json
STATUS = {}      # per-source outcome: fresh | preserved | unavailable


def stage_error(stage, exc):
    msg = f"{stage}: {exc}"
    ERRORS.append(msg)
    print(f"  ERROR  {msg}")


class FetchError(Exception):
    """Raised when a payload is missing, malformed, or fails validation."""


# 180 liquid US-listed equities. Curated for data completeness and continuous
# quotation, not index membership - several names are not S&P 500 constituents.
TICKERS = [
    'AAPL','MSFT','NVDA','AMZN','META','GOOGL','GOOG','BRK-B','LLY','JPM',
    'V','XOM','UNH','TSLA','MA','JNJ','PG','AVGO','HD','MRK',
    'COST','ABBV','CVX','BAC','ORCL','CRM','AMD','KO','PEP','WMT',
    'MCD','CSCO','TMO','ACN','ABT','IBM','MS','WFC','ADBE','NFLX',
    'GS','INTC','QCOM','DHR','UPS','CAT','LMT','SYK','AMGN','SPGI',
    'RTX','NEE','HON','BLK','T','VZ','DE','AXP','TJX','INTU',
    'PFE','BKNG','MDT','CB','GILD','C','MMM','USB','MO','AON',
    'CL','DUK','NSC','ITW','CME','APD','SHW','SO','GM','F',
    'ELV','CI','HUM','CVS','MCK','AIG','PNC','TGT','NKE','LOW',
    'SBUX','FDX','GE','ETN','ZTS','NOW','REGN','ISRG','VRTX',
    'PANW','SNPS','CDNS','KLAC','LRCX','AMAT','MU','MRVL','ADI','TXN',
    'PYPL','COIN','HOOD','SOFI','NU','AFRM','UPST','MDB','NET',
    'ZS','OKTA','CRWD','S','DDOG','SNOW','PLTR','AI','GTLB','CFLT',
    'ON','WOLF','ENPH','FSLR','RUN','ARRY','SEDG','CSIQ',
    'BA','LHX','GD','NOC','HII','TDG','HEI','TXT','AXON',
    'OXY','PSX','VLO','MPC','HAL','SLB','BKR','DVN','FANG',
    'FCX','NEM','GOLD','AEM','WPM','KGC','AGI','APH',
    'ECL','EMR','ROK','PH','IR','AME','ROP','FTV','OTIS','CARR',
    'BX','KKR','APO','ARES','CG','BAM','TPG','HLNE',
]
TICKERS = list(dict.fromkeys(TICKERS))
UNIVERSE_N = len(TICKERS)


# ---- I/O helpers ------------------------------------------------------------
def read_file(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return f.read()


def write_file(rel, content):
    """Write to a sibling temp file, then rename over the target."""
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)
    os.replace(tmp, path)


def read_json(rel, default=None):
    """Load a previously published snapshot (last-known-good)."""
    try:
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def write_json(rel, payload):
    write_file(rel, json.dumps(payload, separators=(',', ':'), ensure_ascii=False))


MAX_ATTEMPTS = 3          # bounded on purpose: never retry indefinitely
RETRY_WAIT = (60, 240)    # seconds between download attempts, plus jitter


def _sleep_for(attempt):
    base = RETRY_WAIT[min(attempt - 1, len(RETRY_WAIT) - 1)]
    return base + random.uniform(0, base * 0.25)


def yf_download(tickers, **kw):
    """yfinance wrapper that survives signature drift between major versions.

    yfinance tracks an undocumented endpoint and its own API moves too; an
    unexpected keyword should degrade to a plain call rather than take the
    whole scan down.
    """
    try:
        return yf.download(tickers, **kw)
    except TypeError as e:
        print(f"    yfinance rejected a kwarg ({e}); retrying minimally")
        minimal = {k: v for k, v in kw.items() if k in ('period', 'auto_adjust')}
        return yf.download(tickers, **minimal)


def frame_for(raw, sym):
    """Extract one ticker's OHLCV frame from a multi-ticker download.

    Column layout differs by version and by single/multi ticker: it may be a
    MultiIndex with the ticker on level 1 (Price, Ticker) or level 0, or a
    plain frame for a single ticker. Try each rather than assuming.
    """
    if not isinstance(raw.columns, pd.MultiIndex):
        return raw
    for level in (1, 0):
        try:
            if sym in raw.columns.get_level_values(level):
                return raw.xs(sym, level=level, axis=1)
        except (KeyError, IndexError):
            continue
    raise KeyError(sym)


def _num(v):
    """Strict finite-number coercion. Rejects bools, NaN, inf, and strings."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if v != v or v in (float('inf'), float('-inf')):
        return None
    return float(v)


# ---- Scoring ----------------------------------------------------------------
def compute_rsi(s, period=14):
    d = s.diff()
    ag = d.clip(lower=0).ewm(com=period - 1, min_periods=period).mean()
    al = (-d).clip(lower=0).ewm(com=period - 1, min_periods=period).mean()
    return 100 - 100 / (1 + ag / al.replace(0, float('nan')))


def score_ticker(df):
    """Score against 30 binary technical checks -> (score, 'BUY'|'WATCH')."""
    c, v, h, l = df['Close'], df['Volume'], df['High'], df['Low']
    sc = 0
    last = float(c.iloc[-1])

    # Trend / moving averages (10)
    sma5, sma10 = c.rolling(5).mean(), c.rolling(10).mean()
    sma20, sma50 = c.rolling(20).mean(), c.rolling(50).mean()
    ema12, ema26 = c.ewm(span=12).mean(), c.ewm(span=26).mean()
    macd = ema12 - ema26
    msig = macd.ewm(span=9).mean()
    if last > sma5.iloc[-1]:             sc += 1
    if last > sma10.iloc[-1]:            sc += 1
    if last > sma20.iloc[-1]:            sc += 1
    if last > sma50.iloc[-1]:            sc += 1
    if sma5.iloc[-1] > sma10.iloc[-1]:   sc += 1
    if sma10.iloc[-1] > sma20.iloc[-1]:  sc += 1
    if sma20.iloc[-1] > sma50.iloc[-1]:  sc += 1
    if ema12.iloc[-1] > ema26.iloc[-1]:  sc += 1
    if macd.iloc[-1] > 0:                sc += 1
    if macd.iloc[-1] > msig.iloc[-1]:    sc += 1

    # Momentum oscillators (4)
    r7, r14, r21 = compute_rsi(c, 7), compute_rsi(c, 14), compute_rsi(c, 21)
    r14v = float(r14.iloc[-1])
    if 35 < r14v < 65:                   sc += 1
    if r7.iloc[-1] > r14.iloc[-1]:       sc += 1
    if r21.iloc[-1] > 45:                sc += 1
    if float(r14.iloc[-2]) < 40 < r14v:  sc += 1

    # Bollinger Bands (3)
    sd20 = c.rolling(20).std()
    bb_lo, bb_hi = sma20 - 2 * sd20, sma20 + 2 * sd20
    if last > bb_lo.iloc[-1]:            sc += 1
    if last < bb_hi.iloc[-1]:            sc += 1
    if float(c.iloc[-3]) < float(bb_lo.iloc[-3]) and last > float(bb_lo.iloc[-1]):
        sc += 1

    # Volume (3)
    vol20, vol5 = v.rolling(20).mean(), v.rolling(5).mean()
    up = (c.diff() > 0).astype(int)
    if float(v.iloc[-1]) > float(vol20.iloc[-1]):     sc += 1
    if float(vol5.iloc[-1]) > float(vol20.iloc[-1]):  sc += 1
    if float((v * up).rolling(5).mean().iloc[-1]) > \
       float((v * (1 - up)).rolling(5).mean().iloc[-1]):
        sc += 1

    # Rate of change (4)
    roc5 = float((c.iloc[-1] / c.iloc[-6] - 1) * 100)
    roc10 = float((c.iloc[-1] / c.iloc[-11] - 1) * 100)
    roc20 = float((c.iloc[-1] / c.iloc[-21] - 1) * 100)
    if roc5 > 0:    sc += 1
    if roc10 > -3:  sc += 1
    if roc20 > -8:  sc += 1
    if roc5 < 15:   sc += 1

    # 52-week position (2)
    win = min(252, len(df))
    hi52 = float(h.rolling(win).max().iloc[-1])
    lo52 = float(l.rolling(win).min().iloc[-1])
    rng = hi52 - lo52
    if rng > 0:
        pos = (last - lo52) / rng
        if 0.20 < pos < 0.80:  sc += 1
        if pos > 0.30:         sc += 1

    # Stochastic (2)
    denom = (h.rolling(14).max() - l.rolling(14).min()).replace(0, float('nan'))
    sk = (c - l.rolling(14).min()) / denom * 100
    sd = sk.rolling(3).mean()
    if float(sk.iloc[-1]) > 20:                 sc += 1
    if float(sk.iloc[-1]) > float(sd.iloc[-1]): sc += 1

    # Volatility regime (2)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atrp = float(tr.rolling(14).mean().iloc[-1]) / last if last > 0 else 1
    if atrp < 0.05:   sc += 1
    if atrp > 0.005:  sc += 1

    return sc, ('BUY' if sc >= CONFLUENCE_MIN else 'WATCH')


# ---- Scan -------------------------------------------------------------------
def download_universe(session):
    """One frame covering the trailing year of `session` plus enough extra to
    recompute a recently missed session on its own trailing year."""
    if not HAS_YF:
        raise FetchError('yfinance/pandas not installed')
    start = (pd.Timestamp(session) - pd.DateOffset(years=1, days=25)).date()
    end = pd.Timestamp(session).date() + datetime.timedelta(days=1)
    return yf_download(TICKERS, start=str(start), end=str(end),
                       auto_adjust=True, progress=False, threads=True)


def bars_for(raw, sym, session):
    """Completed bars for `sym` in the year ending at `session`.

    Rows after `session` are dropped HERE, before anything is scored: during
    market hours the newest row is a partial bar, and scoring it is what put an
    intraday reading into the series on 2 December 2026.
    """
    df = frame_for(raw, sym).dropna()
    idx = df.index.tz_localize(None) if df.index.tz is not None else df.index
    end = pd.Timestamp(session)
    keep = (idx.normalize() <= end) & (idx.normalize() >= end - pd.DateOffset(years=1))
    return df[keep]


def scan_session(raw, session):
    """Score every name whose last completed bar is `session`.

    Returns (rows, excluded). `excluded` names each unscored ticker and why:
      no_data        the feed returned nothing usable
      short_history  fewer than MIN_SESSIONS completed bars
      stale_bar      history is fine but the bar for `session` is not there
      error          scoring raised (recorded, never swallowed)
    """
    rows, excluded = [], []
    want = pd.Timestamp(session).date()
    for sym in TICKERS:
        try:
            df = bars_for(raw, sym, session)
        except KeyError:
            excluded.append({'s': sym, 'reason': 'no_data'})
            continue
        if not len(df):
            excluded.append({'s': sym, 'reason': 'no_data'})
            continue
        if df.index[-1].date() != want:
            excluded.append({'s': sym, 'reason': 'stale_bar',
                             'last_bar': str(df.index[-1].date())})
            continue
        if len(df) < MIN_SESSIONS:
            excluded.append({'s': sym, 'reason': 'short_history'})
            continue
        try:
            rows.append(score_row(sym, df))
        except Exception as e:
            excluded.append({'s': sym, 'reason': 'error',
                             'detail': type(e).__name__})
    rows.sort(key=lambda x: (0 if x['d'] == 'BUY' else 1, -x['sc'], x['s']))
    return rows, excluded


def score_row(sym, df):
    sc, direction = score_ticker(df)
    close = float(df['Close'].iloc[-1])
    prev = float(df['Close'].iloc[-2])
    chg = round((close / prev - 1) * 100, 2) if prev > 0 else 0.0
    rsi14 = float(compute_rsi(df['Close'], 14).iloc[-1])
    ret22 = float((close / float(df['Close'].iloc[-22]) - 1) * 100) \
        if len(df) > 22 else 0.0
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift()).abs(),
        (df['Low'] - df['Close'].shift()).abs(),
    ], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    # Share of overlapping 20-session forward windows in the sampled history
    # that closed higher. A base rate for the name, NOT a strategy win rate and
    # NOT a backtest of these signals.
    fwd = df['Close'].pct_change(20).shift(-20).dropna()
    up20 = round(float((fwd > 0).mean() * 100), 1) if len(fwd) else None
    return {
        's': sym,
        'p': round(close, 2),
        'chg': chg,
        'r': round(rsi14, 1) if rsi14 == rsi14 else None,
        'r22': round(ret22, 1),
        'sc': sc,
        'd': direction,
        'e': round(close, 2),
        'sl': round(close - STOP_ATR * atr, 2),
        'tp': round(close + TARGET_ATR * atr, 2),
        'up20': up20,
    }


def coverage(rows):
    return len(rows) / UNIVERSE_N


def compute_quantum_signals(session=None, download=None, sleep=time.sleep):
    """Scan `session` and return (payload, raw_frame).

    Raises FetchError when the scan is not fit to publish. The caller then
    keeps the previous scan, and the next scheduled attempt tries again.
    """
    session = str(session or SESSION_DATE)
    download = download or download_universe
    last_err = 'no data'
    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = None
        try:
            print(f"  Downloading {UNIVERSE_N} tickers (attempt {attempt})...")
            raw = download(session)
        except FetchError:
            raise
        except Exception as e:
            last_err = f'{type(e).__name__}: {e}'
        if raw is not None and len(raw):
            rows, excluded = scan_session(raw, session)
            cov = coverage(rows)
            if cov >= C.MIN_BAR_COVERAGE:
                return build_payload(session, rows, excluded), raw
            stale = sum(x['reason'] == 'stale_bar' for x in excluded)
            last_err = (f'only {len(rows)}/{UNIVERSE_N} names have a completed '
                        f'bar for {session} ({stale} still on an earlier bar); '
                        f'need {C.MIN_BAR_COVERAGE:.0%}')
        elif raw is not None:
            last_err = 'empty frame'
        if attempt < MAX_ATTEMPTS:
            wait = _sleep_for(attempt)
            print(f"    {last_err}; retrying in {wait:.0f}s")
            sleep(wait)
    raise FetchError(last_err)


def build_payload(session, rows, excluded):
    buys = [r for r in rows if r['d'] == 'BUY']
    scores = sorted(r['sc'] for r in rows)
    print(f"  Signals: {len(buys)} BUY / {len(rows)} scored "
          f"({len(excluded)} excluded) for {session}")
    return {
        'updated': NOW_ISO,
        'methodology_version': C.METHODOLOGY_VERSION,
        'market_date': session,
        'engine': {
            'universe': UNIVERSE_N,
            'scored': len(rows),
            'skipped': len(excluded),
            'n_signals': N_SIGNALS,
            'confluence_min': CONFLUENCE_MIN,
            'min_sessions': MIN_SESSIONS,
            'hold_days': HOLD_DAYS,
            'stop_atr': STOP_ATR,
            'target_atr': TARGET_ATR,
        },
        'coverage_pct': round(100 * len(rows) / UNIVERSE_N, 1),
        'excluded': excluded,
        'buy_count': len(buys),
        'total_count': len(rows),
        'median_score': int(np.median(scores)) if scores else 0,
        'max_score': int(max(scores)) if scores else 0,
        'signals': rows,
    }


# ---- Proprietary metrics ----------------------------------------------------
# Derived entirely from the scan the pipeline just produced. These are the only
# figures on the site that originate here rather than being sourced from a data
# vendor, so they are computed once, published as JSON, and rendered into the
# index pages as static HTML.
#
# Deliberately NOT built: an order-flow toxicity (VPIN) index and a slippage
# stress index. Both need tick/quote data the pipeline does not collect. There
# is no defensible way to compute them from end-of-day OHLCV, so they are
# absent rather than approximated.

# Descriptive bands on breadth. This is a restatement of one number, not a
# forecast and not a validated regime model - the labels exist so a reader has
# a consistent vocabulary, and the thresholds are published so anyone can
# disagree with them.
BREADTH_BANDS = [
    (60.0, 'Broad participation',
     'A majority of the universe clears the threshold. Trend-following '
     'signals are least selective in this state.'),
    (40.0, 'Mixed participation',
     'Roughly half the universe qualifies. Signal count discriminates less '
     'than usual; the score column matters more than the BUY flag.'),
    (20.0, 'Narrow participation',
     'A minority qualifies. Setups are concentrated in fewer names and '
     'sectors.'),
    (0.0,  'Few qualifying setups',
     'Very little of the universe clears the threshold. The engine is '
     'designed to go quiet here rather than force low-conviction output.'),
]


def _band(breadth_pct):
    for floor, label, note in BREADTH_BANDS:
        if breadth_pct >= floor:
            return {'label': label, 'note': note, 'floor_pct': floor}
    return {'label': 'unknown', 'note': '', 'floor_pct': 0.0}


def compute_breadth(sig):
    """QuantMedia Signal Breadth Index.

        breadth = BUY decisions / successfully scored stocks

    Everything here comes from the scan payload; nothing is estimated.
    """
    rows = sig['signals']
    scores = sorted(r['sc'] for r in rows)
    n = len(scores)
    buys = sum(1 for r in rows if r['d'] == 'BUY')
    breadth = round(100.0 * buys / n, 1) if n else 0.0
    mean = sum(scores) / n if n else 0.0
    var = sum((x - mean) ** 2 for x in scores) / n if n else 0.0

    dist = []
    for lo in range(0, N_SIGNALS + 1, 5):
        hi = min(lo + 4, N_SIGNALS)
        dist.append({'band': f'{lo}-{hi}',
                     'n': sum(1 for s in scores if lo <= s <= hi)})

    return {
        'metric':          'QuantMedia Signal Breadth',
        'market_date':     sig['market_date'],
        'updated_at':      NOW_ISO,
        'eligible_stocks': sig['engine']['universe'],
        'scored_stocks':   n,
        'buy_signals':     buys,
        'breadth_pct':     breadth,
        'median_score':    scores[n // 2] if n else 0,
        'mean_score':      round(mean, 2),
        'score_stdev':     round(var ** 0.5, 2),
        'min_score':       scores[0] if n else 0,
        'max_score':       scores[-1] if n else 0,
        'threshold':       CONFLUENCE_MIN,
        'signal_count':    N_SIGNALS,
        'distribution':    dist,
        'regime_band':     _band(breadth),
        'definition':      ('Share of successfully scored equities whose '
                            'confluence score reached the BUY threshold on '
                            'the stated market date.'),
    }


def compute_sector_confluence(sig):
    """QuantMedia Sector Confluence Index - the same scan, grouped by sector."""
    by_sector = {}
    for r in sig['signals']:
        sec = C.SECTOR_OF.get(r['s'])
        if sec:
            by_sector.setdefault(sec, []).append(r)

    out = []
    for sec, rows in by_sector.items():
        if len(rows) < C.MIN_SECTOR_SIZE:
            continue                      # too few names for an average
        scores = sorted(r['sc'] for r in rows)
        n = len(scores)
        buys = sum(1 for r in rows if r['d'] == 'BUY')
        out.append({
            'sector':        sec,
            'constituents':  len(C.SECTOR_MAP[sec]),
            'scored':        n,
            'buy_signals':   buys,
            'breadth_pct':   round(100.0 * buys / n, 1),
            'mean_score':    round(sum(scores) / n, 2),
            'median_score':  scores[n // 2],
            'top_symbol':    max(rows, key=lambda r: r['sc'])['s'],
            'top_score':     max(r['sc'] for r in rows),
        })

    # Rank on mean score; breadth breaks ties.
    out.sort(key=lambda s: (-s['mean_score'], -s['breadth_pct']))
    for i, s in enumerate(out, 1):
        s['rank'] = i

    return {
        'metric':      'QuantMedia Sector Confluence',
        'market_date': sig['market_date'],
        'updated_at':  NOW_ISO,
        'threshold':   CONFLUENCE_MIN,
        'signal_count': N_SIGNALS,
        'sector_basis': ('Hand-maintained QuantMedia sector grouping, '
                         'approximating GICS. Not an official classification.'),
        'definition':  ('Mean confluence score and BUY breadth per sector, '
                        'computed from the same post-close scan.'),
        'sectors':     out,
    }


HISTORY_CAP = 750        # ~3 years of sessions; keeps the file small


def append_history(rel, row, metric_name):
    """Append one row per market date to a history series.

    Rules, enforced here rather than trusted to the caller:
      * exactly one entry per market_date - an existing row for the same date
        is replaced, never duplicated
      * the series is only ever extended from real production output; there is
        NO backfill, because the scan was not run historically under this
        methodology and inventing the values would be fabrication
      * capped at HISTORY_CAP rows so the file stays small enough to serve
    """
    hist = read_json(rel) or {}
    series = [r for r in hist.get('series', [])
              if r.get('market_date') != row['market_date']]
    series.append(row)
    series.sort(key=lambda r: r['market_date'])
    return {
        'metric':          f'{metric_name} - history',
        'methodology_version': C.METHODOLOGY_VERSION,
        'updated_at':      NOW_ISO,
        'threshold':       CONFLUENCE_MIN,
        'signal_count':    N_SIGNALS,
        'observations':    len(series[-HISTORY_CAP:]),
        'note':            ('Exactly what was published, and not backfilled. Some '
                            'observations were stamped a day late or taken '
                            'intraday; data/breadth_audit.json identifies each '
                            'one and carries the recomputed value.'),
        'series':          series[-HISTORY_CAP:],
    }


# ---- Observation audit ------------------------------------------------------
AUDIT_REL = 'data/breadth_audit.json'
BUYS_REL = 'data/buy_history.json'
BUY_HISTORY_CAP = 260
REPAIR_WINDOW = 10       # sessions back that one download can still recompute


def record_observation(breadth, payload):
    """Add the published observation to the audit ledger as verified.

    `verified` is true by construction here: scan_session only scores names
    whose last bar is the stamped session, and coverage has been checked.
    """
    audit = read_json(AUDIT_REL) or {'rows': []}
    rows = [r for r in audit['rows'] if r['market_date'] != breadth['market_date']]
    rows.append({
        'market_date': breadth['market_date'],
        'status': 'verified',
        'published_buys': breadth['buy_signals'],
        'published_pct': breadth['breadth_pct'],
        'scored': breadth['scored_stocks'],
        'bar_date': breadth['market_date'],
        'current_bar_pct': payload['coverage_pct'],
        'scanned_at': payload['updated'],
        'recomputed_buys': None,
        'recomputed_pct': None,
    })
    audit['rows'] = sorted(rows, key=lambda r: r['market_date'])
    audit['updated_at'] = NOW_ISO
    return audit


def repair_missing(audit, raw, last_session):
    """Recompute sessions the exchange held but the pipeline never published.

    The result goes into the audit ledger with status `missing` and NO published
    value. It is never added to breadth_history.json, which records only what
    was on the site at the time.
    """
    known = [r['market_date'] for r in audit['rows']]
    gaps = C.missing_sessions(known, last_session)
    recent = C.trading_days(
        datetime.date.fromisoformat(str(last_session)) - datetime.timedelta(days=30),
        last_session)[-REPAIR_WINDOW:]
    for day in gaps:
        row = {'market_date': day, 'status': 'missing', 'published_buys': None,
               'published_pct': None, 'scored': None, 'bar_date': None,
               'current_bar_pct': None, 'scanned_at': None,
               'recomputed_buys': None, 'recomputed_pct': None}
        if raw is not None and day in recent:
            rows, _ = scan_session(raw, day)
            if coverage(rows) >= C.MIN_BAR_COVERAGE:
                n = sum(r['d'] == 'BUY' for r in rows)
                row.update(scored=len(rows), recomputed_buys=n,
                           recomputed_pct=round(100.0 * n / len(rows), 1),
                           recomputed_at=NOW_ISO)
        audit['rows'].append(row)
        print(f"  Gap: {day} was never published; recomputed "
              f"{row['recomputed_buys']} BUY (ledger only)")
    audit['rows'].sort(key=lambda r: r['market_date'])
    return gaps


def record_buys(payload):
    hist = read_json(BUYS_REL) or {'sessions': {}}
    hist['sessions'][payload['market_date']] = sorted(
        r['s'] for r in payload['signals'] if r['d'] == 'BUY')
    keep = sorted(hist['sessions'])[-BUY_HISTORY_CAP:]
    hist['sessions'] = {k: hist['sessions'][k] for k in keep}
    hist['updated_at'] = NOW_ISO
    return hist


# ---- Sitemap ----------------------------------------------------------------
# Only these URLs are genuinely regenerated by a scan. Editorial pages keep their
# real lastmod so <lastmod> stays a truthful modification signal.
DATA_DRIVEN = ('/', '/quantum-signals.html', '/indices/signal-breadth.html',
               '/indices/sector-confluence.html')


def update_sitemap(data_date):
    try:
        xml = read_file('sitemap.xml')

        def bump(m):
            block = m.group(0)
            loc = re.search(r'<loc>([^<]+)</loc>', block)
            if not loc:
                return block
            path = loc.group(1).replace('https://quantmedia.io', '') or '/'
            if path in DATA_DRIVEN:
                return re.sub(r'<lastmod>[^<]*</lastmod>',
                              f'<lastmod>{data_date}</lastmod>', block)
            return block

        write_file('sitemap.xml', re.sub(r'<url>.*?</url>', bump, xml, flags=re.DOTALL))
        print(f"  sitemap.xml: data-driven URLs -> {data_date}")
    except Exception as e:
        stage_error('sitemap', e)


# ---- Status ledger ----------------------------------------------------------
def build_status(sig_on_disk, audit=None):
    """Public, secret-free freshness ledger served at /data/status.json."""
    md = sig_on_disk.get('market_date')
    behind = None
    if md:
        try:
            behind = C.sessions_behind(md, NOW_UTC)
        except Exception:
            behind = None

    # Freshness is measured in SESSIONS, not hours: a Friday scan read on
    # Sunday is current, not two days stale.
    if behind is None:
        state = 'unknown'
    elif behind == 0:
        state = 'fresh'
    elif behind == 1:
        state = 'recent'
    elif behind <= 5:
        state = 'delayed'
    else:
        state = 'paused'

    overall = 'SUCCESS'
    if STATUS.get('signals') == 'unavailable' or state == 'paused':
        overall = 'FAILED'
    elif STATUS.get('signals') == 'preserved' or ERRORS:
        overall = 'PARTIAL'

    rows = (audit or {}).get('rows', [])
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    return {
        'pipeline_run_id':         RUN_ID,
        'generated_at':            NOW_ISO,
        'last_pipeline_run':       NOW_ISO,
        'pipeline_result':         overall,
        'latest_us_session':       str(SESSION_DATE),
        'signals_updated':         sig_on_disk.get('updated'),
        'signals_market_date':     md,
        'signals_sessions_behind': behind,
        'signals_status':          state,
        'signals_scored':          sig_on_disk.get('total_count'),
        'signals_universe':        C.ENGINE['universe_count'],
        'observation_audit':       counts,
        'missing_sessions':        [r['market_date'] for r in rows
                                    if r['status'] == 'missing'],
        'sources':                 {'signals': STATUS.get('signals', 'unknown')},
        'errors':                  ERRORS,
    }


def print_health_summary(status):
    bar = '=' * 62
    lines = [f"Pipeline run:        {status['pipeline_result']}",
             f"Signals market date: {status['signals_market_date']} "
             f"({status['signals_sessions_behind']} session(s) behind)",
             f"Latest US session:   {status['latest_us_session']}",
             f"Signals status:      {status['signals_status']}",
             f"Observation audit:   {status['observation_audit']}",
             f"Errors:              {len(status['errors'])}"]
    lines += [f"  - {e}" for e in status['errors']]
    print(f"\n{bar}\nPIPELINE HEALTH SUMMARY\n{bar}")
    print('\n'.join('  ' + x for x in lines))
    print(bar)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        try:
            with open(summary, 'a', encoding='utf-8') as f:
                f.write('### Pipeline\n\n' + '\n'.join('- ' + x for x in lines) + '\n')
        except OSError as e:
            print(f'  (could not write step summary: {e})')


def set_output(name, value):
    """Expose a value to later workflow steps."""
    path = os.environ.get('GITHUB_OUTPUT')
    if path:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(f'{name}={value}\n')


def already_published(session):
    """True when `session` is on the site AND its observation is verified."""
    sig = read_json('data/quantum_signals.json') or {}
    audit = read_json(AUDIT_REL) or {'rows': []}
    ok = {r['market_date'] for r in audit['rows'] if r['status'] == 'verified'}
    return sig.get('market_date') == str(session) and str(session) in ok


# ---- Main -------------------------------------------------------------------
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sep = '=' * 62
    print(f"\n{sep}\nQuantMedia Daily Update -- {NOW_ISO}")
    print(f"Latest settled US session: {SESSION_DATE} "
          f"({SESSION_DATE.strftime('%A')})\n{sep}\n")

    if already_published(SESSION_DATE) and '--force' not in argv:
        print(f'  {SESSION_DATE} is already published and verified. Nothing to do.')
        set_output('published', 'false')
        return 0

    print("[1/2] Scan...")
    payload = raw = None
    try:
        payload, raw = compute_quantum_signals()
        STATUS['signals'] = 'fresh'
    except Exception as e:                      # one bad upstream never aborts
        stage_error('signals', e if isinstance(e, FetchError)
                    else f'{type(e).__name__}: {e}')
        prev = read_json('data/quantum_signals.json') or {}
        STATUS['signals'] = 'preserved' if prev.get('signals') else 'unavailable'
        print(f"  signals: {STATUS['signals']} (market_date {prev.get('market_date')})")

    print("[2/2] Publish...")
    write_json('data/signal_config.json', C.signal_config())
    audit = read_json(AUDIT_REL) or {'rows': []}
    if payload:
        breadth = compute_breadth(payload)
        sectors = compute_sector_confluence(payload)
        write_json('data/quantum_signals.json', payload)
        write_json('data/signal_breadth.json', breadth)
        write_json('data/sector_confluence.json', sectors)
        write_json('data/breadth_history.json', append_history(
            'data/breadth_history.json',
            {'market_date': breadth['market_date'],
             'breadth_pct': breadth['breadth_pct'],
             'buy_signals': breadth['buy_signals'],
             'scored': breadth['scored_stocks'],
             'median_score': breadth['median_score'],
             'mean_score': breadth['mean_score']},
            'QuantMedia Signal Breadth'))
        write_json('data/sector_confluence_history.json', append_history(
            'data/sector_confluence_history.json',
            {'market_date': sectors['market_date'],
             'sectors': [{'sector': s['sector'], 'mean_score': s['mean_score'],
                          'median_score': s['median_score'], 'buy_pct': s['breadth_pct'],
                          'rank': s['rank']} for s in sectors['sectors']]},
            'QuantMedia Sector Confluence'))
        audit = record_observation(breadth, payload)
        repair_missing(audit, raw, payload['market_date'])
        write_json(AUDIT_REL, audit)
        write_json(BUYS_REL, record_buys(payload))
        update_sitemap(payload['market_date'])

    status = build_status(read_json('data/quantum_signals.json') or {}, audit)
    write_json('data/status.json', status)

    try:
        import render_data
        render_data.render_all()
    except Exception as e:
        stage_error('render', f'{type(e).__name__}: {e}')
        status = build_status(read_json('data/quantum_signals.json') or {}, audit)
        write_json('data/status.json', status)

    print_health_summary(status)
    set_output('published', 'true')
    # Exit 0 even on failure: the degraded state itself must be published. The
    # workflow turns the run red AFTER the push.
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

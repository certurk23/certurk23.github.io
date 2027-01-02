"""Daily returns of 49 US industry portfolios and the bill rate, from the Kenneth R.
French Data Library. The files are downloaded once into cache/, which is not
committed: the data belongs to Eugene F. Fama and Kenneth R. French.

    python data.py            downloads, checks and describes the sample
"""
from __future__ import annotations

import hashlib
import io
import os
import urllib.request
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get('QM_FRENCH_CACHE') or os.path.join(HERE, 'cache')
BASE = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/'
FILES = ('49_Industry_Portfolios_daily_CSV.zip', 'F-F_Research_Data_Factors_daily_CSV.zip')
START, SPLIT, END = '1970-01-01', '2000-01-01', '2026-10-30'
# Days with no published return inside the sample. The index keeps its last level on them.
KNOWN_GAPS = {('1971-03-11', 'Softw')}


def raw(name: str) -> bytes:
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        with urllib.request.urlopen(BASE + name, timeout=120) as r, open(path, 'wb') as f:
            f.write(r.read())
    with open(path, 'rb') as f:
        return f.read()


def first_table(name: str) -> pd.DataFrame:
    """The first block of the file: rows that start with an eight-digit date."""
    z = zipfile.ZipFile(io.BytesIO(raw(name)))
    lines = z.read(z.namelist()[0]).decode('latin-1').splitlines()
    at = next(i for i, l in enumerate(lines) if l[:8].isdigit())
    head = [c.strip() for c in lines[at - 1].split(',')]
    rows = []
    for l in lines[at:]:
        if not l[:8].isdigit():
            break
        rows.append([c.strip() for c in l.split(',')])
    df = pd.DataFrame(rows, columns=['date'] + head[1:])
    df['date'] = pd.to_datetime(df['date'], format='%Y%m%d')
    return df.set_index('date').astype(float)


def load() -> tuple[pd.DataFrame, pd.Series]:
    """(industry returns, bill rate), as fractions, for START to END. Refuses a
    sample with gaps instead of filling them."""
    ind, rf = first_table(FILES[0]), first_table(FILES[1])['RF']
    warm = pd.Timestamp(START) - pd.Timedelta(days=430)            # history for 252-day rules
    ind, rf = ind.loc[warm:END], rf.loc[warm:END]
    if not ind.index.equals(rf.index):
        raise ValueError('the two files cover different days')
    body = ind.loc[START:]
    bad = (body <= -99) | body.isna()
    gaps = {(str(body.index[i].date()), body.columns[j]) for i, j in zip(*np.nonzero(bad.to_numpy()))}
    if gaps != KNOWN_GAPS:
        raise ValueError(f'missing returns inside the sample: {sorted(gaps ^ KNOWN_GAPS)[:5]}')
    return ind.where(ind > -99) / 100, rf / 100


if __name__ == '__main__':
    ind, rf = load()
    body = ind.loc[START:]
    for f in FILES:
        print(f'{f}: sha256 {hashlib.sha256(raw(f)).hexdigest()[:16]}')
    print(f'{body.shape[1]} industries, {len(body):,} days, {body.index[0].date()} to {body.index[-1].date()}')
    print(f'warm-up days: {len(ind) - len(body)}; missing values in them: {int(ind.loc[:START].isna().sum().sum())}')
    ew = body.mean(axis=1) - rf.loc[START:]
    print(f'equal-weight excess return {252 * ew.mean():.1%} a year, volatility {np.sqrt(252) * ew.std():.1%}')

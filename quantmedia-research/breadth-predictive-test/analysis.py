"""Does Signal Breadth predict S&P 500 returns? The pre-registered test.

The protocol was published on 15 September 2026, when the series had twenty
observations (learn/signal-breadth-twenty-days.html):

    "When the series reaches 85 observations ... the Spearman correlation between
     breadth on day t and the S&P 500 close-to-close return on day t + 1, with a
     block bootstrap confidence interval (block length 5) ...; the same for the
     5-day forward return; and the fraction of day-t BUY names still clearing the
     threshold on day t + 5. No thresholds, no regime labels, no other outcome
     variables. If the interval includes zero, the index is a description of the
     scan."

PRE-REGISTERED (part A): exactly those three quantities, on the breadth series as
it was published, at the first 85 observations. The same three on every
observation available is reported next to them.

Four details the protocol left open, fixed here before any result was computed:
    * t + 1 and t + 5 count exchange sessions, not rows of the series, so the two
      unpublished sessions do not shift any return.
    * Moving-block bootstrap of (breadth, return) pairs, overlapping blocks,
      10,000 resamples, percentile 95% interval, seed 20260915.
    * Two-sided, 5%.
    * Persistence uses pairs of days where both lists were published.

EXPLORATORY (part B): everything else, labelled as such. None of it can upgrade a
null result in part A.

Run:  python analysis.py        (offline; reads inputs/, writes outputs/)
"""
from __future__ import annotations

import csv
import json
import os
from math import atanh, sqrt, tanh

import numpy as np
from scipy.stats import norm, rankdata

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS, OUT = os.path.join(HERE, 'inputs'), os.path.join(HERE, 'outputs')
SEED, B, BLOCK, N_REG = 20260915, 10_000, 5, 85


# ---- data --------------------------------------------------------------------
def load():
    obs = list(csv.DictReader(open(os.path.join(INPUTS, 'observations.csv'))))
    ret = {r['session']: float(r['close_to_close_return_pct'])
           for r in csv.DictReader(open(os.path.join(INPUTS, 'spx_returns.csv')))}
    buys = json.load(open(os.path.join(INPUTS, 'buy_lists.json'), encoding='utf-8'))
    return obs, ret, buys


def forward_return(ret: dict, day: str, h: int):
    """Compounded close-to-close return over the h sessions AFTER `day`, in %.
    None when the window runs past the data. Never uses `day` itself."""
    cal = sorted(ret)
    i = cal.index(day)
    window = cal[i + 1:i + 1 + h]
    if len(window) < h:
        return None
    return (float(np.prod([1 + ret[d] / 100 for d in window])) - 1) * 100


def pairs(rows, ret, h, field='published_pct'):
    """(session, breadth, forward return) for rows where both exist."""
    out = []
    for r in rows:
        y = forward_return(ret, r['market_date'], h)
        if r[field] != '' and y is not None:
            out.append((r['market_date'], float(r[field]), y))
    return out


# ---- statistics --------------------------------------------------------------
def spearman(x, y) -> float:
    """Pearson correlation of average ranks (ties averaged)."""
    rx, ry = rankdata(x), rankdata(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = sqrt(float((rx * rx).sum() * (ry * ry).sum()))
    return float((rx * ry).sum() / d) if d else 0.0


def _rows_spearman(X, Y):
    rx, ry = rankdata(X, axis=1), rankdata(Y, axis=1)
    rx -= rx.mean(axis=1, keepdims=True)
    ry -= ry.mean(axis=1, keepdims=True)
    den = np.sqrt((rx ** 2).sum(axis=1) * (ry ** 2).sum(axis=1))
    return (rx * ry).sum(axis=1) / np.where(den == 0, np.nan, den)


def block_bootstrap(x, y, block=BLOCK, b=B, seed=SEED):
    """Moving-block bootstrap of pairs. Returns the resampled correlations."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    rng = np.random.default_rng(seed)
    k = -(-n // block)
    starts = rng.integers(0, n - block + 1, size=(b, k))
    idx = (starts[:, :, None] + np.arange(block)).reshape(b, -1)[:, :n]
    return _rows_spearman(x[idx], y[idx])


def shift_test(x, y) -> float:
    """Two-sided p-value from every circular shift of x against y. Keeps the
    autocorrelation of both series and breaks only the alignment."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    obs = abs(spearman(x, y))
    null = [abs(spearman(np.roll(x, s), y)) for s in range(1, len(x))]
    return (1 + sum(v >= obs - 1e-12 for v in null)) / (1 + len(null))


def test(p, block=BLOCK):
    x, y = [a[1] for a in p], [a[2] for a in p]
    boot = block_bootstrap(x, y, block)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    return {'n': len(p), 'first': p[0][0], 'last': p[-1][0],
            'spearman': round(spearman(x, y), 4),
            'ci_low': round(float(lo), 4), 'ci_high': round(float(hi), 4),
            'boot_se': round(float(np.nanstd(boot, ddof=1)), 4),
            'interval_includes_zero': bool(lo <= 0 <= hi)}


def lag1(x) -> float:
    x = np.asarray(x, float) - np.mean(x)
    return float((x[:-1] * x[1:]).sum() / (x * x).sum())


def detectable(n, power=0.8, alpha=0.05) -> float:
    """Smallest true correlation detectable at this n for independent data."""
    return float(tanh((norm.ppf(1 - alpha / 2) + norm.ppf(power)) / sqrt(n - 3)))


def null_calibration(obs, ret, observed, n=N_REG, worlds=2000, b=400, seed=SEED + 1):
    """What the registered statistic does when there is nothing to find.

    Breadth is persistent and reacts to the market's own past moves. In a short
    sample that alone pushes its correlation with FORWARD returns below zero
    (Stambaugh 1999), and a five-session block may be too short for a series
    this persistent. So: simulate a market whose returns are drawn at random
    from the observed ones - unpredictable by construction - and a breadth-like
    series with the measured persistence and the measured reaction to same-day
    returns. Then run the registered test on it, `worlds` times.
    """
    x = np.array([float(r['recomputed_pct']) for r in obs])
    r0 = np.array([ret[o['market_date']] for o in obs])
    phi = lag1(x)
    z = x - x.mean()
    innov = z[1:] - phi * z[:-1]
    k = float(np.corrcoef(innov, r0[1:])[0, 1])
    rng = np.random.default_rng(seed)
    pool = np.array(list(ret.values()))
    pool = pool - pool.mean()
    sd, burn, tot = pool.std(), 100, 100 + n + 5
    out = {1: [], 5: []}
    fire = {1: 0, 5: 0}
    for w in range(worlds):
        r = rng.choice(pool, tot)
        e = k * r / sd + sqrt(1 - k * k) * rng.standard_normal(tot)
        s = np.zeros(tot)
        for t in range(1, tot):
            s[t] = phi * s[t - 1] + e[t]
        lr = np.concatenate([[0.0], np.cumsum(np.log1p(r / 100))])
        xx = s[burn:burn + n]
        for h in (1, 5):
            # Rounded so that the same return drawn twice stays a tie. Without it
            # the last digit, which differs between C libraries, decides the rank.
            yy = np.round(np.exp(lr[burn + 1 + h:burn + 1 + h + n] - lr[burn + 1:burn + 1 + n]) - 1, 12)
            out[h].append(spearman(xx, yy))
            lo, hi = np.percentile(block_bootstrap(xx, yy, BLOCK, b, seed + w), [2.5, 97.5])
            fire[h] += not (lo <= 0 <= hi)
    res = {'worlds': worlds, 'persistence_used': round(phi, 4), 'reaction_to_same_day_return': round(k, 4)}
    for h, name in ((1, 'next_session'), (5, 'five_sessions')):
        v = np.array(out[h])
        o = observed[name]
        res[name] = {'mean_spearman': round(float(v.mean()), 4), 'sd': round(float(v.std(ddof=1)), 4),
                     'p2_5': round(float(np.percentile(v, 2.5)), 4), 'p5': round(float(np.percentile(v, 5)), 4), 'p97_5': round(float(np.percentile(v, 97.5)), 4),
                     'registered_interval_excludes_zero_pct': round(100 * fire[h] / worlds, 1),
                     'share_at_or_below_observed_pct': round(100 * float((v <= o).mean()), 2),
                     'two_sided_p': round(float((1 + (np.abs(v - v.mean()) >= abs(o - v.mean())).sum()) / (1 + worlds)), 4)}
    return res


def persistence(rows, ret, buys, h=5):
    """Share of day-t BUY names still on the list h sessions later, and what the
    list size alone would give (that day's breadth)."""
    cal = sorted(ret)
    size = {r['market_date']: r for r in rows}
    out = []
    for r in rows:
        d = r['market_date']
        i = cal.index(d)
        if i + h >= len(cal) or d not in buys or not buys[d]:
            continue
        e = cal[i + h]
        if e not in buys or e not in size:
            continue
        kept = len(set(buys[d]) & set(buys[e])) / len(buys[d])
        out.append((d, e, len(buys[d]), 100 * kept, float(size[e]['published_pct'])))
    return out


def summarise_persistence(p):
    kept, base = np.array([a[3] for a in p]), np.array([a[4] for a in p])
    return {'pairs': len(p), 'mean_kept_pct': round(float(kept.mean()), 1),
            'median_kept_pct': round(float(np.median(kept)), 1),
            'min_kept_pct': round(float(kept.min()), 1), 'max_kept_pct': round(float(kept.max()), 1),
            'mean_breadth_on_day_t5_pct': round(float(base.mean()), 1),
            'ratio_to_breadth': round(float(kept.mean() / base.mean()), 2)}


# ---- study -------------------------------------------------------------------
def run():
    obs, ret, buys = load()
    published = [r for r in obs if r['published_pct'] != '']
    first85 = published[:N_REG]
    out = {'protocol': {'published': '2026-09-15', 'observations_required': N_REG,
                        'reached_on': first85[-1]['market_date'], 'block_length': BLOCK,
                        'resamples': B, 'seed': SEED},
           'sample': {'exchange_sessions': len(obs), 'published': len(published),
                      'missing': [r['market_date'] for r in obs if r['status'] == 'missing'],
                      'status_counts': {s: sum(r['status'] == s for r in obs) for s in
                                        ('verified', 'partial', 'prior_bar', 'intraday', 'missing')}}}

    # --- A. pre-registered ---
    out['preregistered'] = {
        'next_session': test(pairs(first85, ret, 1)),
        'five_sessions': test(pairs(first85, ret, 5)),
        'persistence': summarise_persistence(persistence(first85, ret, buys))}
    out['all_observations'] = {
        'next_session': test(pairs(published, ret, 1)),
        'five_sessions': test(pairs(published, ret, 5)),
        'persistence': summarise_persistence(persistence(published, ret, buys))}

    # --- B. exploratory ---
    clean = [r for r in published if r['status'] == 'verified']
    ex = {'verified_only': {}, 'recomputed_series': {}, 'block_length': {}, 'without_extremes': {},
          'shift_test_p': {}}
    for h, name in ((1, 'next_session'), (5, 'five_sessions')):
        ex['verified_only'][name] = test(pairs(clean, ret, h))
        ex['recomputed_series'][name] = test(pairs(obs, ret, h, 'recomputed_pct'))
        p = pairs(published, ret, h)
        ex['block_length'][name] = {str(b): test(p, b) for b in (1, 5, 10, 20)}
        cut = sorted((abs(a[2]) for a in p), reverse=True)[:5][-1]
        ex['without_extremes'][name] = test([a for a in p if abs(a[2]) < cut])
        ex['shift_test_p'][name] = round(shift_test([a[1] for a in p], [a[2] for a in p]), 4)
    ps = sorted(ex['shift_test_p'].items(), key=lambda kv: kv[1])
    ex['holm_adjusted_p'] = {ps[0][0]: round(min(1.0, 2 * ps[0][1]), 4),
                             ps[1][0]: round(min(1.0, max(2 * ps[0][1], ps[1][1])), 4)}
    p5 = pairs(published, ret, 5)
    nonover = [spearman([a[1] for a in p5[k::5]], [a[2] for a in p5[k::5]]) for k in range(5)]
    ex['non_overlapping_five_session'] = {
        'n_per_offset': [len(p5[k::5]) for k in range(5)],
        'spearman_by_offset': [round(v, 4) for v in nonover]}

    ex['null_calibration'] = null_calibration(obs, ret, {
        k: out['preregistered'][k]['spearman'] for k in ('next_session', 'five_sessions')})

    # What breadth does line up with: the past.
    cal = sorted(ret)
    back = {}
    for h, name in ((0, 'same_session'), (5, 'previous_five_sessions'), (20, 'previous_twenty_sessions')):
        x, y = [], []
        for r in obs:
            i = cal.index(r['market_date'])
            w = cal[i:i + 1] if h == 0 else cal[i - h + 1:i + 1] if i - h + 1 >= 0 else []
            if w:
                x.append(float(r['recomputed_pct']))
                y.append(float(np.prod([1 + ret[d] / 100 for d in w])) - 1)
        b = block_bootstrap(x, y)
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        back[name] = {'n': len(x), 'spearman': round(spearman(x, y), 4),
                      'ci_low': round(float(lo), 4), 'ci_high': round(float(hi), 4)}
    ex['past_returns'] = back

    b_all = [float(r['published_pct']) for r in published]
    r1, n = lag1(b_all), len(b_all)
    y1 = [a[2] for a in pairs(published, ret, 1)]
    n_eff = n * (1 - r1 * lag1(y1)) / (1 + r1 * lag1(y1))
    ex['power'] = {'breadth_lag1_autocorrelation': round(r1, 4),
                   'next_return_lag1_autocorrelation': round(lag1(y1), 4),
                   'effective_n_for_next_session': round(float(min(n, n_eff)), 1),
                   'detectable_correlation_80pct_power_n85': round(detectable(N_REG), 3),
                   'detectable_correlation_80pct_power_all': round(detectable(len(y1)), 3)}
    changed = [r for r in published if r['published_buys'] != r['recomputed_buys']]
    err = [abs(int(r['published_buys']) - int(r['recomputed_buys'])) for r in published]
    v = [r for r in published if r['status'] == 'verified']
    ex['measurement_error'] = {
        'verified_exact_matches': sum(r['published_buys'] == r['recomputed_buys'] for r in v),
        'verified': len(v),
        'verified_max_abs_difference_names': max(abs(int(r['published_buys']) - int(r['recomputed_buys'])) for r in v),
        'published_differs_from_recomputed': len(changed),
        'mean_abs_difference_names': round(float(np.mean(err)), 2), 'max_abs_difference_names': int(max(err)),
        'spearman_published_vs_recomputed': round(spearman(
            [float(r['published_pct']) for r in published], [float(r['recomputed_pct']) for r in published]), 4)}
    out['exploratory'] = ex
    return out, published, ret, buys


def main():
    out, published, ret, buys = run()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=1)
        f.write('\n')
    with open(os.path.join(OUT, 'pairs.csv'), 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['market_date', 'in_first_85', 'status', 'published_pct', 'recomputed_pct',
                    'next_session_return_pct', 'five_session_return_pct', 'buy_names_kept_after_5_pct'])
        kept = {a[0]: a[3] for a in persistence(published, ret, buys)}
        for i, r in enumerate(published):
            y1, y5 = (forward_return(ret, r['market_date'], h) for h in (1, 5))
            w.writerow([r['market_date'], int(i < N_REG), r['status'], r['published_pct'], r['recomputed_pct'],
                        '' if y1 is None else f'{y1:.4f}', '' if y5 is None else f'{y5:.4f}',
                        f"{kept[r['market_date']]:.1f}" if r['market_date'] in kept else ''])
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()

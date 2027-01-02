"""Runs every experiment of the article and writes outputs/ and datasets/.

    python run.py          about two minutes, no internet

Everything here is synthetic. Seeds are fixed: the same versions of Python and
numpy give the same files.
"""
from __future__ import annotations

import csv
import json
import os
import platform

import numpy as np

import mc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, DATA = os.environ.get('QM_MC_OUT') or os.path.join(HERE, 'outputs'), os.path.join(HERE, 'datasets')
SEED, PATHS = 20270102, 100_000
WIN, PAYOFF, COST, RISK, TRADES, FLOOR = .45, 1.6, .05, .02, 200, .5      # the simulator's own example
A, B = [.1, -.1] * 5, [.1] * 5 + [-.1] * 5


def moves(payoff=PAYOFF, cost=COST, risk=RISK):
    return risk * (payoff - cost), -risk * (1 + cost)


def case(seed, p=WIN, payoff=PAYOFF, cost=COST, risk=RISK, n=TRADES, floor=FLOOR, exact_dd=True):
    up, down = moves(payoff, cost, risk)
    s = mc.summary(mc.measure(mc.winloss(p, up, down, n, PATHS, [SEED, seed]), floor))
    s['exact'] = mc.exact_winloss(n, p, up, down, floor)
    if exact_dd:
        s['exact']['dd30'] = mc.exact_drawdown(n, p, up, down, .3)
    s['expectancy_r'] = p * (payoff - cost) - (1 - p) * (1 + cost)
    s['inputs'] = dict(win_rate=p, payoff=payoff, cost=cost, risk=risk, trades=n, floor=floor)
    return s


def reference():
    up, down = .1, -.1
    sim = mc.summary(mc.measure(mc.winloss(.5, up, down, 10, PATHS, [SEED, 1]), .75))
    shuffle = mc.summary(mc.measure(mc.shuffled(B, PATHS, [SEED, 2]), .75))
    return dict(simulated=sim, enumerated=mc.enumerate_all(mc.all_iid(['0.1', '-0.1'], 10), .75), shuffled=shuffle,
                shuffled_enumerated=mc.enumerate_all(mc.all_orders(5, 5, '0.1', '-0.1'), .75), all_wins=1.1 ** 10, all_losses=.9 ** 10)


def edges():
    return [case(100 + i, p=p, payoff=r) for i, (p, r) in enumerate([(p, r) for r in (1, 1.5, 2, 3) for p in (.35, .4, .45, .5, .55, .6)])]


def costs():
    return [case(200 + i, cost=c) for i, c in enumerate((0, .02, .05, .1, .15, .2))]


def sizes():
    return [case(300 + i, risk=r) for i, r in enumerate((.005, .01, .02, .03, .04, .05, .06, .08, .1, .15))]


def horizons():
    return [case(400 + i, n=n) for i, n in enumerate((50, 100, 200, 500))]


def streaks():
    rows = []
    for p in (.35, .4, .45, .5, .55, .6):
        for n in (50, 100, 200, 500):
            rows.append(dict(win_rate=p, trades=n, **{str(k): mc.exact_streak(1 - p, k, n) for k in (5, 8, 10, 12, 15)}))
    m = mc.measure(mc.winloss(.45, .01, -.01, 200, PATHS, [SEED, 500]))
    return dict(exact=rows, simulated_45_200={str(k): float(np.mean(m['streak'] >= k)) for k in (5, 8, 10, 12, 15)})


def order():
    """Two lists with the same ten returns. Only their order differs."""
    txt = lambda d: [str(x) for x in d]
    out = {}
    for name, d in (('A', A), ('B', B)):
        rows = {'history': mc.summary(mc.measure([np.array([d])], .75))}
        for label, draw, every in [
                ('iid', mc.iid(d, 10, PATHS, [SEED, 600]), None),
                ('block2', mc.blocks(d, 10, 2, PATHS, [SEED, 601]), mc.all_blocks(txt(d), 10, 2)),
                ('block5', mc.blocks(d, 10, 5, PATHS, [SEED, 602]), mc.all_blocks(txt(d), 10, 5)),
                ('shuffled', mc.shuffled(d, PATHS, [SEED, 603]), mc.all_orders(5, 5, '0.1', '-0.1'))]:
            rows[label] = mc.summary(mc.measure(draw, .75))
            rows[label]['enumerated'] = mc.enumerate_all(every if every is not None else mc.all_iid(['0.1', '-0.1'], 10), .75)
        out[name] = rows
    return out


def clusters():
    """Losses that come together. The truth is simulated from the clustering process itself;
    each method sees only one history of 1,000 trades, and 30 histories are tried."""
    up, down = moves()
    rho, histories, paths, out = .3, 30, 10_000, {}
    out['truth'] = mc.summary(mc.measure(mc.markov(WIN, rho, up, down, TRADES, PATHS, [SEED, 700])))
    out['independent'] = mc.summary(mc.measure(mc.winloss(WIN, up, down, TRADES, PATHS, [SEED, 701])))
    est = {k: [] for k in ('iid', 'block5', 'block10', 'block20')}
    for h in range(histories):
        x = next(mc.markov(WIN, rho, up, down, 1000, 1, [SEED, 710, h]))[0]
        # Same wins and losses as expected, so that methods differ by order and not by luck.
        want, win = round(1000 * WIN), x > 0
        rng, idx = np.random.default_rng([SEED, 711, h]), np.flatnonzero(win if win.sum() > want else ~win)
        flip = rng.choice(idx, abs(int(win.sum()) - want), replace=False)
        x[flip] = np.where(x[flip] > 0, down, up)
        for k in est:
            draw = mc.iid(x, TRADES, paths, [SEED, 720, h]) if k == 'iid' else mc.blocks(x, TRADES, int(k[5:]), paths, [SEED, 721, h, int(k[5:])])
            s = mc.summary(mc.measure(draw))
            est[k].append([s['dd_median'], s['dd_p95'], s['deeper']['0.3'], s['streak_p95'], s['touch']])
    keys = ('dd_median', 'dd_p95', 'dd30', 'streak_p95', 'touch')
    for k, v in est.items():
        v = np.array(v)
        out[k] = {**{a: float(b) for a, b in zip(keys, v.mean(0))}, 'dd30_range': [float(q) for q in np.quantile(v[:, 2], [.1, .9])]}
    out['settings'] = dict(correlation=rho, histories=histories, history_length=1000, paths_per_history=paths)
    return out


def precision():
    """How far apart are two runs of the same simulation?"""
    up, down = moves()
    truth = mc.exact_drawdown(TRADES, WIN, up, down, .3)
    rows = []
    for paths, repeats in ((100, 400), (1000, 400), (10_000, 60), (100_000, 12)):
        est = [float(np.mean(mc.measure(mc.winloss(WIN, up, down, TRADES, paths, [SEED, 800, paths, r]))['drawdown'] >= .3 - 1e-12)) for r in range(repeats)]
        rows.append(dict(paths=paths, repeats=repeats, spread=float(np.std(est, ddof=1)), formula=float(np.sqrt(truth * (1 - truth) / paths)), lowest=min(est), highest=max(est)))
    return dict(exact=truth, rows=rows, unseen={str(k): float(1 - .05 ** (1 / k)) for k in (1000, 10_000, 100_000)})


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    return float(f'{v:.10g}') if isinstance(v, float) else v          # ten figures, so a tiny chance stays above zero


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    for name, d in (('dataset_a_alternating', A), ('dataset_b_clustered', B)):
        with open(os.path.join(DATA, name + '.csv'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('trade,return_pct\n' + ''.join(f'{i + 1},{100 * x:g}\n' for i, x in enumerate(d)))
    res = dict(about=dict(seed=SEED, paths=PATHS, python=platform.python_version(), numpy=np.__version__, synthetic=True,
                          example=dict(win_rate=WIN, payoff=PAYOFF, cost=COST, risk=RISK, trades=TRADES, floor=FLOOR)))
    for f in (reference, edges, costs, sizes, horizons, streaks, order, clusters, precision):
        res[f.__name__] = f()
        print('done', f.__name__)
    res = clean(res)
    with open(os.path.join(OUT, 'results.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(res, f, indent=1)
        f.write('\n')
    with open(os.path.join(OUT, 'scenarios.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('experiment win_rate payoff cost risk trades expectancy_r median_final p05_final p95_final median_final_exact p05_final_exact p95_final_exact share_below_start share_below_start_exact share_touching_half share_touching_half_exact median_drawdown p95_drawdown share_drawdown_30pct share_drawdown_30pct_exact'.split())
        for k in ('edges', 'costs', 'sizes', 'horizons'):
            for s in res[k]:
                i, e = s['inputs'], s['exact']
                w.writerow([k, i['win_rate'], i['payoff'], i['cost'], i['risk'], i['trades'], round(s['expectancy_r'], 6)] + [s[a] for a in ('median', 'p05', 'p95')] + [e[a] for a in ('median', 'p05', 'p95')] + [s['below'], e['below'], s['touch'], e['touch'], s['dd_median'], s['dd_p95'], s['deeper']['0.3'], e['dd30']])


if __name__ == '__main__':
    main()

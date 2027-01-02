#!/usr/bin/env python3
"""Everything the site publishes, once.

The homepage, the research library, the tools page, the search index, the feed,
the sitemap, llms.txt and every "related" list are built from ITEMS. A count on
the site is len() of something here. validate_site.py fails the build when a
listed file is missing or a page exists that is not listed.

`revised` changes only when the substance of a page does.
"""

import json
import os

GITHUB = 'https://github.com/certurk23/certurk23.github.io/tree/main/quantmedia-research'

KINDS = {
    'study':     ('Empirical studies', 'Tests on real data, our own or from public research files.'),
    'experiment': ('Experiment notes', 'Simulations with a known right answer, to measure how a method behaves.'),
    'paper':     ('Research notes', 'Longer treatments of one method, with assumptions, limits and primary references.'),
    'report':    ('Verification reports', 'What an implementation got right and wrong when run against known answers.'),
    'explainer': ('Explainers', 'One method, one worked example, what it cannot tell you.'),
    'tool':      ('Calculators', 'They run in your browser and show every intermediate step.'),
    'index':     ('Daily data', 'Computed after each US close and free to download.'),
    'topic':     ('Topic guides', 'Start here with a question. Each guide leads to the tools, studies and data that answer it.'),
    'weekly':    ('Weekly reports', 'What changed in the daily scan over a week, read by an editor before it appears.'),
    'site':      ('About the site', ''),
}


def _i(kind, url, title, summary, published, revised=None, topics=(), code=None, tests=0, **kw):
    return dict(kind=kind, url=url, title=title, summary=summary, published=published,
                revised=revised or published, topics=tuple(topics), code=code, tests=tests, **kw)


ITEMS = [
    # --- empirical ---
    _i('study', '/learn/technical-analysis-vs-random-entry.html',
       'Does technical analysis beat random entry?',
       'Twelve textbook rules against a thousand randomly timed copies of each, on 49 US industries since 2000. None beat chance after correction, and the best rule before 2000 was the worst after.',
       '2027-01-02', topics=('rules', 'overfitting', 'statistics', 'signals'), code='trading-rules', tests=11),
    _i('study', '/learn/does-rsi-still-work.html',
       'Does RSI still work in US stocks?',
       'Buying oversold readings added nothing measurable since 2000, and lost money in the thirty years before. Tested without survivorship bias.',
       '2027-01-02', topics=('rules', 'signals', 'statistics'), code='trading-rules', tests=11),
    _i('study', '/learn/moving-average-crossover-failure-rate.html',
       'How often do moving average crossovers fail?',
       'Between 49% and 66% of crossover trades lost money, 12,812 trades in all. A few large winners carried the rest, and the timing still added nothing.',
       '2027-01-02', topics=('rules', 'signals', 'risk'), code='trading-rules', tests=11),
    _i('study', '/learn/does-signal-breadth-predict-returns.html',
       'Does Signal Breadth Predict S&P 500 Returns? Evidence From a Pre-Registered Study',
       'The test announced in September, run at 85 observations. Nothing for the next session; a negative '
       'five-session correlation that does not survive correction. And 22 of our own readings had used the wrong prices.',
       '2027-01-01', topics=('breadth', 'statistics', 'signals'), code='breadth-predictive-test', tests=7),
    _i('study', '/learn/signal-breadth-twenty-days.html',
       'Signal Breadth: what twenty observations can and cannot say',
       'The pre-registration. What a young series supports, how long a real test takes, and the protocol fixed in advance.',
       '2026-09-15', '2027-01-01', topics=('breadth', 'statistics', 'signals'), code='breadth-history-note', tests=4),
    # --- experiments ---
    _i('experiment', '/learn/monte-carlo-trading-drawdown-position-sizing.html',
       'Monte Carlo trading simulation: what 100,000 paths reveal about drawdown, risk and position sizing',
       'The same edge, 44 settings, exact answers beside every simulation. Drawing trades one by one misses more than half of the danger when losses cluster.',
       '2027-01-02', topics=('risk', 'sizing', 'overfitting', 'statistics'), code='monte-carlo-trading', tests=9),
    _i('experiment', '/learn/signal-anatomy-30-checks.html',
       'What 30 technical signals really measure',
       'Our own stock score, taken apart on 17,184 stock-days. The 30 checks act like about nine, and two are the same test.',
       '2027-01-01', topics=('signals', 'statistics', 'verification'), code='signal-anatomy'),
    _i('experiment', '/learn/dsr-trials-experiment.html',
       'The Deflated Sharpe Ratio in practice: false positives, power and correlated trials',
       'The best of 100 no-skill strategies passes an ordinary test 99% of the time and the deflated one 0.1% of the time. The price is power.',
       '2026-09-15', topics=('sharpe', 'statistics', 'overfitting'), code='dsr-trials', tests=5),
    _i('experiment', '/learn/psr-uncertainty-at-n-24.html',
       'How uncertain is a Probabilistic Sharpe Ratio at n = 24?',
       'With 24 observations, sample kurtosis reads 4 when the truth is 7, and a marginal edge can score anywhere from 0.70 to 1.00.',
       '2026-09-15', topics=('sharpe', 'statistics'), code='psr-moment-uncertainty', tests=6),
    _i('experiment', '/learn/hrp-drift-anatomy.html',
       'HRP vs minimum variance: where the out-of-sample drift comes from',
       'Minimum variance promised less risk than it delivered, and nearly all of the gap was in-sample optimism, not bad luck.',
       '2026-09-15', topics=('portfolio', 'statistics'), code='hrp-drift-anatomy', tests=6),
    _i('experiment', '/learn/vpin-classifier-noise-floor.html',
       'VPIN: why BVC and the tick rule disagree on the same tape',
       'One tape, two trade classifiers, readings of 0.44 and 0.18. The gap is each classifier\'s own noise floor.',
       '2026-09-15', topics=('microstructure',), code='vpin-classifier-sensitivity', tests=6),
    _i('experiment', '/learn/degenerate-inputs.html',
       'Degenerate inputs: what the implementations return when the answer is obvious',
       'Twenty-six inputs with obvious answers, run through our own code. Two of them broke it.',
       '2026-09-15', topics=('verification', 'microstructure', 'portfolio', 'sharpe'), code='degenerate-inputs', tests=5),
    _i('experiment', '/learn/how-to-verify-a-quant-implementation.html',
       'How to verify a quantitative finance implementation against a known answer',
       'Eight checks, each shown with a real defect it caught on this site.',
       '2026-09-15', topics=('verification',)),
    # --- papers ---
    _i('paper', '/paper-vpin-order-flow-toxicity.html',
       'VPIN and Order Flow Toxicity',
       'Estimating how one-sided trading is from a trade tape, and why the level depends on the classifier.',
       '2026-01-15', '2026-08-16', topics=('microstructure',), code='vpin-order-flow-toxicity', tests=15),
    _i('paper', '/paper-hierarchical-risk-parity.html',
       'Hierarchical Risk Parity for Portfolio Optimization',
       'Allocation by clustering instead of matrix inversion, measured against five alternatives.',
       '2026-01-20', '2026-08-16', topics=('portfolio',), code='hierarchical-risk-parity', tests=13),
    _i('paper', '/paper-probabilistic-sharpe-ratio.html',
       'Probabilistic Sharpe Ratio and Backtest Overfitting',
       'How sure a track record lets you be that a Sharpe ratio is real. Code corrected in January 2027.',
       '2026-01-25', '2027-01-01', topics=('sharpe', 'statistics', 'overfitting')),
    _i('paper', '/paper-bid-ask-spread-dynamics.html',
       'Market Microstructure: Bid-Ask Spread Dynamics',
       'Quoted, effective and realized spreads, and what each one leaves out.',
       '2026-02-05', '2027-01-01', topics=('microstructure', 'execution'), code='spread-decomposition', tests=5),
    _i('paper', '/paper-slippage-latency-modeling.html',
       'Slippage and Latency Modeling in Backtesting',
       'Delay, spread and square-root impact as separate costs instead of one flat number.',
       '2026-02-20', '2027-01-01', topics=('execution', 'overfitting')),
    # --- reports ---
    _i('report', '/reports/vpin-example.html', 'VPIN verification report',
       '20,000 synthetic trades with a planted one-sided episode. Two defects found: a one-sided tape read zero, and a flat one read one.',
       '2026-09-04', topics=('microstructure', 'verification'), code='vpin-order-flow-toxicity', tests=15, defects=2),
    _i('report', '/reports/hrp-example.html', 'HRP verification report',
       'Six allocators on one 20-asset panel. Three defects found and fixed.',
       '2026-09-04', topics=('portfolio', 'verification'), code='hierarchical-risk-parity', tests=13, defects=3),
    _i('report', '/reports/psr-worked-example.html', 'PSR verification report',
       'Our own published example was wrong, and later our code. The corrected arithmetic, line by line.',
       '2026-09-04', '2027-01-01', topics=('sharpe', 'verification'), defects=2),
    # --- explainers ---
    _i('explainer', '/learn/what-is-probabilistic-sharpe-ratio.html', 'What is the Probabilistic Sharpe Ratio?',
       'The chance that a true Sharpe ratio beats a benchmark, given length and shape of the record.',
       '2026-08-08', '2027-01-01', topics=('sharpe', 'statistics')),
    _i('explainer', '/learn/deflated-sharpe-ratio.html', 'What is the Deflated Sharpe Ratio?',
       'Raising the bar to what the luckiest of N attempts would reach.',
       '2026-08-08', topics=('sharpe', 'overfitting', 'statistics')),
    _i('explainer', '/learn/hrp-vs-mean-variance.html', 'HRP vs mean-variance optimisation',
       'What each method needs, where each breaks, and why neither always wins.',
       '2026-08-08', topics=('portfolio',)),
    _i('explainer', '/learn/how-to-model-slippage-in-backtests.html', 'How to model slippage in backtests',
       'Spread, impact and delay with a worked order, and what turnover does to the total.',
       '2026-08-08', '2027-01-01', topics=('execution',)),
    _i('explainer', '/learn/what-is-vpin.html', 'What is VPIN?',
       'Volume buckets, buy and sell classification, and a four-bucket example by hand.',
       '2026-08-08', topics=('microstructure',)),
    _i('explainer', '/learn/what-is-market-breadth.html', 'What is market breadth?',
       'How many stocks take part in a move, and how the common measures differ.',
       '2026-08-08', '2027-01-01', topics=('breadth', 'signals')),
    _i('explainer', '/learn/what-is-signal-confluence.html', 'What is signal confluence?',
       'Counting technical conditions that agree, and why 22 of 30 is weaker evidence than it sounds.',
       '2026-08-08', topics=('signals',)),
    # --- tools ---
    _i('tool', '/tools/monte-carlo-trading-simulator.html', 'Monte Carlo trading simulator',
       'Thousands of ways the same edge could have played out: final value, drawdown, losing streaks and risk of ruin.',
       '2027-01-02', topics=('risk', 'overfitting', 'statistics')),
    _i('tool', '/tools/risk-of-ruin-calculator.html', 'Risk of ruin calculator',
       'The exact chance of falling to a level you could not accept, and the size that avoids it.',
       '2027-01-02', topics=('risk', 'sizing')),
    _i('tool', '/tools/kelly-criterion-calculator.html', 'Kelly criterion calculator',
       'The fastest-growing bet size after costs, and how little your record says about it.',
       '2027-01-02', topics=('risk', 'sizing')),
    _i('tool', '/tools/trading-expectancy-calculator.html', 'Trading expectancy calculator',
       'What the average trade is worth, and whether luck alone could explain it.',
       '2027-01-02', topics=('risk', 'sizing', 'statistics')),
    _i('tool', '/tools/portfolio-backtest-simulator.html', 'Portfolio backtest simulator',
       'Your weights on your own data, with rebalancing, costs and two plain alternatives.',
       '2027-01-02', topics=('portfolio', 'overfitting')),
    _i('tool', '/tools/backtest-overfitting-calculator.html', 'Backtest overfitting calculator',
       'Paste every version you tried. Would picking the best one have worked?',
       '2027-01-02', topics=('overfitting', 'statistics')),
    _i('tool', '/tools/strategy-robustness-analyzer.html', 'Trading strategy robustness analyzer',
       'Five simple tests that a lucky backtest tends to fail.',
       '2027-01-02', topics=('overfitting', 'risk')),
    _i('tool', '/tools/correlation-matrix-calculator.html', 'Correlation matrix calculator',
       'How your assets move together, how sure that is, and how many bets you really hold.',
       '2027-01-02', topics=('portfolio',)),
    _i('tool', '/tools/sortino-ratio-calculator.html', 'Sortino ratio calculator',
       'Return against downside only, without the usual spreadsheet error.',
       '2027-01-02', topics=('sharpe', 'risk')),
    _i('tool', '/tools/rolling-returns-calculator.html', 'Rolling returns and volatility calculator',
       'Every start date in a record, not just the first one.',
       '2027-01-02', topics=('portfolio', 'risk')),
    _i('tool', '/tools/cagr-calculator.html', 'CAGR calculator',
       'The steady yearly rate between two values, and what it hides.',
       '2027-01-02', topics=('portfolio',)),
    _i('tool', '/tools/probabilistic-sharpe-ratio-calculator.html', 'Probabilistic Sharpe Ratio calculator',
       'How likely is it that the true Sharpe beats your benchmark?',
       '2026-08-08', '2027-01-01', topics=('sharpe', 'statistics')),
    _i('tool', '/tools/deflated-sharpe-ratio-calculator.html', 'Deflated Sharpe Ratio calculator',
       'You tried many versions and kept the best. Does it still count?',
       '2027-01-01', topics=('sharpe', 'overfitting', 'statistics')),
    _i('tool', '/tools/sharpe-ratio-confidence-calculator.html', 'Sharpe ratio confidence and track record calculator',
       'The range of true Sharpe ratios your record allows, and how long a record you need.',
       '2027-01-01', topics=('sharpe', 'statistics')),
    _i('tool', '/tools/portfolio-risk-calculator.html', 'Portfolio risk and diversification calculator',
       'Which holding carries the risk, and how much correlation is saving you.',
       '2027-01-01', topics=('portfolio',)),
    _i('tool', '/tools/position-size-calculator.html', 'Position size and risk calculator',
       'Units to trade for a fixed loss, the break-even win rate, and what a gap does.',
       '2027-01-01', topics=('execution', 'risk')),
    _i('tool', '/tools/drawdown-recovery-calculator.html', 'Drawdown and recovery calculator',
       'Paste returns to see every fall from a high, and what it takes to climb back.',
       '2027-01-01', topics=('risk', 'portfolio')),
    _i('tool', '/tools/transaction-cost-calculator.html', 'Backtest transaction cost and slippage calculator',
       'What spread, impact and delay leave of a gross return.',
       '2027-01-01', topics=('execution', 'overfitting')),
    # --- data ---
    _i('index', '/quantum-signals.html', 'Daily signals',
       '180 US stocks scored on 30 technical checks after each close. Filter, sort and download.',
       '2026-03-13', '2027-01-01', topics=('signals',), daily=True),
    _i('index', '/indices/signal-breadth.html', 'Signal Breadth Index',
       'The share of those stocks that reach 22 of 30, with full history.',
       '2026-08-08', '2027-01-01', topics=('breadth', 'signals'), daily=True),
    _i('index', '/indices/sector-confluence.html', 'Sector Confluence Index',
       'The same scores averaged by sector and tracked over time.',
       '2026-08-08', '2027-01-01', topics=('signals', 'breadth'), daily=True),
    _i('index', '/datasets.html', 'Datasets',
       'Every file the site publishes, what each column means, and which observations had errors.',
       '2027-01-01', topics=('breadth', 'signals')),
    # --- topic guides ---
    _i('topic', '/topics/trading-risk-management.html', 'Trading risk management',
       'How much to risk, how long a losing run can last, and how to tell whether an account can survive it.', '2027-01-02', topics=('risk', 'sizing')),
    _i('topic', '/topics/backtesting-strategy-validation.html', 'Backtesting and strategy validation',
       'The ways a backtest goes wrong, in the order worth checking them.', '2027-01-02', topics=('overfitting', 'sharpe', 'statistics', 'verification')),
    _i('topic', '/topics/portfolio-optimization.html', 'Portfolio optimization',
       'What you really hold, six ways to set weights, and how to test them.', '2027-01-02', topics=('portfolio',)),
    _i('topic', '/topics/quantitative-trading.html', 'Quantitative trading',
       'From a written rule to an honest test, with the results of ours.', '2027-01-02', topics=('rules', 'execution', 'microstructure')),
    _i('topic', '/topics/market-breadth-signals.html', 'Market breadth and technical signals',
       'Breadth indicators compared, and what daily signals are worth.', '2027-01-02', topics=('breadth', 'signals')),
    # --- site ---
    _i('site', '/reproducibility.html', 'Reproducibility', 'Code, commands and expected output for each method.', '2026-08-08', '2027-01-02'),
    _i('site', '/tools/embed.html', 'Embed a calculator', 'The trading simulator and other calculators for your own page, free and without tracking.', '2027-01-02'),
    _i('site', '/methodology.html', 'Methodology', 'How the daily scan works, what the data is, and what the site does not do.', '2026-08-07', '2027-01-01'),
    _i('site', '/editorial-policy.html', 'Editorial policy', 'Corrections, funding, sources and the use of AI tools.', '2026-08-16', '2027-01-02'),
    _i('site', '/about.html', 'About QuantMedia', 'What the site is, who runs it and what has gone wrong so far.', '2026-08-07', '2027-01-02'),
    _i('site', '/author/cemil-erturk.html', 'Cemil Ertürk', 'The author.', '2026-08-16', '2027-01-01'),
    _i('site', '/contact.html', 'Contact', 'Questions and error reports.', '2026-08-07', '2027-01-01'),
    _i('site', '/privacy.html', 'Privacy policy', 'Analytics, advertising and email.', '2026-08-07', '2027-01-02'),
]

MONTHS = 'January February March April May June July August September October November December'.split()


def _weekly():
    """Weekly reports that an editor has approved, from content/weekly/. Drafts are
    invisible, except in a local copy built with QM_WEEKLY_PREVIEW set."""
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'content', 'weekly')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith('.json'):
            with open(os.path.join(d, f), encoding='utf-8') as h:
                r = json.load(h)
            if r['approved'] or os.environ.get('QM_WEEKLY_PREVIEW'):
                b, e = r['facts']['breadth'], r['week_end']
                yield _i('weekly', f'/weekly/{e}.html', f'Weekly Market Intelligence: {int(e[8:])} {MONTHS[int(e[5:7]) - 1]} {e[:4]}',
                         f'Signal Breadth {b["start"]:.1f}% to {b["end"]:.1f}%, {len(r["facts"]["signals"]["new"])} new signals and {len(r["facts"]["signals"]["gone"])} gone.', r['approved_on'] or e, topics=('breadth', 'signals'))


ITEMS += _weekly()

# Listing pages built from the registry itself.
HUBS = {
    '/': 'QuantMedia', '/papers.html': 'Research library', '/tools/': 'Calculators', '/reports/': 'Verification reports',
    '/topics/': 'Topic guides',
}
# The weekly page exists once a report has been approved, never as an empty archive.
if any(i['kind'] == 'weekly' for i in ITEMS):
    HUBS['/weekly/'] = 'Weekly Market Intelligence'
# On disk but deliberately outside the sitemap.
UNLISTED = {'404.html', 'search.html', 'googleec1d57261eae6556.html'}

BY_URL = {i['url']: i for i in ITEMS}
RESEARCH = ('study', 'experiment', 'paper', 'report', 'explainer')


def of(*kinds):
    return [i for i in ITEMS if i['kind'] in kinds]


def count(*kinds):
    return len(of(*kinds))


def packages():
    """Distinct code packages, with the number of tests on each."""
    out = {}
    for i in ITEMS:
        if i['code']:
            out[i['code']] = i['tests']
    return out


def defects():
    return sum(i.get('defects', 0) for i in ITEMS)


def related(url, n=4):
    """Closest topic match first; ties prefer a different kind, then newer."""
    me = BY_URL[url]
    scored = []
    for i in ITEMS:
        if i['url'] == url or i['kind'] in ('site', 'topic', 'weekly'):
            continue
        shared = len(set(i['topics']) & set(me['topics']))
        if shared:
            union = len(set(i['topics']) | set(me['topics']))
            scored.append((-shared / union, i['kind'] == me['kind'], [-int(x) for x in i['revised'].split('-')], i['url'], i))
    out, kinds = [], {}
    for *_, i in sorted(scored, key=lambda t: t[:4]):
        if kinds.get(i['kind'], 0) < 2:
            kinds[i['kind']] = kinds.get(i['kind'], 0) + 1
            out.append(i)
    return out[:n]


def guide(url):
    """The topic guide closest to a page, or None."""
    me, best = BY_URL[url], None
    if me['kind'] in ('topic', 'site'):
        return None
    for g in of('topic'):
        n = sum(1 / (1 + k) for k, t in enumerate(me['topics']) if t in g['topics'])
        if n and (best is None or n > best[0]):
            best = (n, g)
    return best and best[1]


WORDS = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen '
         'sixteen seventeen eighteen nineteen twenty').split()


def words(n):
    return WORDS[n] if n < len(WORDS) else str(n)

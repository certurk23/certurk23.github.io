"""The trading-rule studies. Every figure is read from the committed outputs of
quantmedia-research/trading-rules, so text and results cannot drift."""
import charts
from catalog import GITHUB
from page_content_studies import _json
from tool_pages import refs, table
from tool_pages2 import code

PKG = f'{GITHUB}/trading-rules'
L = lambda n: _json('trading-rules', 'outputs', n + '.json')
pc = lambda v, d=1, s='+': f'{100 * v:{s}.{d}f}%'.replace('-', '&minus;')
share = lambda v, d=0: f'{100 * v:.{d}f}%'
span = lambda e, d=1: f'{pc(e["low"], d)} to {pc(e["high"], d)}'
pv = lambda p: '&lt;0.001' if p < .001 else f'{p:.3f}' if p < .1 else f'{p:.2f}'
FRENCH = 'French, K. R. Data Library: <em>49 Industry Portfolios [Daily]</em> and <em>Fama/French 3 Factors [Daily]</em>, built from the October 2026 CRSP database. <a href="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html" rel="noopener">mba.tuck.dartmouth.edu</a>, downloaded 2 January 2027.'
STW = 'Sullivan, R., Timmermann, A. and White, H. (1999). “Data-Snooping, Technical Trading Rule Performance, and the Bootstrap.” <em>Journal of Finance</em> 54(5), 1647–1691.'
BLL = 'Brock, W., Lakonishok, J. and LeBaron, B. (1992). “Simple Technical Trading Rules and the Stochastic Properties of Stock Returns.” <em>Journal of Finance</em> 47(5), 1731–1764.'
HOLM = 'Holm, S. (1979). “A Simple Sequentially Rejective Multiple Test Procedure.” <em>Scandinavian Journal of Statistics</em> 6(2), 65–70.'
LM = 'Lo, A. W. and MacKinlay, A. C. (1990). “When Are Contrarian Profits Due to Stock Market Overreaction?” <em>Review of Financial Studies</em> 3(2), 175–205.'
MG = 'Moskowitz, T. J. and Grinblatt, M. (1999). “Do Industries Explain Momentum?” <em>Journal of Finance</em> 54(4), 1249–1290.'


def setup(extra=''):
    """Shared by the three pages, in short. The full text is the protocol."""
    return f'''
  <h2>Data and method</h2>
  <ul>
    <li><strong>49 US industry portfolios,</strong> daily, from the Kenneth R. French Data Library. They are built from CRSP and contain every listed US company of the day, including those that later failed or were delisted. A test on today&rsquo;s large stocks would contain only the winners.</li>
    <li><strong>Two periods.</strong> 1970 to 1999 for development, and 3 January 2000 to 30 October 2026 for the test: 6,748 trading days. Conclusions come from the second.</li>
    <li><strong>No look-ahead.</strong> A signal at the close of one day is traded at the close of the next, and earns its first return the day after that. Portfolio returns are slightly autocorrelated because some stocks trade late, and an immediate fill would count that as profit.</li>
    <li><strong>Costs</strong> of 5 basis points for every purchase and every sale, unless stated otherwise. Long or in cash, never short.</li>
    <li><strong>Timing gain</strong> is the main measure: what a rule earned each year above a portfolio that held the same average exposure all the time. A rule that is in the market 70% of the time gets no credit for a rising market, only for choosing the right 70%.</li>
    <li><strong>Uncertainty</strong> from 2,000 block-bootstrap resamples (blocks of 21 days, all industries together). Several tests are corrected with Holm&rsquo;s method.</li>{extra}
  </ul>
  <p>The hypotheses, rules and settings were <a href="{PKG}/PROTOCOL.md">written down and committed</a> before any result was calculated, on the same day. That is weaker than a registration with a third party, and the history of the repository shows the order.</p>'''


def limits(*own):
    return '''
  <h2>What this does not show</h2>
  <ul>''' + ''.join(f'<li>{x}</li>' for x in own) + '''
    <li><strong>Industries are not single stocks.</strong> An industry portfolio is smoother than a stock, so a rule could behave differently on one company. The choice avoids survivorship bias, and this is its price.</li>
    <li><strong>Not a tradable history.</strong> US sector funds have existed since 1998. Before that, holding these portfolios meant buying hundreds of stocks.</li>
    <li><strong>Closing prices only.</strong> Rules that use intraday highs, volume or short selling were not tested. Tax and market impact are left out.</li>
  </ul>'''


def series(here):
    items = [('/learn/does-rsi-still-work.html', 'Does RSI still work in US stocks?', 'Published 2 January 2027'), ('/learn/moving-average-crossover-failure-rate.html', 'How often do moving average crossovers fail?', 'Published 2 January 2027'),
             ('/learn/technical-analysis-vs-random-entry.html', 'Does technical analysis beat random entry?', 'Published 2 January 2027'), (None, 'How many backtests are too many?', 'Calculated, write-up due by March 2027'), (None, 'Does combining more indicators improve returns?', 'Calculated, write-up due by March 2027'),
             (None, 'How much does slippage destroy trading performance?', 'Calculated, write-up due by March 2027'), (None, 'Can machine learning beat simple trading rules?', 'Planned'), (None, 'How reliable are AI-generated trading strategies?', 'Planned')]
    return '''
  <h2>The series</h2>
  <p>This is one of eight studies that share the same data and rules. Each is published whatever it shows.</p>''' + table(['Study', 'Status'], [(t if u in (None, here) else f'<a href="{u}">{t}</a>', s) for u, t, s in items], num=False)


RUN = code("""
git clone https://github.com/certurk23/certurk23.github.io
cd certurk23.github.io/quantmedia-research/trading-rules
pip install -r ../requirements-verified.txt
python data.py      # downloads the two public files, prints their checksums
python run.py       # writes outputs/
python check.py     # recalculates the headline numbers a second way
""")


# ---- 1 ----------------------------------------------------------------------------
def rsi_body():
    D = L('rsi')
    a, b = D['rules']['RSI(14) reversal'], D['rules']['RSI(2) reversal']
    dec = list(a['decades'])
    rows = [(f'{n}, {d}', 100 * r['decades'][d]['net']['low'], 100 * r['decades'][d]['net']['value'], 100 * r['decades'][d]['net']['high'], c) for n, r, c in (('RSI(14)', a, 'l1'), ('RSI(2)', b, 'l2')) for d in dec]
    fig = charts.figure('What timing with RSI added, decade by decade', 'Timing gain in % a year, after costs. Point: estimate. Line: 95% interval. Zero means no better than holding the same exposure all the time.',
                        charts.both(lambda **kw: charts.intervals(rows, -10, 8, 'Timing gain, % a year', 'Twelve estimates. Both rules lost in the 1970s and 1980s; from 2000 on every interval includes zero.', **kw), dict(W=360, L=0, RH=40)),
                        '<span><i></i>RSI(14): buy below 30, sell above 50</span><span><i class="s2"></i>RSI(2): buy below 10, sell above 50</span>')
    row = lambda n, r: (n, pc(r['net']['value']), span(r['net']), pv(r['p_holm']), pc(r['gross']['value']), share(r['exposure']), f'{r["turnover"]:.0f}x')
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>Not measurably. From 2000 to October 2026, buying US industries when RSI(14) fell below 30 added {pc(a['net']['value'])} a year after costs over simply holding the same average exposure, with a 95% interval of {span(a['net'])}.
    The faster RSI(2) version added {pc(b['net']['value'])} ({span(b['net'])}). Neither can be told apart from zero.</p>
    <p>&ldquo;Still&rdquo; is the wrong word, too. From 1970 to 1999 both rules lost money against the same exposure: {pc(a['development']['value'])} and {pc(b['development']['value'])} a year, with intervals entirely below zero.</p></div>

  <h2>Key findings</h2>
  <ul>
    <li><strong>An oversold reading was followed by ordinary returns.</strong> After RSI(14) first closed below 30, the next ten trading days returned {pc(a['ten_day_all'] + a['ten_day_excess'], 2)} on average, against {pc(a['ten_day_all'], 2)} for all ten-day periods. Prices were higher {share(a['ten_day_up'])} of the time, against {share(a['ten_day_up_all'])} on any day.</li>
    <li><strong>The signal was not rare.</strong> It fired {a['signals']:,} times across 49 industries in the test period, and the RSI(2) signal {b['signals']:,} times. The result is not a shortage of cases.</li>
    <li><strong>Costs took most of what RSI(2) earned.</strong> Before costs it added {pc(b['gross']['value'])} a year. It trades its whole position {b['turnover']:.0f} times a year, so 5 basis points a trade leave {pc(b['net']['value'])}.</li>
    <li><strong>Behaviour changed around 2000.</strong> Industries tended to keep moving in the same direction before, and did not after. Buying weakness was the wrong side of the first regime, and about neutral in the second.</li>
  </ul>

  <h2>Results in the test period</h2>
''' + table(['Rule', 'Timing gain a year', '95% interval', 'p, corrected', 'Before costs', 'Time in market', 'Turnover a year'], [row('RSI(14) below 30, until above 50', a), row('RSI(2) below 10, until above 50', b)], '3 January 2000 to 30 October 2026, 49 industries, 5 basis points a trade.') + f'''
  <p>Held on its own, the RSI(14) rule is in the market only {share(a['exposure'])} of the time and had a Sharpe ratio of {a['sharpe']:.2f}, against {a['sharpe_buy_hold']:.2f} for holding all industries. Timing gain is the fairer comparison, because it does not punish a rule for being mostly in cash.</p>
{fig}
''' + table(['Decade', 'RSI(14), after costs', 'Interval', 'RSI(2), after costs', 'Interval'], [(d, pc(a['decades'][d]['net']['value']), span(a['decades'][d]['net']), pc(b['decades'][d]['net']['value']), span(b['decades'][d]['net'])) for d in dec], 'Timing gain in % a year. The 2020s end in October 2026. Decades were not separate tests, so read them as description.') + f'''

  <h2>Does trading at once change the answer?</h2>
  <p>The protocol waits a day before trading. Filling at the signal&rsquo;s own close gives {pc(a['immediate']['value'])} a year for RSI(14) ({span(a['immediate'])}) and {pc(b['immediate']['value'])} for RSI(2) ({span(b['immediate'])}) after costs. Both intervals still include zero.
  In the development period an immediate fill made RSI(2) much worse, {pc(b['immediate_gross_development']['value'])} a year before costs. That is what late-trading stocks and industry momentum do to a rule that buys falling prices.</p>

  <h2>How RSI is calculated here</h2>
  <div class="qm-formula">up_t   = max(P_t - P_(t-1), 0)        down_t = max(P_(t-1) - P_t, 0)
U, D   = averages of up and down over n days, then Wilder's smoothing:
         U_t = U_(t-1) + (up_t - U_(t-1)) / n,  and the same for D
RSI    = 100 * U / (U + D)</div>
  <p>RSI(14) with a line at 30 is the setting Welles Wilder proposed in 1978. RSI(2) with a line at 10 is the popular short-term variant. Both were fixed before looking at the data, and we tried no others for this study.</p>
{code("""
import numpy as np

def rsi(price, n=14):
    change = np.diff(price)
    up, down = np.maximum(change, 0), np.maximum(-change, 0)
    u, d = up[:n].mean(), down[:n].mean()
    out = [np.nan] * n + [100 * u / (u + d)]
    for t in range(n, len(change)):
        u, d = u + (up[t] - u) / n, d + (down[t] - d) / n
        out.append(100 * u / (u + d))
    return np.array(out)

price = 100 * np.cumprod(1 + np.random.default_rng(1).normal(0.0003, 0.012, 300))
print("last five RSI(14) values:", rsi(price)[-5:].round(1))
""")}
{setup()}

  <h2>Why others find that it works</h2>
  <ul>
    <li><strong>They count the market.</strong> US stocks rose in {share(a['ten_day_up_all'])} of all ten-day periods since 2000. A rule that buys at random will also show that many winners.</li>
    <li><strong>They test the survivors.</strong> Buying dips works beautifully on companies that are known to have recovered.</li>
    <li><strong>They report the best setting.</strong> With a dozen values for the length and the line, one of them will look good by chance. Our <a href="/tools/backtest-overfitting-calculator.html">overfitting calculator</a> measures that.</li>
  </ul>
''' + limits('<strong>Two settings of one indicator.</strong> Other lengths, lines or exits could do better or worse. Searching for one on this data would prove nothing.',
             '<strong>A gain smaller than about two points a year could hide here.</strong> The intervals are that wide. &ldquo;No measurable effect&rdquo; is not &ldquo;proof of none&rdquo;.') + f'''
  <h2>Reproduce it</h2>
  <p>The <a href="{PKG}">code</a> downloads the two public files and needs about a minute. The results behind this page are in <a href="/quantmedia-research/trading-rules/outputs/rsi.json" download>rsi.json</a>. We may not pass on the returns themselves.</p>
{RUN}
{series('/learn/does-rsi-still-work.html')}
''' + refs('Wilder, J. W. (1978). <em>New Concepts in Technical Trading Systems</em>. Trend Research.', FRENCH, LM, MG, HOLM)


# ---- 2 ----------------------------------------------------------------------------
def crossover_body():
    D = L('crossovers')['rules']
    ks = list(D)
    lab = {'SMA 10/50': '10 and 50 days', 'SMA 20/100': '20 and 100 days', 'SMA 50/200': '50 and 200 days', 'Price over SMA 200': 'Price and 200 days'}
    t = {k: D[k]['test'] for k in ks}
    g, w, f1 = t['SMA 50/200'], t['Price over SMA 200'], t['SMA 10/50']
    total = sum(x['trades'] for x in t.values())
    fig = charts.figure('Share of trades that lost money', 'Point: share of completed trades that lost after costs, 2000 to 2026. Line: 95% interval, resampling calendar years.',
                        charts.both(lambda **kw: charts.intervals([(lab[k], 100 * t[k]['interval'][0], 100 * t[k]['failed'], 100 * t[k]['interval'][1], 'l1') for k in ks], 30, 75, 'Failed trades, %', 'Four rules. Between 49% and 66% of trades failed.', fmt='{:.0f}%', **kw), dict(W=360, L=0, RH=44)))
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>About half the time or more. On US industries from 2000 to October 2026, {share(f1['failed'])} of 10/50-day crossover trades lost money after costs, {share(t['SMA 20/100']['failed'])} of 20/100-day trades and {share(g['failed'])} of 50/200-day trades, the &ldquo;golden cross&rdquo;.
    Trading the 200-day line with the price itself failed {share(w['failed'])} of the time.</p>
    <p>Failing often is not the same as losing money: the average winner was {min(t[k]['win'] / -t[k]['loss'] for k in ks):.1f} to {max(t[k]['win'] / -t[k]['loss'] for k in ks):.1f} times the average loser. But none of the four rules beat holding the same exposure without any timing.</p></div>

  <h2>Key findings</h2>
  <ul>
    <li><strong>Quick reversals are the problem.</strong> Trades that ended within ten trading days failed {share(min(t[k]['short_failed'] for k in ks))} to {share(max(t[k]['short_failed'] for k in ks))} of the time. For the price against its 200-day average, {share(w['short'])} of all trades were that short.</li>
    <li><strong>A few trades carry the result.</strong> The best 5% of the 10/50-day trades brought in {share(f1['top5_share'])} of the total of all trades. Missing them changes the outcome completely.</li>
    <li><strong>Costs hardly change the failure rate.</strong> Going from 5 to 20 basis points a side moves the 50/200-day rate from {share(g['costs']['5'], 1)} to {share(g['costs']['20'], 1)}. These trades fail because of the price, not the spread.</li>
    <li><strong>It was much the same before.</strong> From 1970 to 1999 the rates were {share(min(D[k]['development']['failed'] for k in ks))} to {share(max(D[k]['development']['failed'] for k in ks))}.</li>
  </ul>

  <h2>Failure rates</h2>
{fig}
''' + table(['Crossover', 'Trades', 'Failed', 'Average win', 'Average loss', 'Median length', 'Ended within 10 days'], [(lab[k], f'{t[k]["trades"]:,}', share(t[k]['failed'], 1), pc(t[k]['win']), pc(t[k]['loss']), f'{t[k]["median_days"]:.0f} days', share(t[k]['short'])) for k in ks], f'{total:,} completed trades in 49 industries, 2000 to October 2026, 5 basis points a side.') + f'''
  <p>A trade runs from the day after the faster average rises above the slower one until the day after it falls back. It fails if it ends with a loss, counting dividends and costs. Trades still open at the end are left out, because nobody knows how they finish.</p>
''' + table(['Crossover', 'Trades up to 10 days that failed', 'Longer trades that failed'], [(lab[k], share(t[k]['short_failed']), share(t[k]['long_failed'])) for k in ks], 'A crossover that survives its first two weeks is close to a coin flip with a better payoff.') + f'''

  <h2>Do crossovers pay anyway?</h2>
  <p>A low hit rate is normal for following trends, and it can be worth it if the winners are large enough. So the real test is whether the timing added anything.</p>
''' + table(['Crossover', 'Timing gain a year', '95% interval', 'p, corrected', 'Time in market', 'Sharpe', 'Sharpe, always invested'], [(lab[k], pc(D[k]['net']['value']), span(D[k]['net']), pv(D[k]['p_holm']), share(D[k]['exposure']), f'{D[k]["sharpe"]:.2f}', f'{D[k]["sharpe_buy_hold"]:.2f}') for k in ks], 'Test period, after costs. Timing gain compares with holding the same average exposure all the time.') + f'''
  <p>All four estimates are slightly negative and none differs reliably from zero. The Sharpe ratios are a little higher than for staying invested, {min(D[k]['sharpe'] for k in ks):.2f} to {max(D[k]['sharpe'] for k in ks):.2f} against {D[ks[0]]['sharpe_buy_hold']:.2f}, because the rules were out of the market in parts of 2001, 2002 and 2008 and risk was lower.
  They also earned {share(min(D[k]['excess_return'] for k in ks), 1)} to {share(max(D[k]['excess_return'] for k in ks), 1)} a year above cash, against {share(D[ks[0]]['excess_return_buy_hold'], 1)} for staying in. What they offered was a smaller position, not better timing.</p>
  <p>Before 2000 the 10/50-day rule did add {pc(D['SMA 10/50']['net_development']['value'])} a year ({span(D['SMA 10/50']['net_development'])}). That is the evidence older books rest on. It did not continue.</p>

  <h2>What to do with this</h2>
  <ul>
    <li><strong>Expect losing runs.</strong> At a failure rate of {share(f1['failed'])}, a run of eight losses or more turns up in about a third of all stretches of 100 trades. The <a href="/tools/position-size-calculator.html">position size calculator</a> gives the exact chance, and the <a href="/tools/monte-carlo-trading-simulator.html">simulator</a> shows what it does to an account.</li>
    <li><strong>Do not judge a rule by its hit rate.</strong> Combine it with the size of wins and losses: that is <a href="/tools/trading-expectancy-calculator.html">expectancy</a>.</li>
    <li><strong>Compare with the same exposure.</strong> A rule that is invested two thirds of the time in a rising market will look profitable without any skill.</li>
  </ul>
{setup(' <li><strong>The interval for a failure rate</strong> resamples whole calendar years, because crossovers in different industries happen together.</li>')}
''' + limits('<strong>Four settings.</strong> The pairs are the common ones. We did not look for better ones, since the best of many would only show how many we tried.',
             '<strong>The trades are not independent.</strong> When the market turns, many industries cross in the same week. The {0} trades carry far less information than {0} separate ones.'.format(f'{total:,}')) + f'''
  <h2>Reproduce it</h2>
  <p>The <a href="{PKG}">code</a> is public, and the results behind this page are in <a href="/quantmedia-research/trading-rules/outputs/crossovers.json" download>crossovers.json</a>.</p>
{RUN}
{series('/learn/moving-average-crossover-failure-rate.html')}
''' + refs(BLL, STW, FRENCH, HOLM)


# ---- 3 ----------------------------------------------------------------------------
def random_body():
    D = L('random')
    R = D['rules']
    order = sorted(R, key=lambda k: -R[k]['gross'])
    best = D['best_in_development']
    bt = best['test']
    won = sum(v['p_holm'] < .05 for v in R.values())
    alone = [k for k in order if R[k]['p'] < .05]
    fig = charts.figure('Twelve rules against a thousand random versions of each', 'Point: what the rule earned by timing, in % a year before costs. Line: the middle 90% of its random versions.',
                        charts.both(lambda **kw: charts.intervals([(k, 100 * R[k]['random_5'], 100 * R[k]['gross'], 100 * R[k]['random_95'], 'l2') for k in order], -2.5, 2.5, 'Timing gain, % a year, before costs', 'One of twelve points lies just beyond the right end of its random range; one lies near the left end.', **kw), dict(W=360, L=0, RH=40)))
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>Not in this test. We compared twelve textbook rules with 1,000 randomly timed copies of each, on US industries from 2000 to October 2026. {"None" if not won else won} of the twelve beat random entry once we allow for having tested twelve. One, {alone[0].replace(" reversal", "")}, came close on its own (p = {R[alone[0]]['p']:.3f}, {R[alone[0]]['p_holm']:.2f} after correction), and trading costs took {share(1 - R[alone[0]]['net'] / R[alone[0]]['gross'])} of its gain.</p>
    <p>The rule that had worked best from 1970 to 1999, holding while the price is above its 20-day average, was the worst of the twelve afterwards: it lost {pc(-bt['value'], 1, '')} a year against the same exposure.</p></div>

  <h2>Key findings</h2>
  <ul>
    <li><strong>The past ranking was worse than useless.</strong> The rank correlation between how the twelve rules did before 2000 and after is {D['rank_correlation']:.2f}'''.replace('is -', 'is &minus;') + f'''. The leaders became the laggards. Twelve related rules are few, so treat the exact number with care.</li>
    <li><strong>Trend rules worked, then stopped.</strong> Before 2000 eight of the nine trend and momentum rules added to returns after costs. After 2000 none of them did.</li>
    <li><strong>Reversal rules did the opposite.</strong> All three lost before 2000 and gained slightly after, by amounts that chance explains.</li>
    <li><strong>Random entry is a hard opponent.</strong> Nine in ten random versions of a rule land within about two points a year of zero. Anything inside that band is noise.</li>
  </ul>

  <h2>How the comparison works</h2>
  <p>Take the days on which a rule was in the market, and slide the whole pattern forward by a random number of days, the same for every industry, wrapping around at the end. The copy makes the same number of trades, holds each for the same time and is invested just as often. The only thing it lacks is the connection between the signal and what the price did next. Do this 1,000 times and you have what the rule would earn if its timing were worthless.</p>
  <p>A rule beats random entry if it does better than 95% of its copies, after correcting for twelve attempts.</p>

  <h2>Results</h2>
{fig}
''' + table(['Rule', 'Timing gain', 'Beats this share of random versions', 'p', 'p, corrected', 'After costs', '1970 to 1999, after costs'], [(k, pc(R[k]['gross']), share(R[k]['beats']), pv(R[k]['p']), pv(R[k]['p_holm']), pc(R[k]['net']), pc(R[k]['net_development'])) for k in order], 'In % a year. Test period 2000 to October 2026 unless stated. Costs are 5 basis points a trade.') + f'''
  <p>The comparison with random entry uses returns before costs, which favours the rules: a random version trades exactly as often, so costs would fall on both alike. After costs, three rules are above zero and nine below.</p>

  <h2>Picking the winner of the past</h2>
  <p>Suppose you had tested these twelve rules in December 1999 and chosen the best. You would have picked {best['rule'].lower().replace('ema', 'EMA')}, with {pc(best['development'])} a year after costs over thirty years and 49 industries. From then on it made {pc(bt['value'])} a year, interval {span(bt)}. It finished in place {best['rank_in_test']} of 12.</p>
  <p>Thirty years is a long backtest, and the rule was simple and well known. Neither protected it. This is a different failure from <a href="/tools/backtest-overfitting-calculator.html">overfitting</a>: the effect was probably real and then went away.</p>

  <h2>The twelve rules</h2>
''' + table(['Rule', 'In the market when', 'Time in market', 'Trades its position'], [(n, d, share(R[n]['exposure']), f'{R[n]["turnover"]:.0f} times a year') for n, d in [
        ('RSI(14) reversal', 'RSI(14) closed below 30, until it is above 50'), ('RSI(2) reversal', 'RSI(2) closed below 10, until it is above 50'), ('Bollinger reversal', 'Close below the 20-day mean minus 2 deviations, until above the mean'),
        ('SMA 10/50', '10-day average above the 50-day'), ('SMA 20/100', '20-day average above the 100-day'), ('SMA 50/200', '50-day average above the 200-day'), ('Price over SMA 200', 'Close above its 200-day average'), ('Price over EMA 20', 'Close above its 20-day exponential average'),
        ('MACD(12,26,9)', 'MACD line above its signal line'), ('Donchian 20/10', 'Closed at a 20-day high, until a 10-day low'), ('Momentum 21', 'Higher than 21 trading days ago'), ('Momentum 252', 'Higher than 252 trading days ago')]], num=False) + f'''
  <p>These are standard settings, fixed in advance. None was chosen because it did well here, and none was dropped because it did badly.</p>

  <h2>Try it on your own rule</h2>
  <p>The test takes a few lines. Give it a yes-or-no position for each day, already delayed so that it uses no future price, and the daily returns.</p>
{code("""
import numpy as np

def beats_random_entry(position, returns, draws=1000, seed=0):
    p, r = np.asarray(position, float), np.asarray(returns, float)
    p = p - p.mean()                                  # credit for timing only
    actual = 252 * (p * r).mean()
    shifts = np.random.default_rng(seed).integers(len(p) // 20, len(p) - len(p) // 20, draws)
    random = np.array([252 * (np.roll(p, s) * r).mean() for s in shifts])
    return actual, (random < actual).mean(), (1 + (random >= actual).sum()) / (1 + draws)

rng = np.random.default_rng(3)
returns = rng.normal(0.0003, 0.01, 5000)
price = np.cumprod(1 + returns)
above = price > np.convolve(price, np.ones(50) / 50)[:5000]
held = np.r_[0, 0, above[:-2]]                        # signal today, trade tomorrow, earn the day after
gain, share, p = beats_random_entry(held, returns)
print(f"timing gain {gain:+.2%} a year, beats {share:.0%} of random versions, p = {p:.2f}")
""")}
{setup()}
''' + limits('<strong>Twelve rules, not technical analysis as a whole.</strong> Discretionary chart reading, pattern rules and combinations were not tested.',
             '<strong>Modest effects could be missed.</strong> To stand out here, a rule needed roughly one and a half points a year of timing gain.',
             '<strong>A shift keeps the market&rsquo;s own history fixed.</strong> It answers whether the timing was good in this history, not whether another history would have been kinder.') + f'''
  <h2>Reproduce it</h2>
  <p>The <a href="{PKG}">code</a> is public, and the results behind this page are in <a href="/quantmedia-research/trading-rules/outputs/random.json" download>random.json</a>. A <a href="{PKG}/check.py">second script</a>, written separately, recalculates the headline numbers and stops if any differs.</p>
{RUN}
{series('/learn/technical-analysis-vs-random-entry.html')}
''' + refs(BLL, STW, 'Park, C.-H. and Irwin, S. H. (2007). “What Do We Know About the Profitability of Technical Analysis?” <em>Journal of Economic Surveys</em> 21(4), 786–826.', MG, FRENCH, HOLM)

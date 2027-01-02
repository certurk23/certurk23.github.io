"""Bodies of the calculator pages.

Every number in a worked example is computed here, in Python, from the same
default inputs the form starts with. scripts/browser_checks.js then confirms the
JavaScript shows the same figures, so the two implementations check each other.
"""
import html
import math
from statistics import NormalDist

N = NormalDist()
EULER = 0.5772156649015329
esc = lambda s: html.escape(str(s), quote=True)


def field(name, label, value, hint='', kind='num', lo=None, hi=None, optional=False, private=False, file=False):
    """private: a balance, holding or return series. Never part of a shared link."""
    i = 'f-' + name
    attrs = f' data-kind="{kind}"' + (f' data-lo="{lo}"' if lo is not None else '') + (f' data-hi="{hi}"' if hi is not None else '') + (' data-optional' if optional else '') + (' data-private' if private else '') + (' data-file' if file else '')
    common = f'id="{i}" name="{name}"{attrs} aria-describedby="{i}-h {i}-err" autocomplete="off"'
    wide = ' style="grid-column:1/-1"' if kind in ('list', 'matrix', 'assets', 'table') else ''
    if wide:
        ctl = f'<textarea {common} spellcheck="false">{esc(value)}</textarea>'
    else:
        ctl = f'<input type="text" inputmode="decimal" value="{esc(value)}" {common}>'
    return (f'<div class="q-f"{wide}><label for="{i}">{label}</label>{ctl}'
            f'<small id="{i}-h">{hint}</small><div class="q-err" id="{i}-err" role="alert"></div></div>')


def select(name, label, options, value, hint='', kind='num'):
    i = 'f-' + name
    opts = ''.join(f'<option value="{v}"{" selected" if v == value else ""}>{t}</option>' for v, t in options)
    return (f'<div class="q-f"><label for="{i}">{label}</label><select id="{i}" name="{name}" data-kind="{kind}" aria-describedby="{i}-h">{opts}</select>'
            f'<small id="{i}-h">{hint}</small><div class="q-err" id="{i}-err" role="alert"></div></div>')


def tool(name, *groups):
    """groups: (title, fields...). Inputs on the left, results on the right; the
    first result tile is the answer and is set largest."""
    sets = ''.join(f'<fieldset><legend>{g[0]}</legend><div class="q-fields">{"".join(g[1:])}</div></fieldset>' for g in groups)
    return f'''
  <div class="q-tool">
    <form class="q-in2" data-tool="{name}" data-out="out-{name}" action="#" novalidate>
      {sets}
      <div class="q-btns"><button class="q-btn alt" type="reset">Reset to the example</button></div>
    </form>
    <div class="q-out" id="out-{name}" aria-live="polite">
      <div class="q-err"></div>
      <div class="q-res">
        <div class="q-tiles res"></div><p class="q-read"></p><div class="q-extra"></div>
        <details open><summary>Calculation, step by step</summary><pre class="q-steps" tabindex="0"></pre></details>
        <div class="q-btns"><button class="q-btn alt" type="button" data-act="csv">Download inputs and results (CSV)</button>
        <button class="q-btn alt" type="button" data-act="link">Copy a link to these inputs</button></div>
      </div>
      <noscript><p>The calculator needs JavaScript. The formula and a full worked example are below.</p></noscript>
    </div>
  </div>
  <p class="q-note">Everything is computed in your browser. Your inputs are not sent anywhere; a copied link keeps them after the # sign, which browsers do not transmit. Balances, holdings and pasted series are left out of links.</p>
'''


def table(head, rows, cap='', num=True):
    n = ' class="n"' if num else ''
    stack = not num and len(head) > 2                      # tables of prose become a list on phones
    cell = lambda i, c: f'<td{n}' + (f' data-h="{esc(head[i])}"' if stack and head[i] not in ('Detail', 'What each one asks') else '') + f'>{c}</td>'
    return (f'<div class="q-scroll"><table class="q-table{" q-stack" if stack else ""}">' + (f'<caption>{cap}</caption>' if cap else '')
            + '<thead><tr>' + ''.join(f'<th{n if i else ""}>{h}</th>' for i, h in enumerate(head)) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<th scope="row">{c}</th>' if i == 0 else cell(i, c) for i, c in enumerate(r)) + '</tr>' for r in rows)
            + '</tbody></table></div>')


SCRIPTS = '<script src="{math}"></script>\n<script src="{tools}"></script>'
FREQ = [('252', 'Daily (252 a year)'), ('52', 'Weekly (52 a year)'), ('12', 'Monthly (12 a year)'), ('4', 'Quarterly (4 a year)'), ('1', 'Not annualised (per observation)')]
BLDP14 = 'Bailey, D. H. and López de Prado, M. (2014). “The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality.” <em>Journal of Portfolio Management</em> 40(5), 94–107.'
BLDP12 = 'Bailey, D. H. and López de Prado, M. (2012). “The Sharpe Ratio Efficient Frontier.” <em>Journal of Risk</em> 15(2), 3–44.'
LO = 'Lo, A. W. (2002). “The Statistics of Sharpe Ratios.” <em>Financial Analysts Journal</em> 58(4), 36–52.'
MERTENS = 'Mertens, E. (2002). “Comments on Variance of the IID Estimator in Lo (2002).” Working paper, University of Basel.'


def refs(*r):
    return '<h2>References</h2><ul>' + ''.join(f'<li>{x}</li>' for x in r) + '</ul>'


def emax(n, sd):
    return sd * ((1 - EULER) * N.inv_cdf(1 - 1 / n) + EULER * N.inv_cdf(1 - 1 / (n * math.e)))


# ---- Deflated Sharpe ---------------------------------------------------------
def _dsr():
    sr, ppy, n, sk, ku, tr, sd = 1.2, 252, 1260, -0.4, 6, 50, 0.45
    f = math.sqrt(ppy)
    s, d = sr / f, math.sqrt(1 - sk * sr / f + (ku - 1) / 4 * (sr / f) ** 2)
    out = lambda k: N.cdf((s - (emax(k, sd / f) if k > 1 else 0)) * math.sqrt(n - 1) / d)
    b = emax(tr, sd / f)
    rows = [(f'{k:,}', f'{(emax(k, sd) if k > 1 else 0):.2f}', f'{100 * out(k):.1f}%') for k in (1, 5, 10, 50, 200, 1000)]
    return f'''
  <p class="qm-lede">If you test fifty versions of a strategy and keep the best, its Sharpe ratio is high partly because you
  picked it. The Deflated Sharpe Ratio asks whether the winner is better than the best result you would expect from fifty
  strategies with no skill at all.</p>
''' + tool('dsr',
        ('The winning strategy',
            field('sr', 'Best strategy\'s Sharpe ratio', sr, 'Annualised, unless you choose “per observation” below.'),
            select('ppy', 'Return frequency', FREQ, '252', 'Used to convert the annual Sharpe to one per observation.'),
            field('n', 'Number of returns', n, 'Return observations, not trades. Five years of daily returns is about 1,260.', 'int', 3),
            field('skew', 'Skewness', sk, 'Zero for a symmetric distribution. Negative means the bad days are the extreme ones.'),
            field('kurt', 'Kurtosis', ku, 'Ordinary kurtosis: a normal distribution is 3, not 0.', lo=1)),
        ('The search behind it',
            field('trials', 'Versions you tried', tr, 'Every variant you looked at, including the abandoned ones.', 'int', 1),
            field('sd', 'Spread of Sharpe across the versions', sd, 'Standard deviation of their Sharpe ratios, on the same scale as the first field.', lo=0),
            field('list', 'Or paste the Sharpe ratio of every version', '', 'Separated by spaces, commas or lines. This replaces the two fields above, and is the better input if you kept the results.', 'list', optional=True, private=True))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>The Sharpe to beat</strong> is what the luckiest of your trials would show with no skill. If your Sharpe is near it, the search explains the result.</li>
    <li><strong>The Deflated Sharpe Ratio</strong> is the probability that the true Sharpe is above that hurdle. 95% is a convention, not a law.</li>
    <li><strong>PSR against zero</strong> is the figure you would get by ignoring the search. The gap between the two is the cost of having looked fifty times.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">SR0 = sd * [ (1 - g) * Z(1 - 1/N) + g * Z(1 - 1/(N*e)) ]

DSR = Phi( (SR - SR0) * sqrt(n - 1) / sqrt(1 - g1*SR + (g2 - 1)/4 * SR^2) )

SR   Sharpe per observation      N    number of trials
sd   spread of Sharpe across trials, per observation
g    0.5772 (Euler-Mascheroni)   Z    inverse normal CDF
g1   skewness                    g2   kurtosis (normal = 3)</div>

  <h2>Worked example</h2>
  <p>The form opens with a strategy that shows an annualised Sharpe of {sr} over {n:,} daily returns, chosen as the best of {tr}
  versions whose Sharpe ratios had a standard deviation of {sd}.</p>
  <div class="qm-formula">per observation: SR = {sr} / sqrt({ppy}) = {s:.5f}     sd = {sd} / sqrt({ppy}) = {sd / f:.5f}
SR0 = {b:.5f} per observation  =  {b * f:.2f} annualised
denominator = {d:.5f}
z = ({s:.5f} - {b:.5f}) * sqrt({n - 1}) / {d:.5f} = {(s - b) * math.sqrt(n - 1) / d:.3f}
DSR = {100 * out(tr):.2f}%        PSR against zero = {100 * out(1):.2f}%</div>
  <p>Tested alone, the record looks close to certain. As the best of {tr} it is well short of 95%. Nothing about the returns changed.</p>
''' + table(['Versions tried', 'Sharpe to beat (annualised)', 'Deflated Sharpe Ratio'], rows, 'The same record with different trial counts.') + f'''
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>The trial count is on your honour.</strong> Leave out the versions you abandoned and the answer is too kind.</li>
    <li><strong>It assumes the trials are independent.</strong> Fifty settings of one moving average are not fifty ideas. Measuring the spread on your real trials handles much of this, because similar trials have similar Sharpe ratios.</li>
    <li><strong>It is strict.</strong> In <a href="/learn/dsr-trials-experiment.html">our simulations</a> it let 0.1% of no-skill winners through, and also missed most real edges of modest size. A low value means “not shown”, not “worthless”.</li>
    <li><strong>It assumes independent returns</strong> and says nothing about costs, capacity or whether the future resembles the sample.</li>
  </ul>
''' + refs(BLDP14, BLDP12, 'Bailey, D. H., Borwein, J. M., López de Prado, M. and Zhu, Q. J. (2014). “Pseudo-Mathematics and Financial Charlatanism.” <em>Notices of the AMS</em> 61(5), 458–471.')


# ---- Sharpe interval and track record ---------------------------------------
def _sharpe():
    sr, ppy, n, sk, ku, conf = 0.9, 12, 60, -0.5, 4.5, 0.95
    f = math.sqrt(ppy)
    s = sr / f
    v = 1 - sk * s + (ku - 1) / 4 * s * s
    se, z = math.sqrt(v / (n - 1)), N.inv_cdf((1 + conf) / 2)
    trl = 1 + v * (N.inv_cdf(conf) / s) ** 2
    rows = []
    for a in (0.5, 0.75, 1.0, 1.5, 2.0):
        for_v = lambda q: 1 + (1 - sk * a / math.sqrt(q) + (ku - 1) / 4 * a * a / q) * (N.inv_cdf(.95) / (a / math.sqrt(q))) ** 2
        rows.append((f'{a:.2f}', f'{math.ceil(for_v(12)):,}', f'{for_v(12) / 12:.1f}', f'{math.ceil(for_v(252)):,}', f'{for_v(252) / 252:.1f}'))
    rho = 0.2
    q = ppy
    adj = q / math.sqrt(q + 2 * sum((q - k) * rho ** k for k in range(1, q)))
    return f'''
  <p class="qm-lede">A Sharpe ratio is an estimate. This calculator shows the range of true values your record is compatible with, and how
  long a record you would need before “better than the benchmark” is a safe thing to say.</p>
''' + tool('sharpe',
        ('The record',
            field('sr', 'Observed Sharpe ratio', sr, 'Annualised, unless you choose “per observation”.'),
            select('ppy', 'Return frequency', FREQ, '12', 'How often returns are measured, not how often you trade.'),
            field('n', 'Number of returns', n, 'Five years of monthly returns is 60.', 'int', 3),
            field('rho', 'Autocorrelation of returns', 0, 'Correlation of each return with the one before. Smoothed or illiquid holdings are often 0.2 to 0.5.', lo=-0.95, hi=0.95)),
        ('Shape of the returns',
            field('skew', 'Skewness', sk, 'Zero if symmetric.'),
            field('kurt', 'Kurtosis', ku, 'A normal distribution is 3, not 0.', lo=1)),
        ('The claim to test',
            field('bench', 'Benchmark Sharpe ratio', 0, 'The value you want to be sure of beating. Same scale as above.'),
            field('conf', 'Confidence (%)', 95, 'Two-sided for the interval, one-sided for the track record.', 'pct', 50.1, 99.99))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>The interval</strong> is the honest version of a single Sharpe number. If it contains the benchmark, the record does not separate the two.</li>
    <li><strong>Minimum track record</strong> is the number of returns at which the Probabilistic Sharpe Ratio against your benchmark reaches the confidence you chose, if the Sharpe, skewness and kurtosis stay as they are.</li>
    <li><strong>Autocorrelation</strong> changes how a monthly Sharpe scales to a yearly one. Multiplying by √12 assumes there is none.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">V    = 1 - g1*SR + (g2 - 1)/4 * SR^2
SE   = sqrt( V / (n - 1) )
range = SR +/- Z((1 + c)/2) * SE
minimum track record = 1 + V * ( Z(c) / (SR - SR*) )^2

annualising factor for q periods with autocorrelation r:
q / sqrt( q + 2 * sum over k=1..q-1 of (q - k) * r^k )     =  sqrt(q) when r = 0

SR and SR* are per observation in all four lines.</div>

  <h2>Worked example</h2>
  <p>A fund reports an annualised Sharpe of {sr} over {n} monthly returns, with skewness {sk} and kurtosis {ku}.</p>
  <div class="qm-formula">SR   = {sr} / sqrt({ppy}) = {s:.5f} per month
V    = {v:.5f}
SE   = sqrt({v:.5f} / {n - 1}) = {se:.5f} per month  =  {se * f:.2f} annualised
95% range = {(s - z * se) * f:.2f} to {(s + z * se) * f:.2f} annualised
minimum track record = 1 + {v:.5f} * ({N.inv_cdf(conf):.4f} / {s:.5f})^2 = {trl:.1f}, so {math.ceil(trl)} months</div>
  <p>Five years of good results are compatible with a true Sharpe anywhere from about zero to nearly two. The record is
  {"long enough" if n >= trl else f"{math.ceil(trl) - n} months short"} for a one-sided claim that the true value is above zero.
  With an autocorrelation of {rho}, the factor of {f:.2f} would drop to {adj:.2f}, and a monthly Sharpe of {s:.2f} would be worth {s * adj:.2f} a year rather than {sr}.</p>
''' + table(['Annualised Sharpe', 'Months needed', 'Years', 'Days needed', 'Years'], rows, f'Record needed to show a Sharpe above zero at 95%, with skewness {sk} and kurtosis {ku}.') + f'''
  <p>Measuring daily instead of monthly shortens the wait only a little. What counts is elapsed time and the size of the edge, not the number of rows.</p>

  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>It is a large-sample approximation.</strong> Below about 30 returns, and with fat tails, the inputs themselves are unreliable. We <a href="/learn/psr-uncertainty-at-n-24.html">measured how unreliable</a>.</li>
    <li><strong>It covers one record.</strong> If this strategy was picked from several, use the <a href="/tools/deflated-sharpe-ratio-calculator.html">Deflated Sharpe calculator</a>.</li>
    <li><strong>The autocorrelation option corrects the scaling, not the interval.</strong> Strongly autocorrelated returns also widen the interval, so treat it as a minimum width.</li>
    <li><strong>It assumes the future process is the past one.</strong> No formula covers a change of regime.</li>
  </ul>
  <p>For the single question “how likely is it that the true Sharpe beats X?”, the <a href="/tools/probabilistic-sharpe-ratio-calculator.html">Probabilistic Sharpe Ratio calculator</a> shows the same mathematics from the other side.</p>
''' + refs(LO, MERTENS, BLDP12)


# ---- Portfolio ---------------------------------------------------------------
ASSETS = [('US equity', 40, 16), ('International equity', 20, 18), ('Government bonds', 25, 6), ('Corporate bonds', 10, 7), ('Gold', 5, 15)]
CORR = [[1, .8, -.1, .3, .05], [.8, 1, -.05, .35, .15], [-.1, -.05, 1, .6, .25], [.3, .35, .6, 1, .15], [.05, .15, .25, .15, 1]]


def _portfolio():
    w = [a[1] / 100 for a in ASSETS]
    v = [a[2] / 100 for a in ASSETS]
    k = range(5)
    cov = [[CORR[i][j] * v[i] * v[j] for j in k] for i in k]
    m = [sum(cov[i][j] * w[j] for j in k) for i in k]
    var = sum(w[i] * m[i] for i in k)
    vol, avg = math.sqrt(var), sum(w[i] * v[i] for i in k)
    share = [w[i] * m[i] / var for i in k]
    eq = share[0] + share[1]
    loss = N.inv_cdf(.95) * vol * math.sqrt(21 / 252)
    return f'''
  <p class="qm-lede">Weights tell you where the money is. This calculator tells you where the risk is, how much the holdings offset each
  other, and how the same assets look under three weighting rules that need no forecast.</p>
''' + tool('portfolio',
        ('Holdings',
            field('assets', 'Assets: name, weight %, annual volatility %', '\n'.join(f'{a}, {b}, {c}' for a, b, c in ASSETS), 'One per line. Negative weights are short positions. You can paste three columns from a spreadsheet.', 'assets', private=True),
            field('corr', 'Correlation matrix', '\n'.join('  '.join(f'{x:g}' for x in r) for r in CORR), 'Same order as the assets. Rows of numbers separated by spaces, tabs or commas.', 'matrix')),
        ('Loss estimate',
            field('value', 'Portfolio value', 100000, 'Any currency. Used only for the loss estimate.', lo=0, private=True),
            field('days', 'Loss horizon (trading days)', 21, '21 is about a month.', 'int', 1, 252),
            field('conf', 'Loss confidence (%)', 95, 'A loss larger than this is expected in the remaining share of periods.', 'pct', 50.1, 99.99))
    ) + f'''
  <p class="q-note">The example numbers are illustrative round figures, not estimates for any real fund. Replace them with your own.</p>
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Risk share</strong> splits total volatility among the holdings and adds to 100%. A holding whose risk share is twice its weight is twice as important as it looks.</li>
    <li><strong>Diversification ratio</strong> is the weighted average volatility divided by the actual one. At 1.00 the holdings move as one; 1.50 means diversification removes a third of the risk.</li>
    <li><strong>The three alternatives</strong> are reference points. Equal weight ignores risk, inverse volatility ignores correlation, and equal risk contribution uses both. None of them uses a return forecast, and none is a recommendation.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">variance            = sum over i, j of  w_i * w_j * vol_i * vol_j * corr_ij
risk share of i     = w_i * (Cov * w)_i / variance
diversification     = sum(|w_i| * vol_i) / portfolio volatility
loss at confidence c = Z(c) * volatility * sqrt(days / 252)
expected shortfall   = volatility * sqrt(days / 252) * pdf(Z(c)) / (1 - c)</div>

  <h2>Worked example</h2>
  <p>The form opens with a familiar mix: 60% in two equity funds, 35% in bonds and 5% in gold.</p>
''' + table(['Asset', 'Weight', 'Volatility', 'Risk share'], [(ASSETS[i][0], f'{100 * w[i]:.1f}%', f'{100 * v[i]:.1f}%', f'{100 * share[i]:.1f}%'.replace('-', '&minus;')) for i in k]) + f'''
  <p>Portfolio volatility is {100 * vol:.2f}%, against a weighted average of {100 * avg:.2f}%, so the diversification ratio is {avg / vol:.2f}.
  Equities are 60% of the money and {100 * eq:.0f}% of the risk. On normal returns, the 95% loss over 21 trading days is {100 * loss:.2f}%, or {100000 * loss:,.0f} on a portfolio of 100,000.</p>

  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Correlations are not constant.</strong> They tend to rise in a sell-off, which is when the diversification ratio matters most. Try your matrix again with the equity correlations at 0.95.</li>
    <li><strong>The loss figure assumes normal returns.</strong> Real tails are fatter, so it understates large losses, more so at 99% than at 95%.</li>
    <li><strong>Inputs are estimates.</strong> Weights that minimise estimated risk tend to disappoint: in <a href="/learn/hrp-drift-anatomy.html">our simulation</a> minimum variance delivered 13.6% more volatility than it promised.</li>
    <li><strong>A matrix can be impossible.</strong> If the correlations contradict one another the calculator says so instead of returning a number.</li>
  </ul>
''' + refs('Markowitz, H. (1952). “Portfolio Selection.” <em>Journal of Finance</em> 7(1), 77–91.',
           'Maillard, S., Roncalli, T. and Teïletche, J. (2010). “The Properties of Equally Weighted Risk Contribution Portfolios.” <em>Journal of Portfolio Management</em> 36(4), 60–70.',
           'Choueifaty, Y. and Coignard, Y. (2008). “Toward Maximum Diversification.” <em>Journal of Portfolio Management</em> 35(1), 40–51.')


# ---- Position size -----------------------------------------------------------
def streak(q, k, n):
    state, hit = [1.0] + [0.0] * (k - 1), 0.0
    for _ in range(n):
        hit += state[-1] * q
        state = [sum(state) * (1 - q)] + [x * q for x in state[:-1]]
    return hit


def _position():
    eq, r, e, s, t, c, gap, win, n = 25000, .01, 48.5, 46.1, 54.5, .04, .05, .45, 100
    per = e - s + c
    u = math.floor(eq * r / per)
    rr = (t - e - c) / per
    be = 1 / (1 + rr)
    gl = u * (e - s * (1 - gap) + c)
    rows = [(f'{k} in a row', f'{100 * (1 - (1 - r) ** k):.1f}%', f'{100 * (1 / (1 - r) ** k - 1):.1f}%', f'{100 * streak(1 - win, k, n):.1f}%') for k in (3, 5, 8, 10)]
    return f'''
  <p class="qm-lede">Decide what you can afford to lose first, and the number of shares follows. This calculator also shows two things a stop
  hides: what a price gap does, and how likely a long losing run is.</p>
''' + tool('position',
        ('Account',
            field('equity', 'Account value', eq, 'Any currency.', lo=0, private=True),
            field('risk', 'Risk on this trade (%)', 1, 'Share of the account lost if the stop is hit.', 'pct', 0.001, 99)),
        ('Trade',
            field('entry', 'Entry price', e, '', lo=0),
            field('stop', 'Stop price', s, 'Below the entry for a long position, above it for a short one.', lo=0),
            field('target', 'Target price', t, 'Used for reward to risk.', lo=0),
            field('cost', 'Round-trip cost per unit', c, 'Commission, spread and slippage, in price units.', lo=0),
            field('lot', 'Smallest tradable unit', 1, '1 for whole shares, 0.001 for fractional.', lo=0)),
        ('Assumptions',
            field('gap', 'Gap beyond the stop (%)', 5, 'A price that opens past your stop fills there, not at the stop.', 'pct', 0, 99),
            field('win', 'Expected win rate (%)', 45, 'Your estimate. The least certain number here.', 'pct', 0, 100),
            field('trades', 'Number of trades to consider', n, 'For the losing-run table.', 'int', 1, 5000))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Break-even win rate</strong> is how often you must be right to come out level after costs. Compare it with a win rate you have measured, not one you hope for.</li>
    <li><strong>The gap line</strong> is the loss if the price jumps past the stop. For single stocks around earnings this is an ordinary event.</li>
    <li><strong>The losing-run table</strong> gives the exact chance of at least one run that long, assuming each trade is independent. Runs are longer than intuition suggests, and <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html#streaks">a common shortcut formula overstates them</a>.</li>
    <li><strong>The Kelly fraction</strong> is the stake that maximises long-run growth if the win rate and payoff are exactly right. They never are, so it is an upper limit, not a target.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">risk per unit  = |entry - stop| + cost
units          = account * risk% / risk per unit, rounded down
reward to risk = (|target - entry| - cost) / risk per unit
break-even win rate = 1 / (1 + reward to risk)
Kelly fraction = p - (1 - p) / reward to risk</div>

  <h2>Worked example</h2>
  <p>An account of {eq:,} risks 1% on a stock bought at {e:.2f} with a stop at {s:.2f} and a target of {t:.2f}, paying {c} a share in costs.</p>
  <div class="qm-formula">risk per unit  = {e - s:.2f} + {c:.2f} = {per:.2f}
units          = {eq * r:.0f} / {per:.2f} = {eq * r / per:.2f}, rounded down to {u}
loss if stopped = {u} * {per:.2f} = {u * per:.2f}
reward to risk = ({t - e:.2f} - {c:.2f}) / {per:.2f} = {rr:.3f}
break-even win rate = 1 / {1 + rr:.3f} = {100 * be:.1f}%
position value = {u * e:,.2f}, or {100 * u * e / eq:.0f}% of the account
loss with a 5% gap past the stop = {gl:.2f}, or {100 * gl / eq:.1f}% of the account</div>
  <p>The planned 1% loss becomes {100 * gl / eq:.1f}% if the stock opens 5% below the stop.</p>
''' + table(['Losing run', 'Account down', 'Gain to recover', f'Chance in {n} trades'], rows, f'Risking 1% a trade at a {100 * win:.0f}% win rate.') + '''
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>A stop is an instruction, not a guarantee.</strong> Fills depend on liquidity at that moment.</li>
    <li><strong>Positions are treated one at a time.</strong> Five 1% risks in similar stocks can behave like one 5% risk. Use the <a href="/tools/portfolio-risk-calculator.html">portfolio risk calculator</a> to see how much they overlap.</li>
    <li><strong>Leverage, margin calls, borrowing costs and tax are left out.</strong></li>
    <li><strong>It cannot tell you whether the trade is a good idea.</strong> Sizing limits the damage from a bad edge. It does not create a good one.</li>
  </ul>
''' + refs('Kelly, J. L. (1956). “A New Interpretation of Information Rate.” <em>Bell System Technical Journal</em> 35(4), 917–926.',
           'Thorp, E. O. (2006). “The Kelly Criterion in Blackjack, Sports Betting and the Stock Market.” In <em>Handbook of Asset and Liability Management</em>, vol. 1, 385–428.',
           'Feller, W. (1968). <em>An Introduction to Probability Theory and Its Applications</em>, vol. 1, 3rd ed., ch. XIII (runs).')


# ---- Drawdown ----------------------------------------------------------------
RETURNS = [2.1, 1.4, -0.8, 3.0, -2.5, -4.1, 1.2, -3.3, 0.6, 2.8, 1.9, 2.2, -1.1, 0.4, 3.6, -0.7, 1.5, -6.2, -3.8, 2.4, -1.9, 4.4, 1.7, 0.9]


def _drawdown():
    e = [1.0]
    for r in RETURNS:
        e.append(e[-1] * (1 + r / 100))
    peak, under, top = [], [], 0
    for x in e:
        top = max(top, x)
        peak.append(top)
        under.append(1 - x / top)
    md = max(under)
    tr = under.index(md)
    pk = max(i for i in range(tr + 1) if under[i] == 0)
    run = best = 0
    for u in under:
        run = run + 1 if u > 0 else 0
        best = max(best, run)
    ulcer = math.sqrt(sum(u * u for u in under) / len(under))
    rows = [(f'{100 * d:.0f}%', f'{100 * (1 / (1 - d) - 1):.1f}%', *(f'{-math.log(1 - d) / math.log(1 + g):.0f}' for g in (.005, .01, .02))) for d in (.05, .1, .2, .3, .5, .75)]
    return f'''
  <p class="qm-lede">Paste a series of returns or account values. You get every fall below a previous high, how long it lasted, and the gain it
  takes to get back, which is always larger than the fall.</p>
''' + tool('drawdown',
        ('Series',
            select('mode', 'The numbers are', [('returns', 'Returns, in %'), ('values', 'Account or index values')], 'returns', 'Returns are compounded. Values are used as they are.', 'text'),
            select('ppy', 'Observations are', [('12', 'Monthly'), ('252', 'Daily'), ('52', 'Weekly'), ('4', 'Quarterly'), ('1', 'Yearly')], '12', 'For the annualised return in the Calmar ratio.'),
            field('series', 'Returns or values, oldest first', ' '.join(str(r) for r in RETURNS), 'Separated by spaces, commas or lines. A column pasted from a spreadsheet works.', 'list', private=True, file=True)),
        ('Recovery',
            field('rate', 'Growth per period while recovering (%)', 1, 'Used to estimate how long recovery takes.', 'pct', -99, 1000))
    ) + f'''
  <p class="q-note">The example is a made-up two-year monthly series. It is not the record of any strategy.</p>
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Maximum drawdown</strong> is the largest percentage fall from a high to a later low. It is one event, so it is a noisy statistic: a longer record can only make it worse.</li>
    <li><strong>Longest time below a peak</strong> is often harder to live with than the depth.</li>
    <li><strong>The ulcer index</strong> (in the calculation steps) averages every shortfall, so a long shallow spell counts as well as a short deep one.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">drawdown(t)      = 1 - value(t) / highest value up to t
gain to recover  = 1 / (1 - drawdown) - 1
periods needed   = -ln(1 - drawdown) / ln(1 + growth per period)
ulcer index      = sqrt( mean of drawdown(t)^2 )</div>

  <h2>Worked example</h2>
  <p>In the 24 monthly returns the form opens with, the worst fall is {100 * md:.1f}%, from period {pk} to period {tr}. Undoing it takes a gain of
  {100 * (1 / (1 - md) - 1):.1f}%. The series spent up to {best} periods in a row below an earlier high, and the ulcer index is {ulcer:.4f}.</p>
''' + table(['Drawdown', 'Gain to recover', 'Periods at 0.5%', 'at 1%', 'at 2%'], rows, 'The arithmetic of recovery. A 50% loss needs a 100% gain.') + '''
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>The past maximum is not a limit.</strong> A longer record can deepen it and never shrink it. The <a href="/tools/monte-carlo-trading-simulator.html">Monte Carlo simulator</a> shows how deep the same strategy could have fallen with other luck.</li>
    <li><strong>Frequency matters.</strong> Month-end values hide falls that daily values would show, so compare drawdowns only at the same frequency.</li>
    <li><strong>Deposits and withdrawals distort it.</strong> Use returns, not account balances, if money moved in or out.</li>
    <li><strong>Recovery time assumes steady growth.</strong> Real recoveries are uneven, and the estimate ignores volatility.</li>
  </ul>
''' + refs('Magdon-Ismail, M. and Atiya, A. (2004). “Maximum Drawdown.” <em>Risk</em> 17(10), 99–102.',
           'Martin, P. G. and McCann, B. B. (1989). <em>The Investor\'s Guide to Fidelity Funds</em>. Wiley. (Ulcer index.)',
           'Young, T. W. (1991). “Calmar Ratio: A Smoother Tool.” <em>Futures</em> 20(1), 40.')


# ---- Costs -------------------------------------------------------------------
def _costs():
    g, vol, to, hs, cm, p, dv, k, dl = .14, .12, 24, 2, .5, .01, .02, .7, .25
    side = lambda q, kk=k: hs + cm + kk * dv * math.sqrt(q) * 1e4 + dv * math.sqrt(dl / 23400) * 1e4
    c = side(p)
    drag = to * c / 1e4
    fixed = side(0)
    cap = ((g / to * 1e4 - fixed) / (k * dv * 1e4)) ** 2
    rows = [(f'{t}x', f'{100 * t * c / 1e4:.1f}%', f'{100 * (g - t * c / 1e4):+.1f}%'.replace('-', '&minus;'), f'{(g - t * c / 1e4) / vol:.2f}'.replace('-', '&minus;')) for t in (2, 6, 12, 24, 50, 100)]
    return f'''
  <p class="qm-lede">A backtest that fills at the closing price charges nothing for trading. This calculator subtracts spread, fees, market impact and
  delay, and shows how much turnover or size the edge can carry before it is gone.</p>
''' + tool('costs',
        ('Strategy',
            field('gross', 'Gross annual return (%)', 14, 'Return in excess of cash, before any trading cost.', 'pct', -100, 1000),
            field('vol', 'Annual volatility (%)', 12, 'For the Sharpe ratio before and after.', 'pct', 0.01, 1000),
            field('turnover', 'Turnover (times a year)', to, 'Value of everything bought plus everything sold, divided by portfolio value. Replacing the whole portfolio once is 2.', lo=0)),
        ('Cost of each trade',
            field('spread', 'Half-spread (basis points)', hs, 'Half the bid-ask gap. One basis point is 0.01%.', lo=0),
            field('commission', 'Commission and fees (bp)', cm, 'Per side.', lo=0),
            field('delay', 'Delay from signal to fill (seconds)', dl, 'Out of 23,400 seconds in a US session.', lo=0, hi=23400)),
        ('Market impact',
            field('participation', 'Order size (% of daily volume)', 1, 'A typical order against average daily volume in that stock.', 'pct', 0, 100),
            field('dvol', 'Daily volatility of the stock (%)', 2, 'Impact and delay both scale with it.', 'pct', 0, 100),
            field('k', 'Impact coefficient', k, 'Fitted values are often between 0.5 and 1. Test a range.', lo=0))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Net return</strong> is what is left if the edge itself is real. Costs are certain; the edge is an estimate.</li>
    <li><strong>Turnover that breaks even</strong> is how much trading the gross return can pay for at this cost.</li>
    <li><strong>The chart</strong> is a capacity curve. Spread and fees stay the same per unit traded, while impact grows with the square root of order size, so a strategy that works small can fail large.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">cost per side (bp) = half-spread + fees
                   + k * daily vol * sqrt(order / daily volume) * 10000
                   + daily vol * sqrt(delay / 23400) * 10000

annual cost = turnover * cost per side / 10000
net return  = gross return - annual cost</div>
  <p>This is the model from our note on <a href="/learn/how-to-model-slippage-in-backtests.html">modelling slippage</a>, extended to a year of trading.</p>

  <h2>Worked example</h2>
  <p>A strategy earns 14% gross with 12% volatility, trades {to} times its value a year and sends orders of 1% of daily volume.</p>
  <div class="qm-formula">half-spread and fees        = {hs} + {cm} = {hs + cm:.2f} bp
impact = {k} * {dv} * sqrt({p}) * 10000 = {k * dv * math.sqrt(p) * 1e4:.2f} bp
delay  = {dv} * sqrt({dl} / 23400) * 10000 = {dv * math.sqrt(dl / 23400) * 1e4:.2f} bp
total per side              = {c:.2f} bp
annual cost = {to} * {c:.2f} / 10000 = {100 * drag:.2f}%
net return  = 14.00% - {100 * drag:.2f}% = {100 * (g - drag):.2f}%
Sharpe      = {g / vol:.2f} before costs, {(g - drag) / vol:.2f} after</div>
  <p>Costs take {100 * drag / g:.0f}% of the gross return. At orders of {100 * cap:.1f}% of daily volume, the net return would be zero.</p>
''' + table(['Turnover', 'Annual cost', 'Net return', 'Sharpe after costs'], rows, 'The same strategy at different turnover, all else unchanged.') + '''
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>The square-root law is an empirical regularity.</strong> The coefficient differs by stock, venue and period, and rises in stress. The three lines on the chart are there because one number would look more certain than it is.</li>
    <li><strong>Delay is charged as a full cost.</strong> That is conservative: price movement while you wait is partly in your favour unless others are trading on the same signal.</li>
    <li><strong>Borrowing fees, tax, funding and unfilled orders are left out.</strong></li>
    <li><strong>We have no executions of our own to calibrate against.</strong> The defaults are illustrative.</li>
  </ul>
''' + refs('Almgren, R., Thum, C., Hauptmann, E. and Li, H. (2005). “Direct Estimation of Equity Market Impact.” <em>Risk</em> 18(7), 58–62.',
           'Tóth, B. et al. (2011). “Anomalous Price Impact and the Critical Nature of Liquidity in Financial Markets.” <em>Physical Review X</em> 1, 021006.',
           'Perold, A. F. (1988). “The Implementation Shortfall: Paper versus Reality.” <em>Journal of Portfolio Management</em> 14(3), 4–9.')


TOOL_PAGES = [
    dict(slug='tools/deflated-sharpe-ratio-calculator.html', h1='Deflated Sharpe Ratio calculator',
         title='Deflated Sharpe Ratio Calculator | QuantMedia',
         description='Free Deflated Sharpe Ratio calculator. Enter the best Sharpe and the number of trials, or paste every trial, and see whether luck alone explains it.', body=_dsr()),
    dict(slug='tools/sharpe-ratio-confidence-calculator.html', h1='Sharpe ratio confidence and track record calculator',
         title='Sharpe Ratio Confidence & Track Record Length | QuantMedia',
         description='Confidence interval for a Sharpe ratio and the minimum track record length to beat a benchmark, with skewness, kurtosis and autocorrelation.', body=_sharpe()),
    dict(slug='tools/portfolio-risk-calculator.html', h1='Portfolio risk and diversification calculator',
         title='Portfolio Risk and Diversification Calculator | QuantMedia',
         description='Paste weights, volatilities and correlations to see portfolio volatility, the risk share of each holding, the diversification ratio and expected loss.', body=_portfolio()),
    dict(slug='tools/position-size-calculator.html', h1='Position size and risk calculator',
         title='Position Size and Risk Calculator | QuantMedia',
         description='Units to trade for a fixed loss, break-even win rate after costs, the loss if price gaps past the stop, and the odds of a long losing run.', body=_position()),
    dict(slug='tools/drawdown-recovery-calculator.html', h1='Drawdown and recovery calculator',
         title='Drawdown and Recovery Calculator | QuantMedia',
         description='Paste returns or account values to chart every drawdown, find the maximum and the longest, and see the gain and time needed to recover.', body=_drawdown()),
    dict(slug='tools/transaction-cost-calculator.html', h1='Backtest transaction cost and slippage calculator',
         title='Backtest Transaction Cost & Slippage Calculator | QuantMedia',
         description='Net return and Sharpe ratio after spread, fees, square-root market impact and delay, with break-even turnover and a capacity curve.', body=_costs()),
]

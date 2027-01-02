"""Bodies of the calculators added in January 2027: trades, return series, correlation,
overfitting and portfolio simulation.

As in tool_pages.py, every number in a worked example is computed here from the
inputs the form opens with, and scripts/browser_checks.js requires the page's
JavaScript to show the same one."""
import itertools
import math
import random

from sim_page import exact
from tool_pages import BLDP14, FREQ, N, field, refs, select, table, tool

PERIODS = [('12', 'Monthly'), ('252', 'Daily'), ('52', 'Weekly'), ('4', 'Quarterly'), ('1', 'Yearly')]
MADE_UP = '<p class="q-note">The example numbers are made up, drawn from a fixed random seed. They are not the record of any strategy or fund.</p>'
code = lambda s: '<pre class="q-code qm-formula">' + s.strip('\n').replace('&', '&amp;').replace('<', '&lt;') + '</pre>'
minus = lambda s: s.replace('-', '&minus;')


def draws(seed, n, mean, sd):
    r = random.Random(seed)
    return [round(r.gauss(mean, sd), 2) for _ in range(n)]


def root(f, lo, hi):
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) < 0 else (lo, m)
    return (lo + hi) / 2


# ---- risk of ruin --------------------------------------------------------------
def _ruin():
    p, w, l, c, r, n, x = .45, 1.6, 1, .05, .02, 200, .5
    up, dn = 1 + r * (w - c) / l, 1 - r * (l + c) / l
    below, hit = exact(n, p, up, dn, x)
    R = root(lambda R: p * up ** -R + (1 - p) * dn ** -R - 1, 1, 200)
    rows = []
    for k in (.005, .01, .02, .03, .05, .1):
        u, d = 1 + k * (w - c) / l, 1 - k * (l + c) / l
        rows.append((f'{100 * k:g}%', *(f'{100 * v:.1f}%' if v > .0005 else '&lt;0.1%' for v in (exact(m, p, u, d, x)[1] for m in (50, 200, 500)))))
    even = lambda edge, units: ((1 - edge) / (1 + edge)) ** units
    return f'''
  <p class="qm-lede">Risk of ruin is the chance that a run of losses takes your account down to a level you could not accept, even though the strategy
  works. This calculator gives the exact chance for a given number of trades, and the limit if you never stopped trading.</p>
''' + tool('ruin',
        ('The edge',
            field('win', 'Win rate (%)', 45, 'Share of trades that make money.', 'pct', 0, 100),
            field('avgwin', 'Average winning trade', w, 'In any unit: R, points or money.', lo=0),
            field('avgloss', 'Average losing trade', l, 'Same unit, as a positive number.', lo=0),
            field('cost', 'Costs per trade', c, 'Same unit. 0 if the averages are already net.', lo=0)),
        ('Size and limit',
            field('risk', 'Risk per trade (%)', 2, 'Share of the account lost on an average losing trade, before costs. It is a fixed share, so the amount shrinks as the account does.', 'pct', 0.01, 100),
            field('ruin', 'Ruin level (% of the start)', 50, '50 means you count losing half as ruin.', 'pct', 0.1, 99.9),
            field('n', 'Number of trades', n, 'Up to 2,000.', 'int', 1, 2000))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Ruin is counted when it is touched.</strong> An account that falls to your level and later recovers still counts, because you would have stopped there.</li>
    <li><strong>The lifetime figure is an upper limit.</strong> It holds however long you trade, as long as the edge stays the same. With no edge after costs it is 100%.</li>
    <li><strong>The 1% size</strong> is the largest risk per trade that keeps the chance of ruin within one in a hundred over the trades you entered.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">win  multiplies equity by  u = 1 + risk * (average win - cost) / average loss
loss multiplies equity by  d = 1 - risk * (average loss + cost) / average loss

after t trades with k wins: equity = u^k * d^(t-k)
P(ruin in n trades) = total probability of every sequence that is at or
                      below the ruin level at some trade t = 1 ... n

lifetime limit:  P(ruin ever) &lt;= (ruin level)^R
                 where R &gt; 0 solves  p * u^-R + (1 - p) * d^-R = 1</div>
  <p>The first line of the calculation is exact because only the number of wins matters, not their order, so all sequences can be added up. The limit comes from a classical result on random walks with a drift, known in insurance as Lundberg&rsquo;s inequality.</p>

  <h2>Worked example</h2>
  <p>A strategy wins {100 * p:.0f}% of the time, makes {w} for every {l} it loses, pays {c} in costs and risks {100 * r:.0f}% per trade. Ruin means losing half.</p>
  <div class="qm-formula">u = 1 + {r} * ({w} - {c}) / {l} = {up:.5f}
d = 1 - {r} * ({l} + {c}) / {l} = {dn:.5f}
P(ruin in {n} trades) = {100 * hit:.2f}%
R = {R:.3f},  so the lifetime limit is {x}^{R:.3f} = {100 * x ** R:.2f}%
chance of being below the start after {n} trades = {100 * below:.1f}%</div>
''' + table(['Risk per trade', '50 trades', '200 trades', '500 trades'], rows, 'Chance of ever losing half, for the same edge. Size matters far more than time.') + f'''
  <h2>Why other calculators give another number</h2>
  <p>The formula most often quoted, ((1 &minus; edge) / (1 + edge)) to the power of the number of units, is for even-money bets of a fixed amount that never changes, played forever. With a 10% edge and 20 units it gives {100 * even(.1, 20):.1f}%.
  Traders who risk a fixed percentage are in a different situation: the amount shrinks after losses, so the account cannot reach zero, but it can fall to any level above it. That is why this page asks what you call ruin.</p>

  <h2>Python version</h2>
{code("""
import numpy as np

def risk_of_ruin(p, win, loss, cost, risk, n, level):
    up, down = 1 + risk * (win - cost) / loss, 1 - risk * (loss + cost) / loss
    alive, ruined = np.array([1.0]), 0.0            # alive[k]: k wins so far, never ruined
    for t in range(1, n + 1):
        alive = np.append(alive * (1 - p), 0) + np.append(0, alive * p)
        k = np.arange(t + 1)
        hit = k * np.log(up) + (t - k) * np.log(down) <= np.log(level) + 1e-12
        ruined += alive[hit].sum()
        alive[hit] = 0
    return ruined

print(f"{risk_of_ruin(.45, 1.6, 1, .05, .02, 200, .5):.4%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>It assumes your statistics are right.</strong> A win rate measured on 50 trades can be off by 14 points either way. Try the calculation with a lower one.</li>
    <li><strong>It assumes independent trades of two sizes.</strong> Real losses cluster and vary, and <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html#clusters">clusters can double the risk</a>. To use your own list of trades, run the <a href="/tools/monte-carlo-trading-simulator.html">Monte Carlo simulator</a>.</li>
    <li><strong>One position at a time.</strong> Five open trades in related stocks at 2% each are closer to one trade at 10%.</li>
    <li><strong>Stops can be missed.</strong> A gap makes one loss several times larger than planned. The <a href="/tools/position-size-calculator.html">position size calculator</a> shows by how much.</li>
  </ul>
''' + refs('Feller, W. (1968). <em>An Introduction to Probability Theory and Its Applications</em>, vol. 1, 3rd ed., ch. XIV (random walk and ruin problems).',
           'Asmussen, S. and Albrecher, H. (2010). <em>Ruin Probabilities</em>, 2nd ed. World Scientific. (Lundberg’s inequality.)',
           'Kelly, J. L. (1956). “A New Interpretation of Information Rate.” <em>Bell System Technical Journal</em> 35(4), 917–926.')


# ---- Kelly ---------------------------------------------------------------------
def _kelly():
    p, w, l, c, n = .55, 1.2, 1, .05, 100
    b = (w - c) / (l + c)
    f = p - (1 - p) / b
    g = lambda x: p * math.log(1 + x * b) + (1 - p) * math.log(1 - x)
    z = 1.959963984540054
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    at = lambda q: max(0, q - (1 - q) / b)
    ever = lambda s: .5 ** root(lambda R: p * (1 + s * b) ** -R + (1 - p) * (1 - s) ** -R - 1, .2, 80) if g(s) > 0 else 1
    rows = [(f'{m:g}x', f'{100 * m * f:.1f}%', minus(f'{100 * (math.exp(100 * g(m * f)) - 1):.0f}%'), minus(f'{100 * g(m * f) / g(f):.0f}%'), f'{100 * ever(m * f):.0f}%') for m in (.25, .5, .75, 1, 1.5, 2.2)]
    return f'''
  <p class="qm-lede">The Kelly criterion gives the bet size that makes an account grow fastest in the long run. This calculator works it out after costs, and shows the part
  most calculators leave out: how little your track record says about the answer.</p>
''' + tool('kelly',
        ('The edge',
            field('win', 'Win rate (%)', 55, 'Share of trades that make money.', 'pct', 0, 100),
            field('avgwin', 'Average winning trade', w, 'In any unit.', lo=0),
            field('avgloss', 'Average losing trade', l, 'Same unit, as a positive number.', lo=0),
            field('cost', 'Costs per trade', c, 'Same unit. 0 if the averages are already net.', lo=0)),
        ('How sure are you?',
            field('n', 'Trades behind these numbers', n, 'Used for the range of plausible win rates.', 'int', 2),
            field('frac', 'Share of Kelly you would use (%)', 50, '50 is the common &ldquo;half Kelly&rdquo;.', 'pct', 0, 300))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>The fraction is a loss, not a position size.</strong> It is the share of the account you lose on an average losing trade, costs included. With a stop 5% away, losing 10% of the account would mean a position twice the account.</li>
    <li><strong>The range matters more than the number.</strong> It repeats the calculation with the lowest and highest win rate your record allows. If it includes zero, the record has not shown an edge.</li>
    <li><strong>Twice Kelly earns nothing.</strong> Growth rises, peaks at Kelly, falls back to about zero near twice that size and is negative beyond it, even with a real edge.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">b  = (average win - cost) / (average loss + cost)
f* = p - (1 - p) / b

growth per trade at size f:  g(f) = p * ln(1 + f*b) + (1 - p) * ln(1 - f)

continuous version for a portfolio:  f* = (mean return - cash rate) / variance</div>
  <p>A useful fact: at exactly full Kelly, the chance of ever falling to a share x of your starting capital is x. You have about a 50% chance of being cut in half at some point, with the numbers exactly right.</p>

  <h2>Worked example</h2>
  <p>A strategy wins {100 * p:.0f}% of {n} trades, makes {w} on a win and loses {l} on a loss, with {c} in costs.</p>
  <div class="qm-formula">b  = ({w} - {c}) / ({l} + {c}) = {b:.4f}
f* = {p} - {1 - p:.2f} / {b:.4f} = {f:.4f}, or {100 * f:.2f}% of the account
growth at f* = {g(f):.6f} per trade, about {100 * (math.exp(100 * g(f)) - 1):.0f}% in 100 trades at the median
95% range of the win rate: {100 * (mid - half):.1f}% to {100 * (mid + half):.1f}%
Kelly at those ends:       {100 * at(mid - half):.1f}% to {100 * at(mid + half):.1f}%</div>
  <p>A hundred trades with a 55% win rate look like good evidence. They are compatible with a Kelly fraction of {"zero" if at(mid - half) == 0 else f"{100 * at(mid - half):.1f}%"}.</p>
''' + table(['Size', 'Risk per trade', 'Growth in 100 trades', 'Share of the best', 'Ever halved, at most'], rows, 'The same edge at different sizes. Growth is the median.') + f'''
  <h2>Python version</h2>
{code("""
import numpy as np
from scipy.optimize import brentq

p, b = 0.55, (1.2 - 0.05) / (1 + 0.05)
kelly = p - (1 - p) / b
grow = lambda f: p * np.log(1 + f * b) + (1 - p) * np.log(1 - f)

def ever_halved(f):
    if grow(f) <= 0:
        return 1.0
    R = brentq(lambda R: p * (1 + f * b) ** -R + (1 - p) * (1 - f) ** -R - 1, 0.1, 100)
    return 0.5 ** R

for share in (0.25, 0.5, 1.0):
    f = share * kelly
    print(f"{share:.2f} Kelly = {f:.4f}  growth {grow(f) / grow(kelly):.0%} of best  halved {ever_halved(f):.0%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Your true edge.</strong> If you overestimate the win rate, full Kelly on the wrong number is really more than Kelly on the right one. One and a half times Kelly grows about as fast as half of it, with a far higher chance of a deep fall. That is the usual argument for half Kelly.</li>
    <li><strong>What you can live with.</strong> The formula maximises growth and ignores discomfort. Full Kelly routinely loses half the account along the way.</li>
    <li><strong>Several bets at once.</strong> Simultaneous or related positions need a joint calculation. Adding single Kelly sizes overbets.</li>
    <li><strong>The road there.</strong> Our <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html#position-size">simulation of ten sizes</a> shows what accounts go through at each.</li>
    <li><strong>Trades that vary in size.</strong> The two-outcome formula uses averages. Rare large losses make the right size smaller. The <a href="/tools/monte-carlo-trading-simulator.html">simulator</a> can resample your actual trades.</li>
  </ul>
''' + refs('Kelly, J. L. (1956). “A New Interpretation of Information Rate.” <em>Bell System Technical Journal</em> 35(4), 917–926.',
           'Thorp, E. O. (2006). “The Kelly Criterion in Blackjack, Sports Betting and the Stock Market.” In <em>Handbook of Asset and Liability Management</em>, vol. 1, 385–428.',
           'MacLean, L. C., Thorp, E. O. and Ziemba, W. T. (2010). “Long-Term Capital Growth: The Good and Bad Properties of the Kelly and Fractional Kelly Capital Growth Criteria.” <em>Quantitative Finance</em> 10(7), 681–687.')


# ---- expectancy ------------------------------------------------------------------
def _expectancy():
    p, w, l, c, n, per = .45, 320, 200, 10, 80, 150
    W, L = w - c, l + c
    m = p * W - (1 - p) * L
    sd = math.sqrt(p * W * W + (1 - p) * L * L - m * m) * math.sqrt(n / (n - 1))
    se = sd / math.sqrt(n)
    need = math.ceil((N.inv_cdf(.95) * sd / m) ** 2)
    rows = [(f'{a:g} to 1', *(minus(f'{q * a - (1 - q):+.2f} R') for q in (.3, .4, .5, .6)), f'{100 / (1 + a):.0f}%') for a in (.5, 1, 1.5, 2, 3)]
    return f'''
  <p class="qm-lede">Expectancy is what the average trade is worth once wins, losses and costs are added together. This calculator works it out from your statistics or from your
  actual trades, and then asks the harder question: could a strategy with no edge have produced the same record?</p>
''' + tool('expectancy',
        ('Your statistics',
            field('win', 'Win rate (%)', 45, '', 'pct', 0, 100),
            field('avgwin', 'Average winning trade', w, 'Money, points or R.', lo=0),
            field('avgloss', 'Average losing trade', l, 'Same unit, as a positive number.', lo=0),
            field('cost', 'Costs per trade', c, 'Same unit. 0 if the figures are already net.', lo=0),
            field('n', 'Number of trades in the record', n, '', 'int', 2),
            field('per', 'Trades per year', per, 'For the yearly totals.', 'int', 1)),
        ('Or your trades',
            field('list', 'Result of every trade', '', 'Paste a column or open a CSV with one number per line. This replaces the win rate, averages and count above, and measures the spread properly.', 'list', optional=True, private=True, file=True))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Expectancy per trade</strong> must be above zero for any position sizing to work. It is in the unit you entered.</li>
    <li><strong>In multiples of risk (R)</strong> it can be compared between strategies: 0.2 R means you earn a fifth of an average loss per trade.</li>
    <li><strong>Break-even win rate</strong> is the one at which the same wins, losses and costs cancel out. The distance to your own win rate is your margin for error.</li>
    <li><strong>The likely range</strong> says whether the record is long enough. Most are not.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">expectancy      = p * (win - cost) - (1 - p) * (loss + cost)
in R            = expectancy / average loss
profit factor   = p * (win - cost) / ((1 - p) * (loss + cost))
break-even rate = (loss + cost) / (win + loss)

standard error  = spread of single trades / sqrt(number of trades)
likely range    = expectancy +/- 1.96 * standard error
trades needed   = (1.645 * spread / expectancy)^2</div>

  <h2>Worked example</h2>
  <p>In {n} trades a strategy won {100 * p:.0f}% of the time, with an average win of {w}, an average loss of {l} and costs of {c} a trade.</p>
  <div class="qm-formula">expectancy     = {p} * {W} - {1 - p:.2f} * {L} = {m:.3f} per trade, or {m / l:.2f} R
profit factor  = {p * W:.1f} / {(1 - p) * L:.1f} = {p * W / ((1 - p) * L):.2f}
break-even     = {L} / ({w} + {l}) = {100 * L / (w + l):.1f}% wins
spread         = {sd:.1f},  standard error = {sd:.1f} / sqrt({n}) = {se:.1f}
likely range   = {m - 1.96 * se:.0f} to {m + 1.96 * se:.0f}
trades needed  = (1.645 * {sd:.1f} / {m:.3f})^2 = {need}</div>
  <p>The average is positive, and the record cannot rule out zero. It would take about {need} trades at the same average to say, with 95% confidence, that there is an edge at all.</p>
''' + table(['Win to loss size', '30% wins', '40% wins', '50% wins', '60% wins', 'Break-even'], rows, 'Expectancy before costs. A low win rate can be fine and a high one can lose: both halves of the formula count.') + f'''
  <h2>Python version</h2>
{code("""
import numpy as np

def expectancy(trades, cost=0.0):
    x = np.asarray(trades, float) - cost
    mean, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    return {"per trade": mean, "low": mean - 1.96 * se, "high": mean + 1.96 * se,
            "profit factor": x[x > 0].sum() / -x[x < 0].sum(),
            "trades needed": np.ceil((1.645 * x.std(ddof=1) / mean) ** 2) if mean > 0 else np.inf}

print({k: round(float(v), 2) for k, v in expectancy([320] * 36 + [-200] * 44, cost=10).items()})
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>How the record was chosen.</strong> The best of fifty tested rules has a high expectancy by selection. Use the <a href="/tools/deflated-sharpe-ratio-calculator.html">Deflated Sharpe</a> or the <a href="/tools/backtest-overfitting-calculator.html">overfitting calculator</a> for that.</li>
    <li><strong>Trades that hang together.</strong> The range assumes independent trades. Overlapping or clustered trades carry less information than their number suggests, so the true range is wider.</li>
    <li><strong>From averages alone, the spread is a minimum.</strong> The formula treats every win and every loss as equal to its average. Paste the real trades for an honest range.</li>
    <li><strong>How much to bet.</strong> That is a separate question: see <a href="/tools/kelly-criterion-calculator.html">Kelly</a> and <a href="/tools/risk-of-ruin-calculator.html">risk of ruin</a>.</li>
  </ul>
''' + refs('Tharp, V. K. (2007). <em>Trade Your Way to Financial Freedom</em>, 2nd ed. McGraw-Hill. (Expectancy and R multiples.)',
           'Student (1908). “The Probable Error of a Mean.” <em>Biometrika</em> 6(1), 1–25.')


# ---- CAGR ------------------------------------------------------------------------
def _cagr():
    a, b, y, i, goal = 10000, 18500, 6, .025, 50000
    g = (b / a) ** (1 / y) - 1
    vols = [(f'{100 * v:.0f}%', f'{100 * ((.08 - v * v / 2)):.1f}%', f'{1000 * math.exp((math.log(1.08) - v * v / 2) * 20):,.0f}') for v in (0, .1, .2, .3, .4)]
    return f'''
  <p class="qm-lede">The compound annual growth rate is the steady yearly rate that would turn a starting value into an ending value. This calculator also takes out inflation, shows
  the time to double or to reach a goal, and explains what the single number hides.</p>
''' + tool('cagr',
        ('Growth',
            field('start', 'Starting value', a, 'Any currency or index.', lo=0, private=True),
            field('end', 'Ending value', b, 'Include dividends if you want total return.', lo=0, private=True),
            field('years', 'Years between them', y, 'Decimals are fine: 18 months is 1.5.', lo=0)),
        ('Comparisons',
            field('infl', 'Inflation a year (%)', 2.5, 'Your own assumption.', 'pct', -50, 1000),
            field('goal', 'Goal', goal, 'To see how long it would take at the same rate.', lo=0, private=True))
    ) + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>It is not the average of the yearly returns.</strong> A year of +50% followed by &minus;50% averages zero and leaves you with 75. The CAGR is &minus;13.4%.</li>
    <li><strong>It looks at two dates only.</strong> Everything between them is invisible, and moving either date by a few months can change the answer a lot.</li>
    <li><strong>It assumes no deposits or withdrawals.</strong> With money moving in or out, you need a money-weighted or time-weighted return instead.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">CAGR          = (end / start)^(1 / years) - 1
after inflation = (1 + CAGR) / (1 + inflation) - 1
time to double  = ln 2 / ln(1 + CAGR)
years to goal   = ln(goal / end) / ln(1 + CAGR)</div>

  <h2>Worked example</h2>
  <div class="qm-formula">CAGR = ({b:,} / {a:,})^(1/{y}) - 1 = {b / a}^{1 / y:.5f} - 1 = {100 * g:.2f}%
after {100 * i:.1f}% inflation = {1 + g:.5f} / {1 + i} - 1 = {100 * ((1 + g) / (1 + i) - 1):.2f}%
time to double = {math.log(2) / math.log(1 + g):.1f} years
from {b:,} to {goal:,} = {math.log(goal / b) / math.log(1 + g):.1f} more years</div>
  <p>Dividing the total growth of {100 * (b / a - 1):.0f}% by {y} gives {100 * (b / a - 1) / y:.1f}% a year, which is too high, because it forgets that later gains are earned on earlier ones.</p>

  <h2>Why volatility lowers it</h2>
  <p>Two investments with the same average yearly return do not end in the same place. The bumpier one compounds to less, by roughly half its variance each year.</p>
''' + table(['Volatility', 'Approximate CAGR', '1,000 after 20 years'], vols, 'An average return of 8% a year at different volatility. Typical (median) outcome, lognormal model.') + f'''
  <h2>Python version</h2>
{code("""
import math

def cagr(start, end, years):
    return (end / start) ** (1 / years) - 1

g = cagr(10_000, 18_500, 6)
print(f"CAGR {g:.2%}, real {(1 + g) / 1.025 - 1:.2%}, doubles in {math.log(2) / math.log(1 + g):.1f} years")

# From a list of yearly returns: compound them, never average them.
returns = [0.50, -0.50]
growth = math.prod(1 + r for r in returns)
print(f"average {sum(returns) / len(returns):.1%}, CAGR {growth ** (1 / len(returns)) - 1:.1%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>The risk taken.</strong> Two funds with the same CAGR can have had falls of 10% and 60%. Look at the <a href="/tools/drawdown-recovery-calculator.html">drawdowns</a> and the <a href="/tools/rolling-returns-calculator.html">rolling returns</a>.</li>
    <li><strong>The future.</strong> The projection table is arithmetic. A past rate is not a forecast.</li>
    <li><strong>Tax and fees,</strong> unless your values already include them.</li>
  </ul>
''' + refs('Hughson, E., Stutzer, M. and Yung, C. (2006). “The Misuse of Expected Returns.” <em>Financial Analysts Journal</em> 62(6), 88–96.',
           'CFA Institute (2020). <em>Global Investment Performance Standards (GIPS)</em>. (Time-weighted and money-weighted returns.)')


# ---- Sortino ----------------------------------------------------------------------
SORTINO = draws(11, 60, .95, 3.1)


def _sortino():
    r, n, ppy, t = [x / 100 for x in SORTINO], 60, 12, 1.03 ** (1 / 12) - 1
    m = sum(r) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1))
    low = [x for x in r if x < t]
    dd = math.sqrt(sum((x - t) ** 2 for x in low) / n)
    wrong = math.sqrt(sum((x - t) ** 2 for x in low) / len(low))
    k = math.sqrt(ppy)
    return f'''
  <p class="qm-lede">The Sortino ratio divides return above a target by the variation below it. Gains are not counted as risk. Paste a return series to get the ratio, a realistic range for it,
  and the same record judged by Sharpe.</p>
''' + tool('sortino',
        ('Returns',
            field('series', 'Returns in %, oldest first', ' '.join(f'{x:g}' for x in SORTINO), 'Paste a list or a column, or open a CSV with one number per line.', 'list', private=True, file=True),
            select('ppy', 'Returns are', PERIODS, '12')),
        ('Target', field('target', 'Minimum acceptable return a year (%)', 3, 'Zero, inflation, the cash rate or your own goal. It is converted to one period.', 'pct', -50, 100))
    ) + MADE_UP + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Higher is better, and only comparable at the same target.</strong> Raising the target lowers the ratio.</li>
    <li><strong>It should be larger than Sharpe.</strong> For symmetric returns close to the target it is about 1.4 times Sharpe (the square root of two). Quoting Sortino next to someone else&rsquo;s Sharpe is not a fair comparison.</li>
    <li><strong>The range is wide.</strong> Only the returns below the target enter the denominator, so Sortino rests on fewer data points than Sharpe and is noisier.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">downside deviation = sqrt( sum over ALL periods of min(0, r - target)^2 / n )
Sortino            = (mean r - target) / downside deviation * sqrt(periods per year)</div>
  <p>The sum runs over every period. Periods above the target contribute zero, and they still count in n. Dividing by the number of losing periods instead is the most common error in spreadsheets and software. It makes the same record look worse, and it changes the ranking of strategies with different win rates.</p>

  <h2>Worked example</h2>
  <p>The form opens with {n} monthly returns and a target of 3% a year.</p>
  <div class="qm-formula">target per month   = 1.03^(1/12) - 1 = {t:.6f}
mean return        = {m:.6f}
months below       = {len(low)} of {n}
downside deviation = {dd:.6f}
Sortino            = ({m:.6f} - {t:.6f}) / {dd:.6f} * sqrt(12) = {(m - t) / dd * k:.2f}
Sharpe             = ({m:.6f} - {t:.6f}) / {sd:.6f} * sqrt(12) = {(m - t) / sd * k:.2f}
with the mistake   = dividing by {len(low)} instead of {n}: {(m - t) / wrong * k:.2f}</div>

  <h2>Python version</h2>
{code("""
import numpy as np

def sortino(returns, target_annual=0.0, periods=12):
    r = np.asarray(returns, float)
    target = (1 + target_annual) ** (1 / periods) - 1
    downside = np.sqrt(np.mean(np.minimum(0, r - target) ** 2))    # all periods in the mean
    return (r.mean() - target) / downside * np.sqrt(periods)

print(round(sortino([0.02, -0.01, 0.03, -0.02, 0.01, 0.015], target_annual=0.03), 3))
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Risks that have not shown up.</strong> A strategy that sells insurance has small steady gains and no downside until the day it does. Its Sortino is excellent just before.</li>
    <li><strong>Whether the record is long enough.</strong> The <a href="/tools/sharpe-ratio-confidence-calculator.html">Sharpe confidence calculator</a> answers that with a formula; for Sortino the resampled range above is the best available.</li>
    <li><strong>Autocorrelated returns.</strong> Multiplying by the square root of the periods assumes none. Smoothed returns flatter both ratios.</li>
  </ul>
''' + refs('Sortino, F. A. and van der Meer, R. (1991). “Downside Risk.” <em>Journal of Portfolio Management</em> 17(4), 27–31.',
           'Sortino, F. A. and Price, L. N. (1994). “Performance Measurement in a Downside Risk Framework.” <em>Journal of Investing</em> 3(3), 59–64.',
           'Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.')


# ---- correlation ------------------------------------------------------------------
def factor_table():
    r = random.Random(5)
    rows = []
    for _ in range(48):
        m, d = r.gauss(0, 1), r.gauss(0, 1)
        rows.append((.7 + 4 * m + 1.2 * r.gauss(0, 1), .6 + 4.3 * m + 2.2 * r.gauss(0, 1), .25 - .3 * m + 1.3 * d + .6 * r.gauss(0, 1), .4 + .6 * m + .8 * d + 3.4 * r.gauss(0, 1)))
    return [[round(x, 2) for x in q] for q in rows]


CORR_NAMES, CORR_ROWS = ['Large stocks', 'Small stocks', 'Bonds', 'Gold'], factor_table()


def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def _correlation():
    C = [[corr([q[i] for q in CORR_ROWS], [q[j] for q in CORR_ROWS]) for j in range(4)] for i in range(4)]
    n, r = 48, C[0][1]
    s = 1.959963984540054 / math.sqrt(n - 3)
    bets = 16 / sum(x * x for q in C for x in q)
    pairs = [C[i][j] for i in range(4) for j in range(i + 1, 4)]
    text = ','.join(CORR_NAMES) + '\n' + '\n'.join(','.join(f'{x:g}' for x in q) for q in CORR_ROWS)
    widths = [(str(m), *(f'{math.tanh(math.atanh(q) - 1.96 / math.sqrt(m - 3)):.2f} to {math.tanh(math.atanh(q) + 1.96 / math.sqrt(m - 3)):.2f}'.replace('-', '&minus;') for q in (0, .3, .7))) for m in (24, 60, 120, 252, 1000)]
    return f'''
  <p class="qm-lede">Paste the returns or prices of several assets or strategies and get their correlation matrix, a range for every pair, and how many independent
  bets the set really contains. The matrix can be pasted straight into the portfolio risk calculator.</p>
''' + tool('correlation',
        ('Data',
            select('kind', 'The numbers are', [('returns', 'Returns, in %'), ('prices', 'Prices or values')], 'returns', 'Prices are turned into returns first. Correlating price levels gives false relationships.', 'text'),
            select('method', 'Method', [('pearson', 'Pearson (standard)'), ('spearman', 'Spearman (ranks)')], 'pearson', 'Ranks are less affected by single extreme days.', 'text'),
            field('data', 'One column per series, one row per date', text, 'Headers and a date column are optional. Paste from a spreadsheet or open a CSV file.', 'table', lo=2, private=True, file=True))
    ) + MADE_UP + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>+1 means the two always move together, 0 no linear relationship, &minus;1 opposite moves.</strong> Below 1, combining them lowers risk.</li>
    <li><strong>&ldquo;Acts like&rdquo;</strong> turns the whole matrix into one number: how many unrelated series would diversify as well. Ten stocks with a correlation of 0.6 to each other act like 2.4.</li>
    <li><strong>The range</strong> is where the true correlation plausibly lies. With a year or two of monthly data it is very wide.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">r(a,b) = sum (a - mean a)(b - mean b) / sqrt( sum (a - mean a)^2 * sum (b - mean b)^2 )

range  = tanh( atanh(r) +/- 1.96 / sqrt(n - 3) )        (Fisher's transformation)

acts like = k^2 / sum of all k^2 squared correlations</div>

  <h2>Worked example</h2>
  <p>The form opens with {n} monthly returns of four series.</p>
''' + table([''] + CORR_NAMES, [(CORR_NAMES[i], *(minus(f'{x:.2f}') for x in C[i])) for i in range(4)]) + f'''
  <div class="qm-formula">large and small stocks: r = {r:.3f}
range = tanh( {math.atanh(r):.4f} +/- 1.96 / sqrt({n - 3}) ) = {math.tanh(math.atanh(r) - s):.2f} to {math.tanh(math.atanh(r) + s):.2f}
average of the {len(pairs)} pairs = {sum(pairs) / len(pairs):.2f}
acts like 16 / {16 / bets:.3f} = {bets:.2f} of 4 independent series</div>
''' + table(['Observations', 'Seen: 0.00', 'Seen: 0.30', 'Seen: 0.70'], widths, 'What the true correlation could be, for three observed values.') + f'''
  <h2>Python version</h2>
{code("""
import numpy as np

rng = np.random.default_rng(1)
returns = rng.multivariate_normal([0, 0, 0], [[1, .6, 0], [.6, 1, .2], [0, .2, 1]], 60)

C = np.corrcoef(returns.T)
n, k = returns.shape
low = np.tanh(np.arctanh(C[0, 1]) - 1.96 / np.sqrt(n - 3))
high = np.tanh(np.arctanh(C[0, 1]) + 1.96 / np.sqrt(n - 3))
print(C.round(2))
print(f"first pair {C[0, 1]:.2f}, range {low:.2f} to {high:.2f}, acts like {k ** 2 / (C ** 2).sum():.2f} of {k}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>What happens in a crash.</strong> Correlations between risky assets tend to rise when markets fall, which is when you need them low.</li>
    <li><strong>Non-linear links.</strong> Two series can depend on each other and still show zero.</li>
    <li><strong>Different closing times.</strong> Daily returns of markets in different time zones look less related than they are. Weekly data avoids most of that.</li>
    <li><strong>Which asset carries the risk.</strong> Put the matrix into the <a href="/tools/portfolio-risk-calculator.html">portfolio risk calculator</a> with your weights for that.</li>
  </ul>
''' + refs('Fisher, R. A. (1921). “On the ‘Probable Error’ of a Coefficient of Correlation Deduced from a Small Sample.” <em>Metron</em> 1, 3–32.',
           'Fieller, E. C., Hartley, H. O. and Pearson, E. S. (1957). “Tests for Rank Correlation Coefficients. I.” <em>Biometrika</em> 44(3/4), 470–481.',
           'Longin, F. and Solnik, B. (2001). “Extreme Correlation of International Equity Markets.” <em>Journal of Finance</em> 56(2), 649–676.')


# ---- rolling ------------------------------------------------------------------------
ROLL = [round(m + e, 2) for m, e in zip([.9] * 40 + [-.7] * 14 + [1.1] * 66, draws(21, 120, 0, 3.6))]


def _rolling():
    r, w = [x / 100 for x in ROLL], 36
    win = [math.prod(1 + x for x in r[i:i + w]) ** (12 / w) - 1 for i in range(len(r) - w + 1)]
    full = math.prod(1 + x for x in r) ** (12 / len(r)) - 1
    up = sum(x > 0 for x in win)
    worst, best = min(win), max(win)
    rows = []
    for k in (12, 24, 36, 60):
        q = [math.prod(1 + x for x in r[i:i + k]) ** (12 / k) - 1 for i in range(len(r) - k + 1)]
        rows.append((f'{k} months', str(len(q)), f'{len(r) // k}', *(minus(f'{100 * v:.1f}%') for v in (min(q), sorted(q)[len(q) // 2], max(q))), f'{100 * sum(x > 0 for x in q) / len(q):.0f}%'))
    return f'''
  <p class="qm-lede">One yearly return describes one start date. Rolling returns show every start date in the record: how often a holding period made money, how bad the worst one was, and how
  volatility moved over time.</p>
''' + tool('rolling',
        ('Returns',
            field('series', 'Returns in %, oldest first', ' '.join(f'{x:g}' for x in ROLL), 'Paste a list or a column, or open a CSV with one number per line.', 'list', private=True, file=True),
            select('ppy', 'Returns are', PERIODS, '12'),
            field('w', 'Window (periods)', w, '36 monthly returns is three years.', 'int', 2))
    ) + MADE_UP + f'''
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Windows that made money</strong> is the share of start dates with a gain over the holding period. It is a fact about this record, not a probability for the next period.</li>
    <li><strong>Windows overlap.</strong> Two 36-month windows one month apart share 35 months. Eighty-five windows from ten years of data contain three independent ones, so do not treat them as 85 pieces of evidence.</li>
    <li><strong>The volatility chart</strong> shows whether one number can describe the risk. If it ranges from 8% to 30%, the average of the two is not what you will experience.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">window return   = (1 + r1)(1 + r2)...(1 + rw) - 1
a year          = (1 + window return)^(periods per year / w) - 1
volatility      = standard deviation of the w returns * sqrt(periods per year)
number of windows = n - w + 1</div>

  <h2>Worked example</h2>
  <p>The form opens with {len(r)} monthly returns and a {w}-month window.</p>
  <div class="qm-formula">windows          = {len(r)} - {w} + 1 = {len(win)}
full record      = {100 * full:.1f}% a year
worst window     = {100 * worst:.1f}% a year
best window      = {100 * best:.1f}% a year
made money in    = {up} of {len(win)} = {100 * up / len(win):.0f}%</div>
''' + table(['Holding period', 'Windows', 'Not overlapping', 'Worst a year', 'Median a year', 'Best a year', 'Made money'], rows, 'The same record at four holding periods. The range narrows with time mostly because yearly rates average out, not because total risk shrinks.') + f'''
  <h2>Python version</h2>
{code("""
import numpy as np
import pandas as pd

returns = pd.Series(np.random.default_rng(3).normal(0.007, 0.04, 120))      # monthly
window = 36
rolled = (1 + returns).rolling(window).apply(np.prod, raw=True).dropna() ** (12 / window) - 1
vol = returns.rolling(window).std().dropna() * np.sqrt(12)
print(f"{len(rolled)} windows, worst {rolled.min():.1%}, best {rolled.max():.1%}, "
      f"positive {(rolled > 0).mean():.0%}, volatility {vol.min():.0%} to {vol.max():.0%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Outcomes that never happened.</strong> A record without a crash has no bad windows in it. The <a href="/tools/strategy-robustness-analyzer.html">robustness analyzer</a> resamples the record to show some of what could have been.</li>
    <li><strong>The effect of fees and deposits,</strong> unless your returns already include them.</li>
    <li><strong>The depth of falls inside a window.</strong> A window can end positive after halving on the way. See the <a href="/tools/drawdown-recovery-calculator.html">drawdown calculator</a>.</li>
  </ul>
''' + refs('Bodie, Z. (1995). “On the Risk of Stocks in the Long Run.” <em>Financial Analysts Journal</em> 51(3), 18–22.',
           'Hansen, L. P. and Hodrick, R. J. (1980). “Forward Exchange Rates as Optimal Predictors of Future Spot Rates.” <em>Journal of Political Economy</em> 88(5), 829–853. (Overlapping observations.)')


# ---- robustness -------------------------------------------------------------------------
ROBUST = [round(x + (6.5 if i in (23, 24, 61) else 0), 2) for i, x in enumerate(draws(24, 96, .2, 2.5))]


def _robust():
    r, n = [x / 100 for x in ROBUST], 96
    ann = lambda q: math.prod(1 + x for x in q) ** (12 / len(q)) - 1
    top = set(sorted(range(n), key=lambda i: -r[i])[:round(n * .05)])
    cut = [0 if i in top else x for i, x in enumerate(r)]
    parts = [math.prod(1 + x for x in r[round(k * n / 6):round((k + 1) * n / 6)]) - 1 for k in range(6)]
    m = sum(r) / n
    sh = m / math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1)) * math.sqrt(12)
    return f'''
  <p class="qm-lede">A good backtest can rest on three lucky months. This analyzer puts a return series through five simple tests: different periods, missing the best days, higher costs,
  resampling, and the second half against the first.</p>
''' + tool('robust',
        ('Strategy returns',
            field('series', 'Returns in %, oldest first', ' '.join(f'{x:g}' for x in ROBUST), 'Net of the costs you have already counted. Paste a list, or open a CSV with one number per line.', 'list', private=True, file=True),
            select('ppy', 'Returns are', PERIODS, '12')),
        ('Stress',
            field('parts', 'Split the record into', 6, 'Equal consecutive parts, 2 to 12.', 'int', 2, 12),
            field('trades', 'Portfolio turnovers a year', 12, 'How many times a year the whole position is traded.', lo=0),
            field('cost', 'Extra cost per turnover (basis points)', 10, 'Deducted on top of what the returns include, then doubled and quadrupled.', lo=0, hi=1000))
    ) + MADE_UP + f'''
<!-- cols -->
  <h2>The five checks</h2>
''' + table(['Check', 'Why it matters', 'Passes if'], [
        ('The Sharpe range stays above zero', 'The record is one draw. Resampling shows others it could have been', 'The 5th percentile of 2,000 resampled Sharpe ratios is above zero'),
        ('Positive in most parts', 'An edge that exists should show up more than once', 'At least 80% of the parts made money'),
        ('Survives without its best periods', 'If a few months carry the result, the next few years may not contain one', 'Still positive with the best 5% of periods set to zero'),
        ('Survives twice the cost', 'Costs are usually underestimated', 'Still positive after deducting double your cost'),
        ('The second half holds up', 'Rules fitted to early data fade later', 'Second-half Sharpe is at least half of the first')], num=False) + f'''
  <p>The cut-offs are conventions, chosen before looking at any result and kept simple so that you can disagree with them. The count is a summary, not a probability.</p>

  <h2>Formula</h2>
  <div class="qm-formula">Sharpe            = mean / standard deviation * sqrt(periods per year)
without the best  = the largest 5% of returns replaced by 0
cost per period   = turnovers a year / periods per year * cost
resampling        = blocks of neighbouring returns, drawn with replacement,
                    block length = cube root of the number of returns</div>

  <h2>Worked example</h2>
  <p>The form opens with {n} monthly returns. Three of them were deliberately given a lucky boost.</p>
  <div class="qm-formula">return a year                       = {100 * ann(r):.1f}%     Sharpe {sh:.2f}
without the best {len(top)} months           = {100 * ann(cut):.1f}%
six parts of 16 months              = {', '.join(f'{100 * x:.0f}%' for x in parts)}
parts that made money               = {sum(x > 0 for x in parts)} of 6</div>
  <p>Five months out of {n} decide whether this strategy made money. That does not make it false. It means the average says little about a typical year.</p>

  <h2>Python version</h2>
{code("""
import numpy as np

r = np.random.default_rng(4).normal(0.006, 0.03, 120)             # monthly returns
sharpe = lambda x: x.mean() / x.std(ddof=1) * np.sqrt(12)
rng, n, b = np.random.default_rng(0), len(r), round(len(r) ** (1 / 3))

starts = rng.integers(0, n - b + 1, (2000, -(-n // b)))
draws = r[(starts[..., None] + np.arange(b)).reshape(2000, -1)[:, :n]]
low = np.quantile([sharpe(x) for x in draws], 0.05)

trimmed = r.copy()
trimmed[np.argsort(r)[-round(n * 0.05):]] = 0
checks = {"range above zero": low > 0,
          "most parts positive": np.mean([np.prod(1 + p) > 1 for p in np.array_split(r, 6)]) >= 0.8,
          "without best 5%": np.prod(1 + trimmed) > 1,
          "second half": sharpe(r[n // 2:]) >= sharpe(r[:n // 2]) / 2}
print(f"Sharpe {sharpe(r):.2f}, 5th percentile {low:.2f}", {k: bool(v) for k, v in checks.items()})
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Whether the rules were fitted to this data.</strong> A strategy tuned on the whole record passes every check here. If you kept the results of the versions you rejected, use the <a href="/tools/backtest-overfitting-calculator.html">overfitting calculator</a>, which was built for that.</li>
    <li><strong>How sensitive the rules are.</strong> Change the parameters slightly and run the backtest again. A result that disappears when 20 days becomes 21 was never there.</li>
    <li><strong>What the next year could look like.</strong> For that, resample your trades in the <a href="/tools/monte-carlo-trading-simulator.html">Monte Carlo trading simulator</a>.</li>
    <li><strong>Errors in the backtest.</strong> Look-ahead, missing delisted stocks and impossible fills make every test look better.</li>
  </ul>
''' + refs('Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.',
           'Harvey, C. R. and Liu, Y. (2015). “Backtesting.” <em>Journal of Portfolio Management</em> 42(1), 13–28.',
           'Sullivan, R., Timmermann, A. and White, H. (1999). “Data-Snooping, Technical Trading Rule Performance, and the Bootstrap.” <em>Journal of Finance</em> 54(5), 1647–1691.')


# ---- PBO ---------------------------------------------------------------------------------
def pbo_rows():
    r = random.Random(17)
    return [[round(r.gauss(.1, 2.4), 1) for _ in range(10)] for _ in range(96)]


PBO_ROWS = pbo_rows()


def pbo(rows, S):
    L, N_ = len(rows) // S, len(rows[0])
    bad = loss = n = 0
    ins = outs = 0.0
    def sharpe(part, j):
        x = [q[j] for q in part]
        m = sum(x) / len(x)
        return m / math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
    for pick in itertools.combinations(range(S), S // 2):
        a = [rows[t] for b in pick for t in range(b * L, (b + 1) * L)]
        o = [rows[t] for b in range(S) if b not in pick for t in range(b * L, (b + 1) * L)]
        sa, so = [sharpe(a, j) for j in range(N_)], [sharpe(o, j) for j in range(N_)]
        k = sa.index(max(sa))
        w = (sum(x < so[k] for x in so) + (so.count(so[k]) + 1) / 2) / (N_ + 1)
        bad, loss, n = bad + (w <= .5), loss + (so[k] < 0), n + 1
        ins, outs = ins + sa[k], outs + so[k]
    return bad / n, loss / n, n, ins / n, outs / n


def _pbo():
    p, loss, n, a, b = pbo(PBO_ROWS, 8)
    k = math.sqrt(12)
    text = ','.join(f'V{j + 1}' for j in range(10)) + '\n' + '\n'.join(','.join(f'{x:g}' for x in q) for q in PBO_ROWS)
    return f'''
  <p class="qm-lede">You tested several versions of a strategy and the best one looks good. Paste the returns of all of them. This calculator checks whether choosing the best on one half of
  the data would have helped on the other half, for every way of splitting it.</p>
''' + tool('pbo',
        ('Every version you tried',
            field('data', 'One column per version, one row per period, in %', text, 'Include the versions you rejected: they are the evidence. Headers and a date column are optional.', 'table', lo=2, private=True, file=True),
            select('ppy', 'Returns are', PERIODS, '12'),
            select('blocks', 'Number of blocks', [('6', '6 blocks, 20 splits'), ('8', '8 blocks, 70 splits'), ('10', '10 blocks, 252 splits'), ('12', '12 blocks, 924 splits'), ('16', '16 blocks, 12,870 splits')], '8', 'More blocks give more splits of shorter pieces. Keep at least ten rows per block if you can.'))
    ) + f'''
  <p class="q-note">The example holds ten made-up versions with no real difference between them, 96 monthly returns each. Any winner is a lucky one.</p>
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>The probability of overfitting</strong> is how often the version that won on one half finished in the lower half of the field on the other. Near 50%, your selection had no value. Near 0%, the ranking is stable.</li>
    <li><strong>It judges the selection, not the strategy.</strong> A low value with a poor out-of-sample Sharpe means you reliably found the best of a bad set.</li>
    <li><strong>In-sample against out-of-sample Sharpe</strong> is the drop to expect after you pick a winner.</li>
  </ul>

  <h2>Method</h2>
  <p>This is combinatorially symmetric cross-validation, from Bailey, Borwein, López de Prado and Zhu. It needs no model of the returns.</p>
  <div class="qm-formula">1. cut the rows into S equal blocks, in time order
2. for every choice of S/2 blocks:
     choose the version with the best Sharpe ratio on those blocks
     find its rank r among the N versions on the remaining blocks
     w = r / (N + 1),   logit = ln( w / (1 - w) )
3. PBO = share of the choices with logit &lt;= 0</div>

  <h2>Worked example</h2>
  <p>The form opens with ten versions, 96 rows and 8 blocks of 12.</p>
  <div class="qm-formula">ways to choose 4 blocks of 8        = {n}
winner ends in the lower half        = {round(p * n)} of {n}
PBO                                  = {100 * p:.0f}%
Sharpe where it was chosen           = {a * k:.2f} a year
Sharpe of the same version elsewhere = {b * k:.2f} a year
chosen version loses money elsewhere = {100 * loss:.0f}% of splits</div>
  <p>The winners look respectable where they were picked. On the other half almost nothing is left, which is right: the versions are random numbers.</p>

  <h2>Which overfitting tool to use</h2>
''' + table(['You have', 'Use', 'It tells you'], [
        ('Returns of every version', 'This calculator', 'Whether picking the best one works'),
        ('The best Sharpe and the number of tries', '<a href="/tools/deflated-sharpe-ratio-calculator.html">Deflated Sharpe Ratio</a>', 'Whether the winner beats what luck would give'),
        ('One return series', '<a href="/tools/strategy-robustness-analyzer.html">Robustness analyzer</a>', 'Whether the result depends on a few periods')], num=False) + f'''
  <h2>Python version</h2>
{code("""
import itertools
import numpy as np
from scipy.stats import rankdata

def pbo(returns, blocks=8):
    parts = np.array_split(returns[:len(returns) // blocks * blocks], blocks)
    sharpe = lambda x: x.mean(0) / x.std(0, ddof=1)
    below = []
    for pick in itertools.combinations(range(blocks), blocks // 2):
        inside = np.vstack([parts[i] for i in pick])
        outside = np.vstack([parts[i] for i in range(blocks) if i not in pick])
        best = np.argmax(sharpe(inside))
        w = rankdata(sharpe(outside))[best] / (returns.shape[1] + 1)
        below.append(w <= 0.5)
    return np.mean(below)

rng = np.random.default_rng(0)
noise = rng.normal(0.1, 2.4, (96, 10))
skill = noise.copy(); skill[:, 3] += 2
print(f"no skill {pbo(noise):.0%}, one real version {pbo(skill):.0%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>What you left out.</strong> If you paste only the good versions, the answer is too kind.</li>
    <li><strong>A precise probability from little data.</strong> The splits share the same rows, so 12,870 of them are not 12,870 experiments. With pure noise, single datasets of the size above give anything from about 15% to 85%.</li>
    <li><strong>Problems common to all versions.</strong> Look-ahead or missing delisted stocks lift every column alike and go unnoticed.</li>
  </ul>
  <p>Our <a href="/learn/dsr-trials-experiment.html">experiment with many trials</a> shows how fast the best of a random set starts to look skilled.</p>
''' + refs('Bailey, D. H., Borwein, J. M., López de Prado, M. and Zhu, Q. J. (2017). “The Probability of Backtest Overfitting.” <em>Journal of Computational Finance</em> 20(4), 39–69.', BLDP14,
           'White, H. (2000). “A Reality Check for Data Snooping.” <em>Econometrica</em> 68(5), 1097–1126.')


# ---- portfolio backtest ---------------------------------------------------------------------
def bt_rows():
    r, out = random.Random(16), []
    for i in range(84):
        m = r.gauss(0, 1) - (1.5 if 30 <= i < 36 else 0)
        out.append((f'{2018 + i // 12}-{i % 12 + 1:02d}', round(.95 + 4.1 * m, 2), round(.25 - .15 * m + 1.2 * r.gauss(0, 1), 2), round(.4 + 4 * r.gauss(0, 1), 2)))
    return out


BT_ROWS = bt_rows()


def run_portfolio(rows, w, every, cost):
    V = 1 - sum(w) * cost
    h = [x * V for x in w]
    eq, paid = [1.0], sum(w) * cost
    for t, q in enumerate(rows):
        h = [a * (1 + b / 100) for a, b in zip(h, q[1:])]
        V = sum(h)
        if every and (t + 1) % every == 0 and t < len(rows) - 1:
            c = cost * sum(abs(a - b * V) for a, b in zip(h, w))
            paid += c
            V -= c
            h = [b * V for b in w]
        eq.append(V)
    top, dd = 0, 0
    for v in eq:
        top = max(top, v)
        dd = max(dd, 1 - v / top)
    r = [b / a - 1 for a, b in zip(eq, eq[1:])]
    m = sum(r) / len(r)
    return dict(cagr=eq[-1] ** (12 / len(rows)) - 1, vol=math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1) * 12), dd=dd, paid=paid, last=[a / V for a in h], end=eq[-1])


def _backtest():
    w = [.6, .3, .1]
    a = {k: run_portfolio(BT_ROWS, w, k, .001) for k in (0, 1, 3, 12)}
    b = a[12]
    text = 'date,Stocks,Bonds,Gold\n' + '\n'.join(','.join([q[0]] + [f'{x:g}' for x in q[1:]]) for q in BT_ROWS)
    rows = [({0: 'Never', 1: 'Every month', 3: 'Every quarter', 12: 'Every year'}[k], f'{100 * v["cagr"]:.2f}%', f'{100 * v["vol"]:.1f}%', f'{100 * v["dd"]:.1f}%', f'{100 * v["paid"]:.2f}%', f'{100 * v["last"][0]:.0f}%') for k, v in a.items()]
    return f'''
  <p class="qm-lede">Test a portfolio on your own data: choose the weights, how often to rebalance and what trading costs, and see growth, falls and turnover beside the same portfolio left
  alone and an equal split. Free, with no account and no upload.</p>
''' + tool('backtest',
        ('Market data',
            select('kind', 'The numbers are', [('returns', 'Returns, in %'), ('prices', 'Prices or values')], 'returns', 'Use prices adjusted for dividends and splits.', 'text'),
            select('ppy', 'One row is a', [('12', 'Month'), ('252', 'Day'), ('52', 'Week'), ('4', 'Quarter'), ('1', 'Year')], '12'),
            field('data', 'One column per asset, one row per date', text, 'Headers and a date column are optional. Paste from a spreadsheet or open a CSV file. Every row needs a number for every asset.', 'table', lo=1, private=True, file=True)),
        ('Plan',
            field('weights', 'Target weights (%), in column order', '60 30 10', 'Up to 100% in total. The rest stays in cash and earns nothing.', 'list', private=True),
            select('every', 'Rebalance', [('0', 'Never'), ('1', 'Every row'), ('3', 'Every 3 rows'), ('6', 'Every 6 rows'), ('12', 'Every 12 rows'), ('21', 'Every 21 rows'), ('63', 'Every 63 rows'), ('252', 'Every 252 rows')], '12', 'With monthly data, 12 rows is a year. With daily data, 21 rows is about a month.'),
            field('cost', 'Trading cost (basis points)', 10, 'Charged on everything bought and sold, including the first purchase.', lo=0, hi=1000),
            field('start', 'Starting amount', 10000, 'Any currency.', lo=0.01, private=True),
            field('cash', 'Cash rate for Sharpe (% a year)', 2, 'Your own assumption.', 'pct', -20, 100))
    ) + f'''
  <p class="q-note">We cannot give away price histories, so the simulator comes with made-up data: three invented assets over seven years, with one planned fall. Replace it with an export from your broker or data provider.</p>
<!-- cols -->
  <h2>How to read the result</h2>
  <ul>
    <li><strong>Compare the columns, not only the first one.</strong> If leaving the portfolio alone did as well, rebalancing was not worth its cost in this period. It may still have kept the risk where you wanted it.</li>
    <li><strong>Worst fall</strong> is measured on the rows you provide. Monthly data hides falls within a month.</li>
    <li><strong>Turnover</strong> counts purchases and sales. Selling 5% of the portfolio to buy 5% of something else is 10%.</li>
  </ul>

  <h2>Method</h2>
  <div class="qm-formula">start:            buy the target weights, pay the cost on the amount bought
each row:         holding_i = holding_i * (1 + return_i)
every k rows:     traded = sum | holding_i - weight_i * value |
                  value  = value - cost * traded
                  holding_i = weight_i * value
return a year   = (final / start)^(rows per year / rows) - 1
worst fall      = largest 1 - value / highest value so far</div>
  <p>Weights are set with information available at that date: the decision uses the closing value and the new weights earn the next row&rsquo;s return. No row is ever used to choose a weight that applies to the same row.</p>

  <h2>Worked example</h2>
  <p>The form opens with a 60/30/10 portfolio, rebalanced yearly at {10} basis points.</p>
  <div class="qm-formula">final value of 1    = {b['end']:.4f} after {len(BT_ROWS)} months
return a year       = {b['end']:.4f}^(12/{len(BT_ROWS)}) - 1 = {100 * b['cagr']:.2f}%
volatility          = {100 * b['vol']:.1f}%
worst fall          = {100 * b['dd']:.1f}%
trading costs       = {100 * b['paid']:.2f}% of the starting value, in total</div>
''' + table(['Rebalanced', 'Return a year', 'Volatility', 'Worst fall', 'Costs paid', 'Stocks at the end'], rows, 'The same weights with different rebalancing. Invented data: the order of the rows says nothing about real markets.') + f'''
  <h2>Python version</h2>
{code("""
import numpy as np

def backtest(returns, weights, every, cost):
    w = np.asarray(weights, float)
    value = 1 - w.sum() * cost
    hold, cash, path = w * value, value * (1 - w.sum()), [1.0]
    for t, r in enumerate(returns, 1):
        hold = hold * (1 + r)
        value = hold.sum() + cash
        if every and t % every == 0 and t < len(returns):
            value -= cost * np.abs(hold - w * value).sum()
            hold, cash = w * value, value * (1 - w.sum())
        path.append(value)
    return np.array(path)

rng = np.random.default_rng(1)
months = rng.multivariate_normal([.008, .002], [[.0016, 0], [0, .0001]], 120)
for every in (0, 12):
    p = backtest(months, [.6, .4], every, .001)
    fall = (1 - p / np.maximum.accumulate(p)).max()
    print(f"every {every:>2}: {p[-1] ** (12 / 120) - 1:.2%} a year, worst fall {fall:.1%}")
""")}
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>What would have been chosen at the time.</strong> If you picked today&rsquo;s winners and tested them on the past, the result is high by construction. This is survivorship bias, and no calculator can remove it from your data.</li>
    <li><strong>Whether it will repeat.</strong> Seven years are one sample. Run the result through the <a href="/tools/strategy-robustness-analyzer.html">robustness analyzer</a>, or paste the yearly statistics into the <a href="/tools/monte-carlo-trading-simulator.html">simulator</a>.</li>
    <li><strong>Tax, fund fees, borrowing and currency.</strong> None are included unless they are in your data.</li>
    <li><strong>Trading rules.</strong> This tests fixed weights. Strategies that switch in and out need their own code; our note on <a href="/learn/how-to-model-slippage-in-backtests.html">modelling slippage</a> covers the part that is usually missing.</li>
  </ul>
''' + refs('Perold, A. F. and Sharpe, W. F. (1988). “Dynamic Strategies for Asset Allocation.” <em>Financial Analysts Journal</em> 44(1), 16–27.',
           'Brown, S. J., Goetzmann, W., Ibbotson, R. G. and Ross, S. A. (1992). “Survivorship Bias in Performance Studies.” <em>Review of Financial Studies</em> 5(4), 553–580.',
           'Tsai, C. S.-Y. (2001). “Rebalancing Diversified Portfolios of Various Risk Profiles.” <em>Journal of Financial Planning</em> 14(10), 104–110.')


def _spec(slug, h1, title, description, body):
    return dict(slug=f'tools/{slug}.html', h1=h1, title=title + ' | QuantMedia', description=description, body=body, more=True)


TOOL_PAGES = [
    _spec('risk-of-ruin-calculator', 'Risk of ruin calculator', 'Risk of Ruin Calculator for Traders, Exact',
          'Exact chance that a trading strategy falls to your ruin level, from win rate, payoff, costs and risk per trade, with the largest size that keeps it under 1%.', _ruin()),
    _spec('kelly-criterion-calculator', 'Kelly criterion calculator', 'Kelly Criterion Calculator for Trading',
          'Kelly position size after costs, with half Kelly, the chance of ever losing half, and how uncertain the answer is given the number of trades behind it.', _kelly()),
    _spec('trading-expectancy-calculator', 'Trading expectancy calculator', 'Trading Expectancy Calculator',
          'Expectancy per trade, in money and in R, with profit factor, break-even win rate, a confidence range and the number of trades needed to show an edge.', _expectancy()),
    _spec('cagr-calculator', 'CAGR calculator', 'CAGR Calculator: Compound Annual Growth Rate',
          'Compound annual growth rate from two values and a time span, after inflation, with doubling time, years to a goal and why averages of returns mislead.', _cagr()),
    _spec('sortino-ratio-calculator', 'Sortino ratio calculator', 'Sortino Ratio Calculator From Returns',
          'Paste returns to get the Sortino ratio, downside deviation, a resampled range and the Sharpe ratio. Uses all periods, and shows the common spreadsheet error.', _sortino()),
    _spec('correlation-matrix-calculator', 'Correlation matrix calculator', 'Correlation Matrix Calculator for Portfolios',
          'Paste returns or prices of up to 60 assets for a correlation matrix with a confidence range for every pair and the number of independent bets it holds.', _correlation()),
    _spec('rolling-returns-calculator', 'Rolling returns and volatility calculator', 'Rolling Returns and Volatility Calculator',
          'Paste a return series to chart the return and volatility of every holding period, with the best and worst start dates and the share that made money.', _rolling()),
    _spec('strategy-robustness-analyzer', 'Trading strategy robustness analyzer', 'Trading Strategy Robustness Analyzer',
          'Five tests for a backtest: sub-periods, missing the best days, doubled costs, resampled Sharpe ratio, and the second half against the first. Free.', _robust()),
    _spec('backtest-overfitting-calculator', 'Backtest overfitting calculator', 'Backtest Overfitting Calculator (PBO, CSCV)',
          'Paste the returns of every strategy version you tried to get the probability of backtest overfitting by combinatorially symmetric cross-validation.', _pbo()),
    _spec('portfolio-backtest-simulator', 'Portfolio backtest simulator', 'Free Portfolio Backtest Simulator With Rebalancing',
          'Backtest portfolio weights on your own returns or prices, with rebalancing and trading costs. Growth, drawdown, Sharpe and turnover. No account or upload.', _backtest()),
]

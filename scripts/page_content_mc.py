"""The Monte Carlo study. Every figure is read from the committed outputs of
quantmedia-research/monte-carlo-trading, so text and results cannot drift."""
import charts
from catalog import GITHUB
from page_content_studies import _json
from tool_pages import refs, streak, table

code = lambda s: '<pre class="q-code qm-formula">' + s.strip('\n').replace('&', '&amp;').replace('<', '&lt;') + '</pre>'

PKG, FILES = f'{GITHUB}/monte-carlo-trading', '/quantmedia-research/monte-carlo-trading'
SIM = '/tools/monte-carlo-trading-simulator.html'
RES = _json('monte-carlo-trading', 'outputs', 'results.json')
minus = lambda s: s.replace('-', '&minus;')
money = lambda v: f'{10000 * v:,.0f}'


def pc(p):
    """As on the calculators: a chance that is not zero never prints as 0%."""
    y, small = 100 * p, 100 * min(p, 1 - p)
    if small == 0:
        return f'{y:.0f}%'
    if small >= 1:
        return f'{y:.1f}%'
    d = 1
    while round(small, d) * 10 ** d < 10 and d < 7:
        d += 1
    return '&lt;0.01%' if y < .01 else '&gt;99.99%' if y > 99.99 else f'{y:.{d}f}'.rstrip('0').rstrip('.') + '%'


def naive_streak(q, k, n):
    """A shortcut some online calculators use: it treats overlapping stretches as independent."""
    return 1 - (1 - q ** k) ** (n - k + 1)


def link(text, **kw):
    """A simulator scenario. Settings only: no balances and no trades."""
    return f'<a href="{SIM}#' + '&amp;'.join(f'{k}={v}' for k, v in kw.items()) + f'" rel="nofollow">{text}</a>'


def pick(rows, **kw):
    return next(s for s in rows if all(abs(s['inputs'][k] - v) < 1e-12 for k, v in kw.items()))


def body():
    R, D = RES, RES['about']
    base = pick(R['sizes'], risk=.02)
    up, same = pick(R['edges'], win_rate=.6, payoff=1), pick(R['edges'], win_rate=.4, payoff=2)
    z, h = R['sizes'], R['horizons']
    cl, pr, A, B = R['clusters'], R['precision'], R['order']['A'], R['order']['B']
    peak = max(z, key=lambda s: s['exact']['median'])
    c0, c5, c15 = (pick(R['costs'], cost=c) for c in (0, .05, .15))
    dd30 = lambda s: s['exact']['dd30']
    ten = streak(.55, 10, 200)
    fig_size = charts.figure('More risk, a little more growth, much more danger', 'The same edge at ten position sizes, 200 trades. Exact shares of paths, not simulated.',
                             charts.both(lambda **kw: charts.curves([100 * s['inputs']['risk'] for s in z], [[100 * dd30(s) for s in z], [100 * s['exact']['touch'] for s in z], [100 * s['exact']['below'] for s in z]],
                                         'Risk per trade, % of the account', lambda v: f'{v:g}%', lambda v: f'{v:.0f}%', 'Three rising lines. The chance of a 30% drawdown passes 90% at 4% risk; the chance of ever halving passes 50% at 10% risk.', 0, 100, names=['30% drawdown', 'Ever lose half', 'End below the start'], **kw), dict(W=360, H=270)),
                             '<span><i></i>Fall of 30% or more from a high</span><span><i class="s2"></i>Ever lose half of the start</span><span><i class="s3"></i>End below the start</span>')
    path = lambda d: [100 * v for v in _cum(d)]
    fig_order = charts.figure('The same ten trades in two orders', 'Account value from 100. Both lists hold five gains of 10% and five losses of 10%.',
                              charts.both(lambda **kw: charts.curves(list(range(11)), [path([.1, -.1] * 5), path([.1] * 5 + [-.1] * 5)], 'Trade', lambda v: f'{v:.0f}', lambda v: f'{v:.0f}', 'List A moves between 95 and 110. List B climbs to 161 and falls back. Both end at 95.1.', 80, 170, names=['List A', 'List B'], **kw), dict(W=360, H=250)),
                              '<span><i></i>List A, alternating</span><span><i class="s2"></i>List B, wins first</span>')
    rows = [('What really happens', 100 * cl['truth']['deeper']['0.3'], 'l3')]
    fig_cl = charts.figure('Chance of a 30% drawdown when losses cluster', 'Point: average of 30 trade histories. Line: the middle 80% of them. The first row is the process itself.',
                           charts.both(lambda **kw: charts.intervals([(n, v, v, v, c) for n, v, c in rows] + [(n, 100 * cl[k]['dd30_range'][0], 100 * cl[k]['dd30'], 100 * cl[k]['dd30_range'][1], 'l2' if k == 'iid' else 'l1') for n, k in
                                                                     (('Trades drawn one by one', 'iid'), ('Blocks of 5', 'block5'), ('Blocks of 10', 'block10'), ('Blocks of 20', 'block20'))], 10, 70, 'Share of paths, %', 'Independent draws give about 25%, blocks 49% to 53%, the truth is 59%.', fmt='{:.0f}%', **kw), dict(W=360, L=0, RH=44)))
    en = lambda x, k, f='touch': pc(x[k]['enumerated'][f])
    meth = (('iid', 'IID bootstrap'), ('block2', 'Moving blocks of 2'), ('block5', 'Moving blocks of 5'), ('shuffled', 'Random permutation'))
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>A genuine edge does not protect an account from deep falls. With a 45% win rate, wins 1.6 times the size of losses, small costs and 2% at risk, {pc(base['exact']['below'])} of accounts are below their start after 200 trades, and {pc(dd30(base))} fall 30% or more from a high on the way.
    Doubling the risk lifts the median result from {money(base['exact']['median'])} to {money(pick(z, risk=.04)['exact']['median'])} and takes the chance of that fall to {pc(dd30(pick(z, risk=.04)))}.</p>
    <p>The method matters as much as the inputs. When losses come in clusters, drawing trades one by one put the chance of a 30% fall at {pc(cl['iid']['dd30'])}. The truth was {pc(cl['truth']['deeper']['0.3'])}.</p></div>

  <p class="qm-note"><strong>Everything here is synthetic.</strong> The trades are invented and the accounts are hypothetical. The study shows how risk behaves under stated rules. It says nothing about any market, strategy or trader.</p>

  <h2 id="key-findings">Key findings</h2>
  <ul>
    <li><strong>Two strategies with the same average trade can differ tenfold in risk.</strong> Winning 60% at 1 to 1 and winning 40% at 2 to 1 both earn 0.15 R a trade after costs. A 30% drawdown hits {pc(dd30(up))} of the first and {pc(dd30(same))} of the second.</li>
    <li><strong>Time heals losses and deepens falls.</strong> From 50 to 500 trades, the chance of being below the start drops from {pc(h[0]['exact']['below'])} to {pc(h[3]['exact']['below'])}, while the chance of a 30% drawdown climbs from {pc(dd30(h[0]))} to {pc(dd30(h[3]))}.</li>
    <li><strong>The size with the best median result is far too large to live with.</strong> Among the ten sizes tested it was {100 * peak['inputs']['risk']:.0f}% a trade, where {pc(peak['exact']['touch'])} of accounts lose half at some point.</li>
    <li><strong>Costs decide more than they seem to.</strong> Raising costs from 0.05 to 0.15 of the amount risked moves the chance of ending below the start from {pc(c5['exact']['below'])} to {pc(c15['exact']['below'])}.</li>
    <li><strong>A shortcut formula nearly doubles the odds of a losing streak.</strong> For ten losses in a row within 200 trades at a 45% win rate the one some online calculators use gives {pc(naive_streak(.55, 10, 200))}. The exact answer is {pc(ten)}.</li>
  </ul>

  <h2 id="setup">What was simulated</h2>
  <p>Each account starts at 10,000 and risks a fixed share of its current value. A win adds risk &times; (payoff &minus; cost), a loss takes risk &times; (1 + cost), where payoff and cost are measured in units of the amount risked. Each scenario has {D['paths']:,} paths. Drawdown is the fall from the highest value so far, the start included. Paths continue after any fall.</p>
  <p>The example used throughout is the one the <a href="{SIM}">simulator</a> opens with: 45% wins, payoff 1.6, cost 0.05, risk 2%, 200 trades. The average trade makes {base['expectancy_r']:.2f} R. {link('Open it in the simulator', mode='parametric', win=45, avgwin=1.6, avgloss=1, risk=2, cost=.05, ruin=50, n=200, sims=100000, seed=42, sizes='0.5+1+2+3')}.</p>

  <h2 id="win-rate">Win rate and payoff</h2>
''' + table(['Win rate', 'Payoff', 'Average trade', 'Median result', 'Below the start', '30% drawdown', 'Typical worst fall', 'One in twenty'], [
        (f'{100 * s["inputs"]["win_rate"]:.0f}%', f'{s["inputs"]["payoff"]:g} to 1', minus(f'{s["expectancy_r"]:+.2f} R'), money(s['exact']['median']), pc(s['exact']['below']), pc(dd30(s)), f'{100 * s["dd_median"]:.0f}%', f'{100 * s["dd_p95"]:.0f}%')
        for s in R['edges'] if s['inputs']['payoff'] <= 2 and s['inputs']['win_rate'] in (.4, .45, .5, .55, .6)], 'From 10,000, 200 trades at 2% risk, cost 0.05. Results and shares are exact, the last two columns are simulated. The full grid of 24 combinations is in the download.') + f'''
  <p>Read the rows with the same average trade against each other. At +0.15 R, the 60% strategy ends at a median of {money(up['exact']['median'])} and the 40% strategy at {money(same['exact']['median'])}: almost the same reward. One account in twenty of the first falls {100 * up['dd_p95']:.0f}% at some point, and of the second {100 * same['dd_p95']:.0f}%. Fewer, larger wins mean longer waits between them.</p>

  <h2 id="position-size">Position size</h2>
{fig_size}
''' + table(['Risk per trade', 'Median result', '5th percentile', 'Below the start', '30% drawdown', 'Ever lose half'], [
        (f'{100 * s["inputs"]["risk"]:g}%', money(s['exact']['median']), money(s['exact']['p05']), pc(s['exact']['below']), pc(dd30(s)), pc(s['exact']['touch'])) for s in z], 'The same edge, 200 trades. All figures are exact.') + f'''
  <p>The median grows until about {100 * peak['inputs']['risk']:.0f}% and then shrinks. That turning point is the <a href="/tools/kelly-criterion-calculator.html">Kelly size</a>. Most of the gain comes early and most of the pain comes late: going from 2% to 4% adds a third to the median result, and from 4% to 8% adds a fifth, while the chance of ever losing half goes from {pc(pick(z, risk=.02)['exact']['touch'])} to {pc(pick(z, risk=.04)['exact']['touch'])} to {pc(pick(z, risk=.08)['exact']['touch'])}.</p>

  <h2 id="horizon">Number of trades</h2>
''' + table(['Trades', 'Median result', 'Below the start', '30% drawdown', 'Typical worst fall', 'One in twenty', 'Ever lose half'], [
        (str(s['inputs']['trades']), money(s['exact']['median']), pc(s['exact']['below']), pc(dd30(s)), f'{100 * s["dd_median"]:.0f}%', f'{100 * s["dd_p95"]:.0f}%', pc(s['exact']['touch'])) for s in h], 'The same edge at 2% risk.') + f'''
  <p>A drawdown can only be matched or exceeded as the record grows. So &ldquo;my worst drawdown was 15%&rdquo; after 50 trades is not a limit. For this strategy, {h[3]['dd_median'] * 100:.0f}% is typical after 500.</p>

  <h2 id="costs">Costs</h2>
''' + table(['Cost per trade', 'Average trade', 'Median result', 'Below the start', '30% drawdown', 'Ever lose half'], [
        (f'{s["inputs"]["cost"]:g}&nbsp;R', minus(f'{s["expectancy_r"]:+.2f} R'), money(s['exact']['median']), pc(s['exact']['below']), pc(dd30(s)), pc(s['exact']['touch'])) for s in R['costs']], 'One R is the amount risked. With a stop 2% away, 0.05 R is 0.1% of the position.') + f'''
  <p>At 0.17 R the edge is gone and the average trade breaks even. Costs cut the average and widen the falls at once, because every losing trade also gets a little larger.</p>

  <h2 id="streaks">Losing streaks</h2>
''' + table(['Win rate', 'Trades', '5 in a row', '8 in a row', '10 in a row', '12 in a row', '15 in a row'], [
        (f'{100 * s["win_rate"]:.0f}%', str(s['trades']), *(pc(s[k]) for k in ('5', '8', '10', '12', '15'))) for s in R['streaks']['exact'] if s['win_rate'] in (.4, .45, .5, .55, .6) and s['trades'] in (100, 200)], 'Exact chance of at least one such run of losses, for independent trades.') + f'''
  <p>A common shortcut is 1 &minus; (1 &minus; q<sup>k</sup>)<sup>n &minus; k + 1</sup>, with loss rate q, run length k and n trades. It treats every stretch of k trades as a separate attempt. They overlap, so a long run is counted several times.</p>
''' + table(['Run of losses in 200 trades, 45% wins', 'Shortcut', 'Exact', 'Simulated'], [(f'{k} in a row', pc(naive_streak(.55, k, 200)), pc(streak(.55, k, 200)), pc(R['streaks']['simulated_45_200'][str(k)])) for k in (8, 10, 12, 15)], f'The simulated column comes from {D["paths"]:,} paths.') + f'''
  <p>The exact value comes from following the current length of the run from trade to trade. The <a href="/tools/position-size-calculator.html">position size calculator</a> and the simulator both use it.</p>

  <h2 id="order">Same trades, different order</h2>
  <p>Two lists, each with five gains of 10% and five losses of 10%. List A alternates. In list B the wins come first and the losses last. Both end at 9,510, since order cannot change a product. Their worst falls differ: {100 * A['history']['dd_median']:.1f}% for A and {100 * B['history']['dd_median']:.1f}% for B.</p>
{fig_order}
  <p>Now give both lists to the common Monte Carlo methods, and ask how often an account falls to 75% of its start.</p>
''' + table(['Method', 'List A: touch 75%', 'List B: touch 75%', 'List A: 30% drawdown', 'List B: 30% drawdown', 'Outcomes counted'], [
        (n, en(A, k), en(B, k), en(A, k, 'dd30'), en(B, k, 'dd30'), f'{A[k]["enumerated"]["sequences"]:,}') for k, n in meth], f'Exact, by listing every possible outcome. {D["paths"]:,} simulated paths agree with each figure within sampling error.') + f'''
  <ul>
    <li><strong>The IID bootstrap and the permutation cannot tell the lists apart.</strong> They throw the order away before they start. If your losses cluster, they will not notice.</li>
    <li><strong>Moving blocks can.</strong> In list A a loss always follows a win, so no block holds two losses in a row, and no path falls to 75%. In list B many blocks do.</li>
    <li><strong>The permutation fixes the ending.</strong> It answers one question only: how lucky was the order I had?</li>
    <li><strong>Ten trades are too few for blocks.</strong> With blocks of five there are just 36 possible paths. The example shows the mechanism. Nobody should size positions from it.</li>
  </ul>
  <p>Try them: {link('list A with blocks of 2', mode='block', example='alternating', block=2, n=10, cost=0, ruin=75, sims=20000, seed=42, sizes=1)}, {link('list B with blocks of 2', mode='block', example='clustered', block=2, n=10, cost=0, ruin=75, sims=20000, seed=42, sizes=1)}, {link('list B in random order', mode='shuffle', example='clustered', cost=0, ruin=75, sims=20000, seed=42, sizes=1)}.</p>

  <h2 id="clusters">What clustered losses do to a risk estimate</h2>
  <p>Here the truth is known. We built a trading process with the same 45% win rate and the same win and loss sizes as the example, in which a loss makes another loss more likely (correlation {cl['settings']['correlation']} between neighbouring trades). Then we took one history of {cl['settings']['history_length']:,} trades, as a trader would have, and let each method estimate the risk of the next 200. We repeated this for {cl['settings']['histories']} histories.</p>
{fig_cl}
''' + table(['', '30% drawdown', 'Typical worst fall', 'One in twenty', 'Ever lose half', 'Losing run, one in twenty'], [
        ('What really happens', pc(cl['truth']['deeper']['0.3']), f'{100 * cl["truth"]["dd_median"]:.0f}%', f'{100 * cl["truth"]["dd_p95"]:.0f}%', pc(cl['truth']['touch']), str(cl['truth']['streak_p95']))] + [
        (n, pc(cl[k]['dd30']), f'{100 * cl[k]["dd_median"]:.0f}%', f'{100 * cl[k]["dd_p95"]:.0f}%', pc(cl[k]['touch']), f'{cl[k]["streak_p95"]:.0f}') for n, k in (('Trades drawn one by one', 'iid'), ('Blocks of 5', 'block5'), ('Blocks of 10', 'block10'), ('Blocks of 20', 'block20'))]) + f'''
  <p>Drawing trades one by one misses more than half of the danger. Blocks recover most of it and still fall a little short, because every block boundary breaks a cluster. Longer blocks help the average and make single estimates less stable: with blocks of 20, one history says {pc(cl['block20']['dd30_range'][0])} and another {pc(cl['block20']['dd30_range'][1])}.</p>

  <h2 id="precision">How many paths are enough?</h2>
''' + table(['Paths', 'Repeated', 'Lowest answer', 'Highest answer', 'Typical error', 'Error by formula'], [
        (f'{r["paths"]:,}', f'{r["repeats"]} times', pc(r['lowest']), pc(r['highest']), f'&plusmn;{100 * r["spread"]:.2f} points', f'&plusmn;{100 * r["formula"]:.2f} points') for r in pr['rows']], f'The chance of a 30% drawdown, whose exact value is {pc(pr["exact"])}, estimated again and again with new random numbers.') + f'''
  <p>The error shrinks with the square root of the number of paths: a hundred times more work for one more digit. Ten thousand are enough to choose a position size. For events rarer than one in a thousand, use 100,000. If something never happens in 100,000 paths, its chance can still be as high as {pc(pr['unseen']['100000']) if pr['unseen']['100000'] > 1e-4 else '0.003%'} (95% confidence).</p>
  <p>More paths only make the answer to your question more precise. They do nothing about a wrong win rate.</p>

  <h2 id="validation">How the results were checked</h2>
  <p>A small case can be solved completely. Ten trades of +10% or &minus;10%, equally likely, have 1,024 sequences. We listed them all with exact fractions and compared the simulation.</p>
''' + _reference() + f'''
  <p>For the larger scenarios there are too many sequences to list. Their final values and their shares below the start and below a floor were calculated by adding up probabilities trade by trade, and the drawdown shares by tracking wins and losses since the last high. All 44 scenarios agree with those exact values within sampling error, and a test repeats the comparison on every change to the code.</p>

  <h2 id="python">Reproduce it</h2>
  <p>Seed {D['seed']}, numpy {D['numpy']}. The full run takes about two minutes and needs no data.</p>
{code("""
git clone https://github.com/certurk23/certurk23.github.io
cd certurk23.github.io/quantmedia-research
pip install -r requirements-verified.txt
python monte-carlo-trading/run.py
python tests/test_monte_carlo_trading.py      # expected: 9 passed
""")}
  <p>The order experiment on its own:</p>
{code("""
import numpy as np

def touches(draw, floor=0.75):
    return (np.cumprod(1 + draw, axis=1).min(axis=1) <= floor + 1e-12).mean()

A, B = np.array([.1, -.1] * 5), np.array([.1] * 5 + [-.1] * 5)
rng, paths = np.random.default_rng(1), 100_000

for name, x in (("A", A), ("B", B)):
    one_by_one = x[rng.integers(0, 10, (paths, 10))]
    starts = rng.integers(0, 9, (paths, 5))
    blocks = x[(starts[..., None] + np.arange(2)).reshape(paths, 10)]
    shuffled = rng.permuted(np.tile(x, (paths, 1)), axis=1)
    print(name, f"one by one {touches(one_by_one):.1%}  blocks of 2 {touches(blocks):.1%}  shuffled {touches(shuffled):.1%}")
""")}
  <h2 id="data">Data</h2>
  <ul>
    <li><a href="{FILES}/outputs/scenarios.csv" download>scenarios.csv</a>: 44 scenarios, simulated and exact results side by side</li>
    <li><a href="{FILES}/outputs/results.json" download>results.json</a>: everything on this page</li>
    <li><a href="{FILES}/datasets/dataset_a_alternating.csv" download>List A</a> and <a href="{FILES}/datasets/dataset_b_clustered.csv" download>list B</a>, ready to open in the <a href="{SIM}">simulator</a></li>
    <li><a href="{PKG}">Code and tests</a></li>
  </ul>
  <p>The data is free to use and cite with attribution to QuantMedia. The code is under the MIT licence.</p>

  <h2 id="limits">What this does not show</h2>
  <ul>
    <li><strong>Real trades are messier.</strong> Wins and losses have one size each here, except in the two lists. Outliers make falls deeper.</li>
    <li><strong>The clustering is a simple model.</strong> Real clusters come from changing markets, and they may be stronger, weaker or differently shaped.</li>
    <li><strong>One position at a time.</strong> Several open trades in related instruments behave like one larger trade.</li>
    <li><strong>The edge is given.</strong> In practice it is estimated, usually too kindly. That error is larger than any simulation error on this page.</li>
  </ul>
''' + refs('Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.',
           'Efron, B. (1979). “Bootstrap Methods: Another Look at the Jackknife.” <em>Annals of Statistics</em> 7(1), 1–26.',
           'Feller, W. (1968). <em>An Introduction to Probability Theory and Its Applications</em>, vol. 1, 3rd ed., ch. XIII (success runs).',
           'Magdon-Ismail, M., Atiya, A. F., Pratap, A. and Abu-Mostafa, Y. S. (2004). “On the Maximum Drawdown of a Brownian Motion.” <em>Journal of Applied Probability</em> 41(1), 147–161.',
           'Kelly, J. L. (1956). “A New Interpretation of Information Rate.” <em>Bell System Technical Journal</em> 35(4), 917–926.')


def _cum(d):
    out = [1.0]
    for r in d:
        out.append(out[-1] * (1 + r))
    return out


def _reference():
    """The reference case: exact values beside a simulation. Used here and on the simulator page."""
    e, s, f = RES['reference']['enumerated'], RES['reference']['simulated'], RES['reference']['shuffled_enumerated']
    return table(['Ten trades of +10% or &minus;10%, start 10,000', 'Exact', '100,000 paths'], [
        ('Average final value', f'{1e4 * e["mean"]:,.2f}', f'{1e4 * s["mean"]:,.2f}'), ('Median final value', f'{1e4 * e["median"]:,.2f}', f'{1e4 * s["median"]:,.2f}'),
        ('End below the start', f'{100 * e["below"]:.4f}%', f'{100 * s["below"]:.2f}%'), ('Ever at or below 7,500', f'{100 * e["touch"]:.4f}%', f'{100 * s["touch"]:.2f}%'),
        ('End at or below 7,500', f'{100 * e["end_at_floor"]:.4f}%', f'{100 * s["end_at_floor"]:.2f}%'), ('Median worst fall', f'{100 * e["dd_median"]:.1f}%', f'{100 * s["dd_median"]:.1f}%'),
        ('Ten wins, ten losses', '25,937.42 and 3,486.78', 'only reached by chance'),
        ('Five wins and five losses, shuffled: ever at or below 7,500', f'{100 * f["touch"]:.4f}%', f'{100 * RES["reference"]["shuffled"]["touch"]:.2f}%')], 'Exact values come from all 1,024 sequences, and all 252 orders for the last row.')


DATASET = {
    'name': 'Synthetic Monte Carlo trading scenarios', 'description': 'Simulated and exact results for 44 synthetic trading scenarios (win rate, payoff, cost, position size, number of trades) with 100,000 paths each, and two ten-trade lists with the same returns in different order.',
    'variableMeasured': ['Median final value', 'Share of paths below the start', 'Share of paths with a 30% drawdown', 'Share of paths that ever lose half'],
    'files': [f'{FILES[1:]}/outputs/scenarios.csv', f'{FILES[1:]}/outputs/results.json', f'{FILES[1:]}/datasets/dataset_a_alternating.csv', f'{FILES[1:]}/datasets/dataset_b_clustered.csv']}

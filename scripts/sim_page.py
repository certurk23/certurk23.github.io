"""The Monte Carlo trading simulator page.

The worked example is computed here with the exact recursion, not by simulation,
so the page can state numbers that a reader's own run must come close to."""
import html
import json
import math
import random

from page_content_mc import RES as S, _reference, pc
from tool_pages import field, refs, select, streak, table

WIN, AVGW, AVGL, COST, RISK, TRADES, RUIN, CAPITAL = .45, 1.6, 1, .05, .02, 200, .5, 10000
UP, DOWN = 1 + RISK * (AVGW - COST) / AVGL, 1 - RISK * (AVGL + COST) / AVGL


def exact(n, p, up, down, floor):
    """P(finish below start) and P(ever at or below floor) for win/loss paths."""
    lu, ld, lf = math.log(up), math.log(down), math.log(floor) + 1e-12
    live, every, hit = [1.0], [1.0], 0.0
    for t in range(1, n + 1):
        step = lambda a: [(a[w] * (1 - p) if w < t else 0) + (a[w - 1] * p if w else 0) for w in range(t + 1)]
        live, every = step(live), step(every)
        for w in range(t + 1):
            if live[w] and w * lu + (t - w) * ld <= lf:
                hit += live[w]
                live[w] = 0.0
    return sum(v for w, v in enumerate(every) if w * lu + (n - w) * ld < -1e-9), hit


def example_trades():
    """Forty made-up account returns in %, fixed seed."""
    r = random.Random(2027)
    return [round(r.choice([r.uniform(.6, 4.2), r.uniform(.4, 2.6)]) if r.random() < .47 else -r.uniform(.5, 2.1), 2) for _ in range(40)]


LISTS = {'alternating': [10, -10] * 5, 'clustered': [10] * 5 + [-10] * 5}


def param(f):
    return f.replace('<div class="q-f"', '<div class="q-f" data-for="parametric"', 1)


def body():
    below, ruin = exact(TRADES, WIN, UP, DOWN, RUIN)
    need = next(w for w in range(TRADES + 1) if w * math.log(UP) + (TRADES - w) * math.log(DOWN) > 0)
    med = math.ceil(TRADES * WIN)                                    # median of this binomial
    fin = CAPITAL * UP ** med * DOWN ** (TRADES - med)
    mean = CAPITAL * (WIN * UP + (1 - WIN) * DOWN) ** TRADES
    rows = []
    for m in (.5, 1, 2, 3, 5):
        u, d = 1 + m * (UP - 1), 1 + m * (DOWN - 1)
        b, r = exact(TRADES, WIN, u, d, RUIN)
        rows.append((f'{100 * RISK * m:g}%', f'{CAPITAL * u ** med * d ** (TRADES - med):,.0f}', pc(b), pc(r)))
    trades = example_trades()
    examples = html.escape(json.dumps({'forty': ' '.join(f'{x:g}' for x in trades), **{k: ' '.join(map(str, v)) for k, v in LISTS.items()}}), quote=True)
    return f'''
  <p class="qm-lede">Turn a win rate or your own list of trades into thousands of possible account paths. See likely drawdowns, losing streaks and the chance of ruin before you risk money. Free, private, in your browser.</p>
  <div class="q-tool q-sim" data-hypothetical>
    <form class="q-in2" id="simulator" data-sim data-engine="{{engine}}" data-examples="{examples}" action="#" novalidate>
      <div class="q-fields q-ess">
        {select('mode', 'Method', [('parametric', 'Win rate and average win/loss'), ('bootstrap', 'My trades, drawn at random'), ('block', 'My trades, in blocks'), ('shuffle', 'My trades, in random order')], 'parametric', 'The four methods answer different questions. <a href="#methods">Which one?</a>', 'text').replace('class="q-f"', 'class="q-f wide"')}
        {param(field('win', 'Win rate (%)', 45, 'Share of trades that make money.', 'pct', 0, 100))}
        {param(field('avgwin', 'Average win', AVGW, 'In any unit: multiples of risk, points, money.', lo=0))}
        {param(field('avgloss', 'Average loss', AVGL, 'Same unit, as a positive number. Only the ratio matters.', lo=0))}
        {field('risk', 'Risk per trade (%)', 2, 'Share of the account lost on an average losing trade, before costs.', 'pct', 0.0001, 100)}
        {field('n', 'Number of trades', TRADES, 'Per path, up to 10,000.', 'int', 1, 10000)}
      </div>
      <fieldset class="q-mine" data-for="bootstrap block shuffle" hidden><legend>Your trades</legend><div class="q-fields">
        {select('example', 'Trade list', [('forty', 'Example: 40 made-up trades'), ('alternating', 'Example: 5 wins, 5 losses, alternating'), ('clustered', 'Example: 5 wins, then 5 losses'), ('own', 'My own list')], 'forty', 'Paste or open your own below. <a href="/assets/examples/trades-example.csv" download>Example CSV file</a>.', 'text').replace('class="q-f"', 'class="q-f wide"')}
        {field('trades', 'One result per trade, oldest first', ' '.join(f'{x:g}' for x in trades), 'A list, a column from a spreadsheet, or a CSV file.', 'list', private=True)}
        {select('unit', 'The numbers are', [('pct', 'Return on the account, in %'), ('r', 'Multiples of the amount risked (R)'), ('money', 'Profit or loss in money')], 'pct', 'Account returns already include your position size. The other two are sized by the risk per trade.', 'text').replace('class="q-f"', 'class="q-f wide"')}
        <div class="q-f wide" hidden><label for="mcColumn">Column with the trade results</label><select id="mcColumn"></select></div></div>
        <p class="q-status" id="mcRead" role="status"></p>
        <div class="q-fields" data-for="block" hidden>{field('block', 'Block length (trades)', 5, 'Neighbouring trades kept together. Longer blocks keep longer streaks.', 'int', 1)}</div></fieldset>
      <div class="q-btns q-run"><button class="q-btn" id="mcRun" type="submit">Run the simulation</button><button class="q-btn alt" id="mcStop" type="button" hidden>Cancel</button>
        <progress class="mc-bar" id="mcBar" max="1" value="0" aria-label="Simulation progress" hidden></progress></div>
      <p class="q-status" id="mcSay" role="status"></p><p class="q-status" id="mcNote" role="status"></p>
      <details class="q-adv" data-wide><summary>More settings<span>costs, capital, ruin level, seed</span></summary><div class="q-fields">
        {field('cost', 'Costs per trade', COST, 'Spread, fees and slippage of one round trip, in the unit of the average win and loss. 0 if they are already net.', lo=0)}
        {field('capital', 'Starting capital', f'{CAPITAL}', 'Any currency. Scales the results and is never put in a link.', lo=0.01, private=True)}
        {field('ruin', 'Ruin level (% of start)', 50, 'You would stop here. 50 means half the money is gone. Paths go on after touching it.', 'pct', 0, 99.99)}
        {field('sims', 'Number of simulations', 10000, '100 to 100,000. <a href="#enough">How many are enough?</a>', 'int', 100, 100000)}
        {field('seed', 'Random seed', 42, 'The same seed and inputs always give the same result.', 'int', 0, 4294967295)}
        {field('sizes', 'Position sizes to compare', '0.5 1 2 3', 'As multiples of your own size.', 'text').replace('data-kind="text"', 'data-kind="list"')}</div>
        <div class="q-btns"><button class="q-btn alt" type="reset">Reset to the example</button></div></details>
    </form>
    <div class="q-out" id="out-sim">
      <p class="q-hyp"><strong>Hypothetical.</strong> Results of a model, not a forecast or a trading record.</p>
      <div class="q-err" role="alert"></div>
      <div class="q-res">
        <div class="q-tiles res"></div><p class="q-read"></p>
        <details class="q-why" data-wide><summary>What this means</summary><div id="mcWhy"></div></details>
        <div id="mcFan"></div>
        <div class="q-seg" role="group" aria-label="Chart options"><button type="button" id="mcPaths" aria-pressed="true">Single paths</button><button type="button" id="mcLog" aria-pressed="false">Log scale</button></div>
        <div class="q-btns q-four"><button class="q-btn alt" type="button" id="mcReport">Download report</button><button class="q-btn alt" type="button" id="mcCsv">Download CSV</button><button class="q-btn alt" type="button" id="mcLink">Copy a link</button></div>
      </div>
      <noscript><p>The simulator needs JavaScript. The methods, formulas, exact examples and a Python version are below.</p></noscript>
    </div>
  </div>
  <div id="mc-more" class="q-mcmore" data-hypothetical></div>
  <div class="q-simbar" id="mcDock"><button class="q-btn" type="button" id="mcRun2">Run the simulation</button><button class="q-btn alt" type="button" id="mcStop2" hidden>Cancel</button><progress class="mc-bar" max="1" value="0" aria-label="Simulation progress" hidden></progress><button class="q-btn alt" type="button" id="mcJump"><span>Results</span><b></b></button></div>
  <p class="q-note">Everything runs on your device. Files you open are read into memory and discarded with the page. Links hold the settings only, never your capital or your trades.</p>
<!-- cols -->
  <h2 id="what">How does Monte Carlo simulation work in trading?</h2>
  <p>A trading record shows one path: your trades in the order they happened to arrive. Monte Carlo simulation creates thousands of other paths from the same statistics or the same trades, and counts what happens to them. The spread between the paths shows how much of a result is the strategy and how much is luck.</p>
  <p>Each path starts with your capital. Every trade multiplies the account by one plus its return, so gains and losses compound. At the end you have a range of final values, a worst fall for every path and the share of paths that reached a level you could not accept.</p>

  <h2 id="methods">Which method should I use?</h2>
''' + table(['Method', 'What it does', 'Use it when', 'What it cannot show'], [
        ('Win rate and averages', 'Each trade is an independent win or loss of fixed size', 'You have statistics but no list, or you are planning a strategy', 'Trades of varying size, outliers, streaks beyond pure chance'),
        ('Drawn at random', 'Bootstrap: picks from your own trades, with replacement', 'You have a list and the trades do not depend on each other', 'Losses larger than any in your list. Clusters of losses'),
        ('In blocks', 'Moving-block bootstrap: copies runs of neighbouring trades', 'Good and bad trades come in clusters', 'The same, and results depend on the block length'),
        ('In random order', 'Permutation: every trade exactly once, shuffled', 'You ask whether your drawdown was lucky or unlucky', 'Any change in the final result. With compounding, order cannot alter it')], num=False) + f'''
  <h3 id="bootstrap-vs-shuffle">Bootstrap or trade reshuffling?</h3>
  <p>Reshuffling keeps your exact trades and asks how the ride could have differed. The final value never changes. The bootstrap also lets good and bad trades appear more or less often than they did, so it answers the wider question of what the next trades could bring. For planning, use the bootstrap. If losses tend to follow losses, use blocks: in <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html#clusters">our study</a> drawing trades one by one put the chance of a 30% drawdown at {pc(S['clusters']['iid']['dd30'])} when it was really {pc(S['clusters']['truth']['deeper']['0.3'])}.</p>

  <h2 id="how-to">How do I test my trading strategy with it?</h2>
  <ol>
    <li><strong>Start with your numbers.</strong> Enter win rate, average win, average loss and the share of the account you risk. Put costs under &ldquo;More settings&rdquo;.</li>
    <li><strong>Look at the worst fall, not the median.</strong> Could you keep trading after the fall that one path in twenty suffers?</li>
    <li><strong>Lower the risk until the answer is yes.</strong> The table of position sizes shows what you give up.</li>
    <li><strong>Repeat with a lower win rate.</strong> Yours is an estimate. If five points less ruins the result, the edge is thin.</li>
    <li><strong>If you have a trade list, switch to your own trades</strong> and compare random draws with blocks.</li>
  </ol>
  <h3 id="csv">How do I import trades from a CSV file?</h3>
  <p>Choose one of the &ldquo;My trades&rdquo; methods and press &ldquo;Open a CSV file&rdquo;, or paste a column from a spreadsheet. One row is one trade. If the file has several columns, pick the one with the result. Say whether the numbers are returns in %, multiples of risk or money. Commas, semicolons, tabs and decimal commas are understood. If a row is not a number, the tool names the line and stops instead of skipping it. Here is an <a href="/assets/examples/trades-example.csv" download>example file</a>. The file is read on your device and never uploaded.</p>

  <h2 id="risks">Three risks that are easily confused</h2>
  <dl class="qm-def">
    <dt>Finishing below the start</dt><dd>Looks only at the end. A path that halves and recovers does not count.</dd>
    <dt>Maximum drawdown</dt><dd>The largest fall from any earlier high. It can be deep on a path that ends with a large profit.</dd>
    <dt>Touching the ruin level</dt><dd>Whether the account was ever at or below a level you chose, measured against the start. It counts even if the path recovers, because you would have stopped.</dd>
  </dl>

  <h2 id="profitable">Can a profitable strategy still lose money?</h2>
  <p>Yes, often. The form opens with a strategy that wins {100 * WIN:.0f}% of the time, makes {AVGW} on a win for every {AVGL} it loses, pays {COST} in costs and risks {100 * RISK:.0f}% per trade, for {TRADES} trades. Its average trade makes money. Still, about {100 * below:.0f} in 100 accounts are below their start at the end.</p>
  <h3 id="example">Worked example, with exact answers</h3>
  <div class="qm-formula">win  multiplies the account by 1 + {RISK} * ({AVGW} - {COST}) / {AVGL} = {UP:.5f}
loss multiplies the account by 1 - {RISK} * ({AVGL} + {COST}) / {AVGL} = {DOWN:.5f}

wins needed to finish above the start: {need} of {TRADES}
chance of fewer than {need} wins        = {100 * below:.2f}%
median: {med} wins, {CAPITAL:,} * {UP:.5f}^{med} * {DOWN:.5f}^{TRADES - med} = {fin:,.0f}
mean:   {CAPITAL:,} * ({WIN} * {UP:.5f} + {1 - WIN:.2f} * {DOWN:.5f})^{TRADES}  = {mean:,.0f}
chance of ever losing half        = {100 * ruin:.2f}%</div>
  <p>These figures come from adding up probabilities, not from simulation. They are possible because in this method only the number of wins matters. The simulator should land within a few tenths of a point of them.</p>

  <h2 id="position-size">How does position sizing affect trading risk?</h2>
''' + table(['Risk per trade', 'Median final value', 'Finish below the start', 'Ever lose half'], rows, f'The same edge at five sizes, exact, from a start of {CAPITAL:,}.') + f'''
  <p>More risk raises the median only up to a point, then lowers it, while the chance of ruin never stops rising. The <a href="/tools/kelly-criterion-calculator.html">Kelly calculator</a> finds that point, and the <a href="/tools/risk-of-ruin-calculator.html">risk of ruin calculator</a> finds the largest size that keeps ruin under 1%.</p>

  <h2 id="drawdown">What is a realistic maximum drawdown?</h2>
  <p>Larger than the one in your record, and it grows with the number of trades. For the example strategy:</p>
''' + table(['Trades', 'Typical worst fall', 'One account in twenty', 'Chance of a 30% fall'], [(str(h['inputs']['trades']), f'{100 * h["dd_median"]:.0f}%', f'{100 * h["dd_p95"]:.0f}%', pc(h['exact']['dd30'])) for h in S['horizons']], '100,000 paths each, at 2% risk. The last column is exact.') + f'''
  <p>Plan for the one-in-twenty figure, for more trades than you have made so far.</p>

  <h2 id="streak">How likely are ten losing trades in a row?</h2>
''' + table(['Win rate', 'In 100 trades', 'In 200 trades', 'In 500 trades'], [(f'{100 * p:.0f}%', *(pc(streak(1 - p, 10, n)) for n in (100, 200, 500))) for p in (.4, .45, .5, .55, .6)], 'Exact chance of at least one run of ten or more losses, for independent trades.') + f'''
  <p>The results above show the same for your own win rate and for other lengths. Some calculators use a shortcut that <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html#streaks">overstates these odds</a>, in some cases by almost double.</p>

  <h2 id="enough">How many simulations are enough?</h2>
  <p>Ten thousand for most decisions. Repeating the same question with new random numbers gives an idea of the error:</p>
''' + table(['Simulations', 'Lowest answer', 'Highest answer', 'Typical error'], [(f'{r["paths"]:,}', pc(r['lowest']), pc(r['highest']), f'&plusmn;{100 * r["spread"]:.1f} points') for r in S['precision']['rows']], f'Chance of a 30% drawdown in the example, exact value {pc(S["precision"]["exact"])}, estimated between 12 and 400 times each.') + f'''
  <p>For rare events use 100,000. If nothing happened in 100,000 paths, the true chance is still only known to be below about 0.003%, with 95% confidence.</p>

  <h2 id="accuracy">How accurate is this simulator?</h2>
  <p>As a calculation, it is checked against exact answers. For a small case every possible outcome can be listed:</p>
''' + _reference() + f'''
  <p>You can <a href="#mode=parametric&amp;win=50&amp;avgwin=1&amp;avgloss=1&amp;risk=10&amp;cost=0&amp;ruin=75&amp;n=10&amp;sims=100000&amp;seed=42&amp;sizes=1" rel="nofollow">load this case</a> and compare. Automated tests repeat it for several seeds, and do the same for the bootstrap, blocks and shuffling: all 279,936 samples of seven trades from six, every choice of blocks, all 720 orderings. The
  <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/test_mc_reference.js">tests</a>, the <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/mc_references.py">enumeration</a> and the <a href="https://github.com/certurk23/certurk23.github.io/blob/main/assets/mc-engine.js">simulator itself</a> are public.</p>
  <p>As a statement about your future, it is only as good as the inputs. A win rate measured on 100 trades can be off by ten points, and no number of paths repairs that.</p>

  <h2 id="backtest">Monte Carlo simulation or backtesting?</h2>
  <p>They answer different questions, and the simulation needs the backtest first. A backtest asks whether the rules made money on past prices. The simulation takes that result as given and asks how else it could have gone. It cannot find a mistake in the backtest or notice that the rules were tuned to the data. Check that with the <a href="/tools/backtest-overfitting-calculator.html">overfitting calculator</a> or the <a href="/tools/strategy-robustness-analyzer.html">robustness analyzer</a>, and read <a href="/topics/backtesting-strategy-validation.html">how to validate a backtest</a>.</p>

  <h2 id="formula">Formulas and units</h2>
  <div class="qm-formula">win:   equity -> equity * (1 + risk * (average win - cost) / average loss)
loss:  equity -> equity * (1 - risk * (average loss + cost) / average loss)

your own trades
  account returns   equity -> equity * (1 + (result - cost) / 100)
  multiples of R    equity -> equity * (1 + risk * (result - cost))
  money             equity -> equity * (1 + risk * (result - cost) / average losing trade)

drawdown            = 1 - equity / highest equity so far, starting capital included
ruin                = equity touches ruin level * starting capital at any trade
expected shortfall  = average return of the worst 5% of paths
percentile p        = value that a share p of the paths stays below
upper limit for an event never seen in n paths = 1 - 0.05^(1/n)</div>
  <p>Risk and cost enter once, in the multiplier. Averages are in any one unit, because only their ratio matters. A path that reaches zero stops there. The position size table uses the same random trades at every size.</p>

  <h2 id="python">The same analysis in Python</h2>
  <p>It will not reproduce the browser&rsquo;s random numbers, and it should agree with the exact figures above to within sampling error.</p>
  <pre class="q-code qm-formula">import numpy as np

def simulate(returns_or_none, n=200, sims=10_000, seed=42, ruin=0.5, block=None,
             win_rate=0.45, avg_win=1.6, avg_loss=1.0, cost=0.05, risk=0.02):
    """Returns final equity, maximum drawdown and a ruin flag for each path."""
    rng = np.random.default_rng(seed)
    if returns_or_none is None:                       # win/loss model
        win = risk * (avg_win - cost) / avg_loss
        loss = -risk * (avg_loss + cost) / avg_loss
        r = np.where(rng.random((sims, n)) &lt; win_rate, win, loss)
    else:                                             # bootstrap, in blocks if asked
        x, b = np.asarray(returns_or_none, float), block or 1
        start = rng.integers(0, len(x) - b + 1, (sims, -(-n // b)))
        r = x[(start[..., None] + np.arange(b)).reshape(sims, -1)[:, :n]]
    path = np.cumprod(np.maximum(1 + r, 0), axis=1)
    path = np.hstack([np.ones((sims, 1)), path])      # drawdown counts from the start
    drawdown = 1 - path / np.maximum.accumulate(path, axis=1)
    return path[:, -1], drawdown.max(axis=1), (path &lt;= ruin).any(axis=1)

final, dd, ruined = simulate(None)
print(f"median {{10_000 * np.median(final):,.0f}}, below start {{(final &lt; 1).mean():.1%}}, "
      f"ruin {{ruined.mean():.1%}}, median drawdown {{np.median(dd):.1%}}")</pre>

  <h2 id="limits">What this cannot tell you</h2>
  <ul>
    <li><strong>Whether your edge is real.</strong> The simulator takes your win rate and averages as the truth. If they come from a tuned backtest, every path inherits the same optimism.</li>
    <li><strong>What a market has not done yet.</strong> Resampling can only rearrange losses you have already had. A gap larger than any in your list never appears.</li>
    <li><strong>How trades overlap.</strong> Trades are taken one after another. Ten positions open at once in similar stocks are closer to one large trade.</li>
    <li><strong>How size changes the price.</strong> Costs stay constant whatever the position. The <a href="/tools/transaction-cost-calculator.html">cost calculator</a> models impact.</li>
    <li><strong>A change of regime.</strong> Every method assumes the future draws from the same distribution as the past.</li>
  </ul>
  <p>The full experiment behind the tables on this page, with data and code: <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html">what 100,000 paths reveal about drawdown, risk and position sizing</a>.</p>
''' + refs('Efron, B. (1979). “Bootstrap Methods: Another Look at the Jackknife.” <em>Annals of Statistics</em> 7(1), 1–26.',
           'Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.',
           'Magdon-Ismail, M., Atiya, A. F., Pratap, A. and Abu-Mostafa, Y. S. (2004). “On the Maximum Drawdown of a Brownian Motion.” <em>Journal of Applied Probability</em> 41(1), 147–161.',
           'Wilson, E. B. (1927). “Probable Inference, the Law of Succession, and Statistical Inference.” <em>Journal of the American Statistical Association</em> 22(158), 209–212.')

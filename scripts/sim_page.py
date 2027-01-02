"""The Monte Carlo trading simulator page.

The worked example is computed here with the exact recursion, not by simulation,
so the page can state numbers that a reader's own run must come close to."""
import math
import random

from tool_pages import N, field, refs, select, table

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
        rows.append((f'{100 * RISK * m:g}%', f'{CAPITAL * u ** med * d ** (TRADES - med):,.0f}', f'{100 * b:.1f}%', f'{100 * r:.1f}%' if r > .0005 else '&lt;0.1%'))
    trades = example_trades()
    return f'''
  <p class="qm-lede">A backtest shows one path: the trades in the order they happened to arrive. This simulator draws thousands of other paths the same
  edge could have produced, and shows how much of the result is the edge and how much is luck. It is free, it runs in your browser, and your trades never leave it.</p>
  <div class="q-tool" data-hypothetical>
    <form class="q-in2" data-sim data-engine="{{engine}}" action="#" novalidate>
      <fieldset><legend>Method</legend><div class="q-fields">
        {select('mode', 'How to create the paths', [('parametric', 'Win rate and average win/loss'), ('bootstrap', 'My trades, drawn at random'), ('block', 'My trades, in blocks'), ('shuffle', 'My trades, in random order')], 'parametric', 'The four methods answer different questions. <a href="#methods">Which one should I use?</a>', 'text').replace('class="q-f"', 'class="q-f wide"')}</div></fieldset>
      <fieldset data-for="parametric"><legend>The edge</legend><div class="q-fields">
        {field('win', 'Win rate (%)', 45, 'Share of trades that make money.', 'pct', 0, 100)}
        {field('avgwin', 'Average winning trade', AVGW, 'In any unit: multiples of risk, points, money.', lo=0)}
        {field('avgloss', 'Average losing trade', AVGL, 'Same unit, as a positive number. Only the ratio of the two matters.', lo=0)}</div></fieldset>
      <fieldset data-for="bootstrap block shuffle" hidden><legend>Your trades</legend><div class="q-fields">
        {select('unit', 'The numbers are', [('pct', 'Return on the account, in %'), ('r', 'Multiples of the amount risked (R)'), ('money', 'Profit or loss in money')], 'pct', 'Account returns already include your position size. The other two are sized by the risk per trade below.', 'text').replace('class="q-f"', 'class="q-f wide"')}
        {field('trades', 'One result per trade, oldest first', ' '.join(f'{t:g}' for t in trades), 'Paste a list or a column, or open a CSV file. The forty results shown are made up.', 'list', private=True)}
        <div class="q-f wide" hidden><label for="mcColumn">Column with the trade results</label><select id="mcColumn"></select></div></div>
        <p class="q-status" id="mcRead" role="status"></p>
        <div class="q-fields" data-for="block" hidden>{field('block', 'Block length (trades)', 5, 'Neighbouring trades kept together. Longer blocks keep longer streaks.', 'int', 1)}</div></fieldset>
      <fieldset><legend>Size, costs and ruin</legend><div class="q-fields">
        {field('risk', 'Risk per trade (%)', 2, 'Share of the account lost on an average losing trade, before costs.', 'pct', 0.0001, 100)}
        {field('cost', 'Costs and slippage per trade', COST, 'Spread, fees and slippage of one round trip, in the same unit as the average win and loss. Enter 0 if your averages are already net.', lo=0)}
        {field('capital', 'Starting capital', f'{CAPITAL}', 'Any currency. It scales the results and is never put in a link.', lo=0.01, private=True)}
        {field('ruin', 'Ruin level (% of the start)', 50, 'You would stop here. 50 means half the money is gone.', 'pct', 0, 99.99)}</div></fieldset>
      <fieldset><legend>Simulation</legend><div class="q-fields">
        {field('n', 'Number of trades', TRADES, 'Per path, up to 10,000.', 'int', 1, 10000)}
        {field('sims', 'Number of simulations', 10000, '100 to 100,000.', 'int', 100, 100000)}
        {field('seed', 'Random seed', 42, 'The same seed and inputs always give the same result.', 'int', 0, 4294967295)}
        {field('sizes', 'Position sizes to compare', '0.5 1 2 3', 'As multiples of your own size.', 'text').replace('data-kind="text"', 'data-kind="list"')}</div></fieldset>
      <div class="q-btns q-run"><button class="q-btn" id="mcRun" type="submit">Run the simulation</button><button class="q-btn alt" id="mcStop" type="button" hidden>Cancel</button><button class="q-btn alt" type="reset">Reset</button>
        <progress id="mcBar" max="1" value="0" aria-label="Simulation progress" hidden></progress></div>
      <p class="q-status" id="mcSay" role="status"></p>
    </form>
    <div class="q-out" id="out-sim">
      <p class="q-hyp"><strong>Hypothetical simulation.</strong> Not a forecast and not a trading record.</p>
      <div class="q-err" role="alert"></div>
      <div class="q-res">
        <div class="q-tiles res"></div><p class="q-read"></p>
        <div class="q-seg" role="group" aria-label="Chart options"><button type="button" id="mcPaths" aria-pressed="true">Single paths</button><button type="button" id="mcLog" aria-pressed="false">Log scale</button></div>
        <div id="mcFan"></div>
        <div class="q-btns"><button class="q-btn alt" type="button" id="mcCsv">Download results (CSV)</button><button class="q-btn alt" type="button" id="mcLink">Copy a link to this scenario</button></div>
      </div>
      <noscript><p>The simulator needs JavaScript. The methods, formulas, a worked example with exact numbers and a Python version are below.</p></noscript>
    </div>
  </div>
  <div id="mc-more" class="q-mcmore" data-hypothetical></div>
  <p class="q-note">Everything runs on your device in a background thread. Files you open are read into memory and discarded with the page. Shared links hold the scenario only, never your capital or your trades.</p>
<!-- cols -->
  <h2 id="methods">Which method answers which question</h2>
''' + table(['Method', 'What it does', 'Use it when', 'What it cannot show'], [
        ('Win rate and averages', 'Each trade is an independent win or loss of fixed size', 'You have statistics but no list, or you are planning a strategy', 'Trades of varying size, outliers, streaks beyond pure chance'),
        ('Drawn at random', 'Bootstrap: picks from your own trades, with replacement', 'You have a list and the trades do not depend on each other', 'Losses larger than any in your list. Clusters of losses'),
        ('In blocks', 'Moving-block bootstrap: copies runs of neighbouring trades', 'Good and bad trades come in clusters, as in most trend strategies', 'The same, and results depend on the block length'),
        ('In random order', 'Permutation: every trade exactly once, shuffled', 'You ask whether your drawdown was lucky or unlucky', 'Any change in the final result. With compounding, order cannot alter it')], num=False) + f'''
  <p>The position size table uses the same random trades at every size, so the rows differ because of the size and nothing else.</p>

  <h2>How to read the results</h2>
  <ul>
    <li><strong>The median</strong> is the middle path. The average is higher, because a few lucky paths pull it up. Plan on the median.</li>
    <li><strong>The shaded bands</strong> hold 50% and 90% of paths at each trade. They are not a limit: one path in ten is outside them at any point.</li>
    <li><strong>Ruin</strong> counts every path that ever touched your level, including those that later recovered. You would have stopped.</li>
    <li><strong>The sampling range</strong> under each percentage says how precise the simulation is. It says nothing about whether your inputs are right, and that error is usually far larger.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">win:   equity -> equity * (1 + risk * (average win - cost) / average loss)
loss:  equity -> equity * (1 - risk * (average loss + cost) / average loss)

your own trades
  account returns   equity -> equity * (1 + (result - cost) / 100)
  multiples of R    equity -> equity * (1 + risk * (result - cost))
  money             equity -> equity * (1 + risk * (result - cost) / average losing trade)

drawdown = 1 - equity / highest equity so far, starting capital included
ruin     = equity touches ruin level * starting capital at any trade</div>
  <p>Risk and cost enter once, in the multiplier. Equity compounds. A path that reaches zero stops there.</p>

  <h2>Worked example, with exact answers</h2>
  <p>The form opens with a strategy that wins {100 * WIN:.0f}% of the time, makes {AVGW} on a win for every {AVGL} it loses, pays {COST} in costs and risks {100 * RISK:.0f}% per trade, for {TRADES} trades.</p>
  <div class="qm-formula">win  multiplies the account by 1 + {RISK} * ({AVGW} - {COST}) / {AVGL} = {UP:.5f}
loss multiplies the account by 1 - {RISK} * ({AVGL} + {COST}) / {AVGL} = {DOWN:.5f}

wins needed to finish above the start: {need} of {TRADES}
chance of fewer than {need} wins        = {100 * below:.2f}%
median: {med} wins, {CAPITAL:,} * {UP:.5f}^{med} * {DOWN:.5f}^{TRADES - med} = {fin:,.0f}
mean:   {CAPITAL:,} * ({WIN} * {UP:.5f} + {1 - WIN:.2f} * {DOWN:.5f})^{TRADES}  = {mean:,.0f}
chance of ever losing half        = {100 * ruin:.2f}%</div>
  <p>These figures come from adding up probabilities, not from simulation. They are possible because in this method only the number of wins matters. The simulator should land within a few tenths of a point
  of them, and for the ruin column it prints the exact figure beside its own. About {100 * below:.0f} in 100 traders with this genuine edge are down after {TRADES} trades.</p>
''' + table(['Risk per trade', 'Median final value', 'Finish below the start', 'Ever lose half'], rows, f'The same edge at five sizes, exact, from a start of {CAPITAL:,}.') + f'''
  <p>More risk raises the median only up to a point, then lowers it, while the chance of ruin never stops rising. The <a href="/tools/kelly-criterion-calculator.html">Kelly calculator</a> finds that point.</p>

  <h2>Python version</h2>
  <p>The same model with numpy. It will not reproduce the browser&rsquo;s random numbers, and it should agree with the exact figures above to within sampling error.</p>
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

  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Whether your edge is real.</strong> The simulator takes your win rate and averages as the truth. If they come from a tuned backtest, every path inherits the same optimism. Check that first with the <a href="/tools/deflated-sharpe-ratio-calculator.html">Deflated Sharpe Ratio</a> or the <a href="/tools/backtest-overfitting-calculator.html">overfitting calculator</a>.</li>
    <li><strong>What a market has not done yet.</strong> Resampling can only rearrange losses you have already had. A gap larger than any in your list never appears.</li>
    <li><strong>How trades overlap.</strong> Trades are taken one after another. Ten positions open at once in similar stocks are closer to one large trade.</li>
    <li><strong>How size changes the price.</strong> Costs stay constant whatever the position. The <a href="/tools/transaction-cost-calculator.html">cost calculator</a> models impact.</li>
    <li><strong>A change of regime.</strong> Every method assumes the future draws from the same distribution as the past.</li>
  </ul>

  <h2>How it is checked</h2>
  <p>The simulation is compared with exact answers found by listing every possible outcome: all 16,384 sequences of 14 wins and losses, all 279,936 samples of seven trades from six, every choice of blocks and all 720 orderings.
  Ruin, loss, mean result, mean drawdown and losing runs all have to agree within sampling error. A gain of 10% followed by a loss of 10% must turn 100 into 99 with a 10% drawdown. The
  <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/test_mc.js">tests</a>, the <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/mc_references.py">enumeration</a> and the
  <a href="https://github.com/certurk23/certurk23.github.io/blob/main/assets/mc-engine.js">simulator itself</a> are public.</p>
''' + refs('Efron, B. (1979). “Bootstrap Methods: Another Look at the Jackknife.” <em>Annals of Statistics</em> 7(1), 1–26.',
           'Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.',
           'Magdon-Ismail, M., Atiya, A. F., Pratap, A. and Abu-Mostafa, Y. S. (2004). “On the Maximum Drawdown of a Brownian Motion.” <em>Journal of Applied Probability</em> 41(1), 147–161.',
           'Wilson, E. B. (1927). “Probable Inference, the Law of Succession, and Statistical Inference.” <em>Journal of the American Statistical Association</em> 22(158), 209–212.')

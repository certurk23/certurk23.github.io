"""Five topic guides and their index. Each answers the questions a reader arrives
with, in the order they come up, and points to the tool, study or file that goes
further. Figures come from this site's own published results."""
import html

import catalog as K
from page_content_studies import _json
from tool_pages import table

esc = lambda s: html.escape(s, quote=True)
T = lambda s, text: f'<a href="/tools/{s}.html">{text}</a>'
Lk = lambda s, text: f'<a href="/learn/{s}.html">{text}</a>'


def pick(*urls):
    out = ''
    for u in urls:
        i = K.BY_URL[u]
        out += f'<li><a href="{u}">{esc(i["title"])}</a><span>{esc(i["summary"])}</span></li>'
    return f'<ul class="qm-related">{out}</ul>'


def risk():
    return f'''
  <p class="qm-lede">How much to risk on a trade, how long a bad run can last, and how to tell whether an account can survive it. This guide puts the questions in the order that matters and
  links each to a calculator that answers it with your own numbers.</p>
  <h2>Start with the edge, not the size</h2>
  <p>No position size turns a losing strategy into a winning one. So the first number is {T('trading-expectancy-calculator', 'expectancy')}: what the average trade makes after costs. A strategy that wins 45% of the time, makes 320 on a win, loses 200 on a loss and pays 10 in costs earns 24 per trade.
  With 80 trades on record, the plausible range still runs from &minus;33 to 81. Most trading records are too short to show an edge at all, and it is better to learn that before sizing up.</p>
  <h2>How much should I risk per trade?</h2>
''' + table(['If your question is', 'Use', 'What you get'], [
        ('How many shares can I buy for a fixed loss?', T('position-size-calculator', 'Position size'), 'Units, the loss at the stop, and the loss if the price gaps past it'),
        ('What is the chance of losing half?', T('risk-of-ruin-calculator', 'Risk of ruin'), 'An exact probability, and the largest risk that keeps it under 1%'),
        ('Which size grows fastest?', T('kelly-criterion-calculator', 'Kelly criterion'), 'The upper limit, and how uncertain it is given your number of trades'),
        ('What could the next 200 trades look like?', T('monte-carlo-trading-simulator', 'Monte Carlo simulator'), 'Thousands of paths with drawdowns and losing streaks'),
        ('How do I get back from a loss?', T('drawdown-recovery-calculator', 'Drawdown and recovery'), 'The gain and time needed, and every past fall in a series')], num=False) + f'''
  <p>A worked comparison shows why size dominates. Take an edge with 45% wins, 1.6 to 1 payoff and small costs. Risking 2% a trade, the chance of losing half the account within 200 trades is 0.3%. At 5% it is 18%, and at 10% it is 55%. The edge never changed.</p>
  <h2>How long can a losing streak last?</h2>
  <p>Longer than intuition says. With a 45% win rate, a run of at least eight losses somewhere in 100 trades happens about 30% of the time, and ten in a row about 10% of the time. ({Lk('monte-carlo-trading-drawdown-position-sizing', 'Our simulation study')} has the table for other win rates.) A streak is not a sign that a strategy broke, and planning for one in advance is what keeps people from abandoning a sound method at the worst moment. The {T('position-size-calculator', 'position size page')} prints the exact odds.</p>
  <h2>Three mistakes that undo good sizing</h2>
  <ul>
    <li><strong>Counting five related trades as five.</strong> Open positions in similar stocks fall together. The {T('correlation-matrix-calculator', 'correlation matrix')} shows how many independent bets you really hold.</li>
    <li><strong>Trusting the stop.</strong> Prices can open beyond it. Our position example turns a planned 1% loss into 1.9% with a gap of 5%.</li>
    <li><strong>Judging by the average path.</strong> The average of many simulated accounts is pulled up by a few lucky ones. The median is the one to plan with.</li>
  </ul>
  <h2>Tools and reading for this topic</h2>
''' + pick('/tools/monte-carlo-trading-simulator.html', '/tools/risk-of-ruin-calculator.html', '/tools/kelly-criterion-calculator.html', '/tools/trading-expectancy-calculator.html', '/tools/position-size-calculator.html', '/tools/drawdown-recovery-calculator.html', '/learn/monte-carlo-trading-drawdown-position-sizing.html', '/learn/moving-average-crossover-failure-rate.html')


def validation():
    return f'''
  <p class="qm-lede">A backtest is a claim. This guide covers the ways it can be wrong, the order in which to check them, and what our own experiments found when we tried the checks on data with a known answer.</p>
  <h2>Why do good backtests fail?</h2>
  <p>Four causes cover most cases, and they need different remedies.</p>
''' + table(['Cause', 'What it looks like', 'How to check'], [
        ('Selection', 'The best of many versions, reported alone', f'{T("backtest-overfitting-calculator", "Probability of overfitting")} if you kept every version, {T("deflated-sharpe-ratio-calculator", "Deflated Sharpe Ratio")} if you know only how many'),
        ('Too little data', 'A high Sharpe ratio over two years', f'{T("sharpe-ratio-confidence-calculator", "Sharpe confidence and track record length")}'),
        ('Missing costs', 'Fills at the closing price, no spread', f'{T("transaction-cost-calculator", "Transaction costs")} and {Lk("how-to-model-slippage-in-backtests", "how to model slippage")}'),
        ('A lucky stretch', 'A few months carry the whole result', f'{T("strategy-robustness-analyzer", "Robustness analyzer")}, and {T("monte-carlo-trading-simulator", "Monte Carlo simulation")} for the paths that could have been'),
        ('A world that changed', 'It was real, and it stopped', 'Test on a later period. No formula replaces that')], num=False) + f'''
  <h2>How many backtests are too many?</h2>
  <p>Fewer than people expect. In {Lk('dsr-trials-experiment', 'our simulation')}, the best of 100 strategies with no skill passed an ordinary significance test 99% of the time. Corrected for the search with the Deflated Sharpe Ratio, 0.1% passed. The correction has a price: with ten trials it recognised a genuine, modest edge only 19% of the time. A failed check means &ldquo;not shown&rdquo;, not &ldquo;worthless&rdquo;.</p>
  <h2>Is a long history enough?</h2>
  <p>No. We tested twelve textbook rules on US industries. The best one over 1970 to 1999 had thirty years of evidence behind it, and it was the worst of the twelve from 2000 to 2026. {Lk('technical-analysis-vs-random-entry', 'The study')} describes what happened. Selection was not the problem there. The market changed.</p>
  <h2>A checking order that wastes the least time</h2>
  <ol>
    <li><strong>Rule out bugs.</strong> Run the code on inputs with a known answer. {Lk('how-to-verify-a-quant-implementation', 'Eight checks')}, each with an error it caught here.</li>
    <li><strong>Rule out look-ahead.</strong> Change the prices after some day and confirm that no earlier decision moves.</li>
    <li><strong>Charge realistic costs,</strong> then double them.</li>
    <li><strong>Count every version you tried,</strong> including those you gave up on, and correct for the number.</li>
    <li><strong>Compare with something simple:</strong> the same exposure held all the time, or random entry with the same number of trades.</li>
    <li><strong>Keep a period you have not looked at.</strong> Use it once.</li>
  </ol>
  <h2>What is the difference between the Sharpe tools?</h2>
  <p>The {T('probabilistic-sharpe-ratio-calculator', 'Probabilistic Sharpe Ratio')} asks how likely it is that one track record beats a benchmark. The {T('deflated-sharpe-ratio-calculator', 'Deflated Sharpe Ratio')} raises the benchmark to what luck would give the best of several. The {T('sharpe-ratio-confidence-calculator', 'confidence calculator')} turns the question round and tells you how long a record you need. For background, read {Lk('what-is-probabilistic-sharpe-ratio', 'the explainer')} or the {'<a href="/paper-probabilistic-sharpe-ratio.html">longer note</a>'}.</p>
  <h2>Tools and reading for this topic</h2>
''' + pick('/tools/backtest-overfitting-calculator.html', '/tools/strategy-robustness-analyzer.html', '/tools/deflated-sharpe-ratio-calculator.html', '/learn/technical-analysis-vs-random-entry.html', '/learn/dsr-trials-experiment.html', '/learn/how-to-verify-a-quant-implementation.html', '/learn/deflated-sharpe-ratio.html', '/reports/psr-worked-example.html')


def portfolio():
    return f'''
  <p class="qm-lede">Choosing weights is easy to do badly with good software. This guide goes from understanding what you hold, through the common weighting methods, to testing a portfolio without fooling yourself.</p>
  <h2>What do I actually hold?</h2>
  <p>Money and risk are not the same thing. In the example of our {T('portfolio-risk-calculator', 'portfolio risk calculator')}, 60% in equities turns out to be more than 90% of the risk, because bonds move so much less. Two numbers describe most of the problem: the risk share of each holding, and how many independent bets the portfolio contains. Ten stocks with a correlation of 0.6 to each other act like 2.4. The {T('correlation-matrix-calculator', 'correlation matrix calculator')} computes that from returns and passes the matrix on.</p>
  <h2>Which weighting method should I use?</h2>
''' + table(['Method', 'Needs', 'Strength', 'Weakness'], [
        ('Equal weight', 'Nothing', 'No estimates, so nothing to get wrong', 'Ignores that assets differ in risk'),
        ('Inverse volatility', 'Volatilities', 'Stable, easy to explain', 'Ignores correlation'),
        ('Equal risk contribution', 'Volatilities and correlations', 'Every holding matters equally', 'Can lean heavily on low-risk assets'),
        ('Hierarchical risk parity', 'A full return history', 'Never inverts the matrix, so it stays stable', 'Ignores some information on purpose'),
        ('Minimum variance', 'A full covariance matrix', 'Lowest risk on paper', 'Delivers more risk than it promises'),
        ('Mean-variance', 'Return forecasts as well', 'Best possible if the forecasts are right', 'Very sensitive to forecasts, which are never right')], num=False) + f'''
  <p>The gap between promised and delivered risk is large. In {Lk('hrp-drift-anatomy', 'our simulation')}, minimum variance ran 13.6% more volatile than predicted, and 13.5 points of that came from fitting the same data it was judged on. {Lk('hrp-vs-mean-variance', 'HRP against mean-variance')} compares the two families, and the {'<a href="/reports/hrp-example.html">verification report</a>'} runs six allocators on one dataset.</p>
  <h2>How do I backtest a portfolio?</h2>
  <p>Decide the weights and the rebalancing rule first, then test them on data you did not use to choose them. The {T('portfolio-backtest-simulator', 'portfolio backtest simulator')} takes your own returns or prices, charges for trading and shows the same portfolio left alone beside it. If today&rsquo;s holdings were chosen because they did well, the past will look excellent and mean nothing.</p>
  <h2>Does rebalancing pay?</h2>
  <p>Its reliable effect is on risk, not return. Left alone, a portfolio drifts towards whatever rose most, and a 60% equity share can become 80% without a decision. Whether rebalancing also adds return depends on the period. It costs money each time, so yearly or threshold rules usually suffice.</p>
  <h2>How should I read the result?</h2>
  <ul>
    <li>{T('cagr-calculator', 'CAGR')} for growth, never the average of yearly returns.</li>
    <li>{T('rolling-returns-calculator', 'Rolling returns')} to see every start date instead of one.</li>
    <li>{T('sortino-ratio-calculator', 'Sortino')} beside Sharpe if gains and losses are lopsided.</li>
    <li>{T('drawdown-recovery-calculator', 'Drawdowns')} for what it would have felt like.</li>
  </ul>
  <h2>Tools and reading for this topic</h2>
''' + pick('/tools/portfolio-backtest-simulator.html', '/tools/correlation-matrix-calculator.html', '/tools/portfolio-risk-calculator.html', '/paper-hierarchical-risk-parity.html', '/learn/hrp-vs-mean-variance.html', '/learn/hrp-drift-anatomy.html', '/reports/hrp-example.html')


def trading():
    R = _json('trading-rules', 'outputs', 'random.json')['rules']
    return f'''
  <p class="qm-lede">Quantitative trading means writing a rule down precisely enough to test it, and accepting the answer. This guide follows a strategy from idea to execution, with the evidence we have collected at each step.</p>
  <h2>Do simple trading rules work?</h2>
  <p>We tested twelve of the best known on 49 US industries, free of survivorship bias, from 2000 to October 2026. None timed the market better than random entry once the number of attempts was taken into account.</p>
''' + table(['Rule', 'Timing gain a year, after costs', 'Studied in'], [
        (k, f'{100 * R[k]["net"]:+.1f}%'.replace('-', '&minus;'), Lk(u, n)) for k, u, n in [
            ('RSI(14) reversal', 'does-rsi-still-work', 'Does RSI still work?'), ('RSI(2) reversal', 'does-rsi-still-work', 'Does RSI still work?'), ('SMA 50/200', 'moving-average-crossover-failure-rate', 'How often do crossovers fail?'),
            ('SMA 10/50', 'moving-average-crossover-failure-rate', 'How often do crossovers fail?'), ('MACD(12,26,9)', 'technical-analysis-vs-random-entry', 'Technical analysis against random entry'), ('Price over EMA 20', 'technical-analysis-vs-random-entry', 'Technical analysis against random entry')]], num=False) + f'''
  <p>Timing gain compares a rule with holding the same average exposure all the time. None of these six figures is a recommendation, and the differences between them are mostly noise.</p>
  <h2>From idea to test</h2>
  <ol>
    <li><strong>State the rule</strong> so that two people would trade it identically, including when the signal is known and when the order goes out.</li>
    <li><strong>Choose the data</strong> before the settings. Lists of today&rsquo;s stocks leave out the failures.</li>
    <li><strong>Write down what would count as success.</strong> We do this in public: see the {f'<a href="{K.GITHUB}/trading-rules/PROTOCOL.md">protocol</a>'} for the studies above.</li>
    <li><strong>Test against the same exposure,</strong> not against zero. In a rising market, being invested is most of the return.</li>
    <li><strong>Simulate the account,</strong> not only the average: the {T('monte-carlo-trading-simulator', 'Monte Carlo simulator')} shows the spread of outcomes the same rule could produce.</li>
  </ol>
  <h2>How much do costs matter?</h2>
  <p>As much as the signal, for anything that trades often. The RSI(2) rule earned {100 * R["RSI(2) reversal"]["gross"]:.1f}% a year from timing before costs and {100 * R["RSI(2) reversal"]["net"]:.1f}% after 5 basis points a trade, because it turned its position over {R["RSI(2) reversal"]["turnover"]:.0f} times a year. Costs have four parts: spread, fees, market impact and delay. {Lk('how-to-model-slippage-in-backtests', 'The explainer')} separates them, the {T('transaction-cost-calculator', 'cost calculator')} applies them to your strategy, and the {'<a href="/paper-slippage-latency-modeling.html">longer note</a>'} derives the model.</p>
  <h2>What moves prices while I trade?</h2>
  <p>Market microstructure studies exactly that. The {'<a href="/paper-bid-ask-spread-dynamics.html">note on spreads</a>'} explains what the quoted, effective and realized spread each leave out. {Lk('what-is-vpin', 'VPIN')} estimates how one-sided trading is, and {Lk('vpin-classifier-noise-floor', 'our experiment')} shows that its level depends on the method used to classify trades.</p>
  <h2>Tools and reading for this topic</h2>
''' + pick('/learn/technical-analysis-vs-random-entry.html', '/learn/does-rsi-still-work.html', '/learn/moving-average-crossover-failure-rate.html', '/tools/monte-carlo-trading-simulator.html', '/tools/transaction-cost-calculator.html', '/learn/how-to-model-slippage-in-backtests.html', '/paper-vpin-order-flow-toxicity.html', '/reproducibility.html')


def breadth():
    return f'''
  <p class="qm-lede">Market breadth asks how many stocks take part in a move. Technical signals ask whether a stock has the features of a trend. We publish both every day for 180 US stocks, and we have tested what they are worth.</p>
  <h2>What is the best market breadth indicator?</h2>
  <p>There is no single best one, because each answers a slightly different question.</p>
''' + table(['Indicator', 'Question it answers', 'Speed', 'Weak point'], [
        ('Advance/decline line', 'Did more stocks rise than fall today?', 'Daily', 'Counts a 0.1% move like a 10% move'),
        ('Percent above 200-day average', 'How many stocks are in a long-term uptrend?', 'Slow', 'Turns late'),
        ('New highs minus new lows', 'Are leaders still leading?', 'Medium', 'Quiet for long stretches'),
        ('<a href="/indices/signal-breadth.html">Signal Breadth</a> (ours)', 'How many stocks pass 22 of 30 technical checks?', 'Days to weeks', 'Our own list, history from August 2026')], num=False) + f'''
  <p>{Lk('what-is-market-breadth', 'The explainer')} defines each and shows how they can disagree on the same day.</p>
  <h2>Does breadth predict the market?</h2>
  <p>Ours has not been shown to. We announced a test in September 2026 and ran it on the first 85 readings. There was no link with the next day&rsquo;s S&amp;P 500 return. Over five days the relationship was negative, and it did not survive correction. {Lk('does-signal-breadth-predict-returns', 'The full study')} includes an error we found in our own data along the way: 22 readings had used the wrong day&rsquo;s prices.</p>
  <h2>Do more indicators make a better signal?</h2>
  <p>Less than it seems. Our score adds up 30 checks, and {Lk('signal-anatomy-30-checks', 'taking it apart')} on 17,184 stock-days showed that they behave like about nine independent ones. Two are the same test under different names. When indicators are all calculated from the same closing prices, agreement between them is partly agreement with themselves. {Lk('what-is-signal-confluence', 'Signal confluence')} explains the idea and its limits.</p>
  <h2>What can I use every day?</h2>
  <ul>
    <li><a href="/quantum-signals.html">Daily signals</a>: every stock that passes the threshold after the US close, with filters and a download.</li>
    <li><a href="/indices/sector-confluence.html">Sector Confluence</a>: which groups are strongest, and whether that is rising or fading.</li>
{'    <li><a href="/weekly/">The weekly report</a>: what changed over the week, in context.</li>' + chr(10) if K.of('weekly') else ''}    <li><a href="/datasets.html">Datasets</a>: the full history as CSV and JSON, with every known error marked.</li>
  </ul>
  <p>They describe recent price behaviour. None of them has a verified trading record, and we do not claim one.</p>
  <h2>Data and reading for this topic</h2>
''' + pick('/indices/signal-breadth.html', '/quantum-signals.html', '/learn/does-signal-breadth-predict-returns.html', '/learn/signal-anatomy-30-checks.html', '/learn/what-is-market-breadth.html', '/learn/technical-analysis-vs-random-entry.html')


PAGES = [
    ('trading-risk-management', 'Trading risk management', 'Trading Risk Management: Position Size, Ruin and Streaks', 'How much to risk per trade, the odds of losing half, how long losing streaks last, and which free calculator answers each question with your own numbers.', risk),
    ('backtesting-strategy-validation', 'Backtesting and strategy validation', 'Backtesting and Strategy Validation: A Checking Order', 'Why good backtests fail, how many tests are too many, and a practical order for checking a trading strategy, with calculators and our own experiments.', validation),
    ('portfolio-optimization', 'Portfolio optimization', 'Portfolio Optimization: Weights, Risk and Backtests', 'Six weighting methods compared, what correlation does to diversification, whether rebalancing pays, and tools to test a portfolio on your own data.', portfolio),
    ('quantitative-trading', 'Quantitative trading', 'Quantitative Trading: From Rule to Evidence', 'From a written rule to an honest test: results for RSI, MACD and moving averages since 2000, what costs do to them, and how to run the test yourself.', trading),
    ('market-breadth-signals', 'Market breadth and technical signals', 'Market Breadth Indicators and Technical Signals', 'Market breadth indicators compared, whether breadth predicts returns, and daily US stock signals with open data and a public test of what they are worth.', breadth),
]


def index():
    items = ''.join(f'<li><a href="/topics/{s}.html">{h}</a><span>{K.BY_URL[f"/topics/{s}.html"]["summary"]}</span></li>' for s, h, *_ in PAGES)
    return f'''
  <p class="qm-lede">Five guides, one for each question that brings people here. Each starts with the answer, shows what our own tests found, and links to the calculator, study or dataset that goes further.</p>
  <ul class="qm-related">{items}</ul>
  <h2>How to use them</h2>
  <p>If you have a strategy and want to know how much to risk, start with <a href="/topics/trading-risk-management.html">risk management</a>. If you have a backtest and doubt it, start with <a href="/topics/backtesting-strategy-validation.html">validation</a>. If you are looking for evidence on a particular method, the <a href="/papers.html">research library</a> lists everything by kind and topic, and the <a href="/tools/">calculators</a> are grouped by the question they answer.</p>
'''

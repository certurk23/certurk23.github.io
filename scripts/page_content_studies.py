"""The two pages built from this site's own data. Every figure is read from the
committed outputs of the research package, so text and results cannot drift."""
import csv
import html
import json
import os

import catalog as K
import charts
from catalog import GITHUB
from tool_pages import refs, table

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'quantmedia-research')


def _json(*p):
    with open(os.path.join(RES, *p), encoding='utf-8') as f:
        return json.load(f)


def _csv(*p):
    with open(os.path.join(RES, *p), encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def m(v, d=2):
    return f'{v:.{d}f}'.replace('-', '&minus;')


def ci(t):
    return f'{m(t["ci_low"])} to {m(t["ci_high"])}'


def study_body():
    S = _json('breadth-predictive-test', 'outputs', 'summary.json')
    P = _csv('breadth-predictive-test', 'outputs', 'pairs.csv')
    A, L, X, D = S['preregistered'], S['all_observations'], S['exploratory'], S['sample']['status_counts']
    n1, n5, keep, N = A['next_session'], A['five_sessions'], A['persistence'], X['null_calibration']
    N1, N5, E, H = N['next_session'], N['five_sessions'], X['measurement_error'], X['holm_adjusted_p']
    wrong = D['prior_bar'] + D['partial'] + D['intraday']
    holm5 = min(1, 2 * N5['two_sided_p'])
    reg = [r for r in P if r['in_first_85'] == '1' and r['five_session_return_pct']]
    fig_ci = charts.figure(
        'Rank correlation between breadth and what the S&P 500 did next',
        'Point: Spearman correlation. Line: 95% block-bootstrap interval. The first two rows are the registered test.',
        charts.both(lambda **kw: charts.intervals([
            ('Next session, registered', n1['ci_low'], n1['spearman'], n1['ci_high'], 'l1'),
            ('Five sessions, registered', n5['ci_low'], n5['spearman'], n5['ci_high'], 'l1'),
            *[(f'{lab}, {what}', t['ci_low'], t['spearman'], t['ci_high'], 'l2')
              for what, src in (('all observations', L), ('correct dates only', X['verified_only']), ('recomputed series', X['recomputed_series']))
              for lab, t in (('Next', src['next_session']), ('Five', src['five_sessions']))]],
            -0.8, 0.4, 'Spearman correlation', 'Eight correlation estimates with intervals. All next-session intervals include zero; all five-session intervals lie below zero.', **kw), dict(W=360, L=0, RH=44)),
        '<span><i></i>Registered in September</span><span><i class="s2"></i>Exploratory, added afterwards</span>')
    fig_sc = charts.figure(
        'Breadth and the following five sessions',
        f'Each point is one of the first 85 published readings. They overlap: neighbouring points share up to four of their five days.',
        charts.both(lambda **kw: charts.scatter([(float(r['published_pct']), float(r['five_session_return_pct']), f"{r['market_date']}: breadth {r['published_pct']}%, next five sessions {float(r['five_session_return_pct']):+.1f}%") for r in reg],
                       'Signal Breadth on day t', 'S&P 500 return over the next five sessions', 'Scatter plot. Readings below 15% were mostly followed by gains; readings above 40% were followed by gains and losses, including the largest losses.', **kw), dict(W=360, H=330)))
    ex = [(name, str(a['n']), m(a['spearman']), ci(a), str(b['n']), m(b['spearman']), ci(b)) for name, a, b in [
        ('All observations to 30 December', L['next_session'], L['five_sessions']),
        ('Only readings with the right date', X['verified_only']['next_session'], X['verified_only']['five_sessions']),
        ('Fully recomputed series', X['recomputed_series']['next_session'], X['recomputed_series']['five_sessions']),
        ('Without the five largest moves', X['without_extremes']['next_session'], X['without_extremes']['five_sessions']),
        ('Bootstrap blocks of 10', X['block_length']['next_session']['10'], X['block_length']['five_sessions']['10']),
        ('Bootstrap blocks of 20', X['block_length']['next_session']['20'], X['block_length']['five_sessions']['20'])]]
    non = X['non_overlapping_five_session']
    back = X['past_returns']
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>Not for the next day. For the next five days the answer is &ldquo;something is there, and it is not established&rdquo;. Over the registered 85 observations,
    Signal Breadth had a rank correlation of {m(n1['spearman'])} with the next session&rsquo;s S&amp;P 500 return, with an interval of {ci(n1)} that includes zero. With the following
    five sessions the correlation was {m(n5['spearman'])}, interval {ci(n5)}. That excludes zero, and it is negative: high breadth was followed by weaker
    returns. We do not treat it as a finding. The registered interval turns out to be too narrow for a series this persistent, and after allowing for that and for
    testing two horizons, the p-value is about {holm5:.2f}.</p></div>

  <h2>The question, and why the answer was fixed in advance</h2>
  <p><a href="/indices/signal-breadth.html">Signal Breadth</a> is the share of 180 US stocks that pass at least 22 of 30 technical checks after each close. The obvious question is whether
  it says anything about the market&rsquo;s next move. It is also the kind of question where anyone can find a &ldquo;yes&rdquo; by trying enough versions.</p>
  <p>So on 15 September 2026, with twenty observations in hand, we <a href="/learn/signal-breadth-twenty-days.html">published the test we would run</a> and promised to report it whatever it showed.
  The hypothesis was simply that breadth is related to later returns; no direction was named. The series reached the required 85 observations on 17 December 2026.</p>
''' + table(['Fixed in September 2026', 'What was done'], [
        ('Wait for 85 observations', 'Sample is the first 85 published readings, 17 August to 17 December 2026'),
        ('Spearman correlation of breadth on day t with the S&amp;P 500 close-to-close return on day t + 1', 'As registered'),
        ('The same for the five-day forward return', 'As registered'),
        ('Block bootstrap interval, block length 5', '10,000 moving-block resamples of the pairs, 95% percentile interval'),
        ('Share of day-t BUY names still on the list at t + 5', 'As registered'),
        ('No thresholds, no regimes, no other outcomes', 'None in the registered part. Everything else is labelled exploratory')], num=False) + f'''
  <p>Four details were not specified in September: how days are counted, the type of block bootstrap, the number of resamples and the interval type. They were written into the
  code before any result was computed, and are listed at the top of <code>analysis.py</code>.</p>

  <h2>Registered results</h2>
''' + table(['Horizon', 'Observations', 'Spearman', '95% interval', 'Includes zero?'], [
        ('Next session', n1['n'], m(n1['spearman']), ci(n1), 'Yes'), ('Next five sessions', n5['n'], m(n5['spearman']), ci(n5), 'No')],
        'The registered test: first 85 observations, exactly as they were published at the time.') + fig_ci + f'''
  <p><strong>Next session: nothing detectable.</strong> A sample of 85 could have found a true correlation of about {X['power']['detectable_correlation_80pct_power_n85']:.1f} four times out of five. It could easily miss a smaller one, so this rules out a
  strong relationship, not every relationship.</p>
  <p><strong>Five sessions: negative, and stronger than we expected to see.</strong> The sign is worth noticing. If breadth measured healthy participation that keeps a rally going, it would be positive.</p>
''' + fig_sc + f'''
  <p><strong>Persistence.</strong> On average {keep['mean_kept_pct']:.0f}% of the names on the BUY list were still on it five sessions later, ranging from {keep['min_kept_pct']:.0f}% to {keep['max_kept_pct']:.0f}%. If the list were redrawn
  at random, about {keep['mean_breadth_on_day_t5_pct']:.0f}% would be, so names stay {keep['ratio_to_breadth']:.1f} times as often as chance. That is what slow-moving averages produce, and it says nothing about returns.</p>

  <h2>Why the five-session result is not a finding yet</h2>
  <p>This part was not registered. It exists because an interval that excludes zero deserves more suspicion, not less.</p>
  <h3>The registered interval is too narrow</h3>
  <p>Breadth is very persistent (its correlation with its own previous value is {X['power']['breadth_lag1_autocorrelation']:.2f}) and it reacts to the market&rsquo;s own recent moves. In short samples that combination pushes correlations with
  future returns below zero even when returns are unpredictable, a bias described by Stambaugh (1999), and blocks of five may be too short to reflect the persistence.</p>
  <p>We measured how much this matters. We simulated {N['worlds']:,} markets whose returns are drawn at random, so nothing predicts them, together with a breadth-like series having the same persistence and the same reaction to daily moves.
  Then we ran the registered test on each.</p>
''' + table(['In a market with nothing to find', 'Next session', 'Five sessions'], [
        ('Average correlation', m(N1['mean_spearman']), m(N5['mean_spearman'])),
        ('Middle 95% of correlations', f"{m(N1['p2_5'])} to {m(N1['p97_5'])}", f"{m(N5['p2_5'])} to {m(N5['p97_5'])}"),
        ('How often the registered interval excludes zero', f"{N1['registered_interval_excludes_zero_pct']:.1f}%", f"{N5['registered_interval_excludes_zero_pct']:.1f}%"),
        ('What we observed', m(n1['spearman']), m(n5['spearman'])),
        ('Two-sided p-value against this benchmark', m(N1['two_sided_p']), f"{N5['two_sided_p']:.3f}")], f"{N['worlds']:,} simulated markets, 85 observations each.") + f'''
  <p>The five-session interval should give a false alarm 5% of the time. It gives one {N5['registered_interval_excludes_zero_pct']:.0f}% of the time. Our September protocol chose a test that is too easy to pass at this horizon, and that is our mistake to report.
  Judged against the simulation, {m(n5['spearman'])} is unusual, but not extreme.</p>
  <h3>Two horizons were tested</h3>
  <p>Looking twice doubles the chance of a lucky hit. With the Holm correction the five-session p-value goes from {N5['two_sided_p']:.3f} to {holm5:.2f}. A separate check that shifts one series against the other, keeping the
  persistence of both, gives {X['shift_test_p']['five_sessions']:.3f}, or {H['five_sessions']:.2f} corrected. Neither clears 0.05.</p>
  <h3>It is one autumn</h3>
  <p>The 85 five-day windows overlap, so they hold only about {min(non['n_per_offset'])} separate ones. The period includes two sharp sell-offs with quick rebounds, in November and December. A few episodes like that are enough to make &ldquo;low breadth, then a bounce&rdquo; look like a rule.
  Taking every fifth reading gives correlations from {m(min(non['spearman_by_offset']))} to {m(max(non['spearman_by_offset']))} depending on the starting day: always negative, on {min(non['n_per_offset'])} or {max(non['n_per_offset'])} points each.</p>

  <h2>What we found in our own data on the way</h2>
  <div class="q-fix"><p><b>{wrong} of the {S['sample']['published']} readings published between 17 August and 30 December 2026 were scored on the wrong prices.</b></p>
  <p>{D['prior_bar']} carried the previous session&rsquo;s prices under a new date. {D['partial']} mixed two sessions. {D['intraday']} was taken while the market was open. Two sessions, 1 and 14 December, were never published.</p></div>
  <p>Two faults caused this. When the data provider had opened a row for the new day but not filled it, the pipeline quietly fell back to the last complete price for each stock and still stamped the new date. And when GitHub started the nightly
  job up to 19 hours late, the scan ran during the next trading day. Both are fixed: a stock now counts only if its latest price belongs to the session being stamped, and a scan with too few such stocks is not published.</p>
  <p>We found the errors by comparing each stock&rsquo;s published daily change with its true daily changes, which shows which day&rsquo;s price was used, and by re-running the unmodified scorer on the right prices. For the {D['verified']} correctly dated readings the re-run
  gives exactly the published count on {E['verified_exact_matches']} days and is within {E['verified_max_abs_difference_names']} stocks on the rest, so the method can be trusted to spot the others. The <a href="/indices/signal-breadth.html#audit">full audit</a> lists every session.</p>
  <p>The registered test uses the readings as published, errors included, because that was the promise. The errors do not create look-ahead: a reading stamped a day late uses older prices, never newer ones.</p>

  <h2>Exploratory checks</h2>
''' + table(['Version', 'n', 'Next session', 'Interval', 'n', 'Five sessions', 'Interval'], ex, 'None of these was registered. They show whether the registered numbers hinge on one choice.') + f'''
  <p>The pattern does not depend on the wrong dates, on the biggest moves or on the block length. That makes a coding accident unlikely. It does not make the relationship real, since every row uses the same four months.</p>
  <p>Breadth does line up with the past, as it should. The recomputed series has a correlation of {m(back['previous_five_sessions']['spearman'])} with the <em>previous</em> five sessions ({ci(back['previous_five_sessions'])}) and {m(back['previous_twenty_sessions']['spearman'])} with the previous twenty ({ci(back['previous_twenty_sessions'])}).
  It is mostly a summary of where prices have already been.</p>

  <h2>The next test, registered now</h2>
  <p>A pattern found in one sample has to be checked in another. This is fixed as of 1 January 2027:</p>
  <ul>
    <li><strong>Hypothesis.</strong> Signal Breadth is negatively related to the S&amp;P 500 return over the following five sessions.</li>
    <li><strong>Sample.</strong> The first 85 sessions from 4 January 2027 whose reading is marked as scored on the right session. No observation used here is reused.</li>
    <li><strong>Statistic.</strong> One Spearman correlation at one horizon, five sessions.</li>
    <li><strong>Decision.</strong> The hypothesis is supported only if the correlation is {m(N5['p5'])} or lower, the 5% point of the simulated market above. That threshold is already fixed and will not be recalculated.</li>
    <li><strong>Reporting.</strong> The result will be published on this site either way, in the second quarter of 2027.</li>
  </ul>

  <h2>Limitations</h2>
  <ul>
    <li><strong>Four months, one market.</strong> Nothing here describes other periods, indices or universes.</li>
    <li><strong>The stock list is ours.</strong> It is a fixed set of 180 liquid names, chosen by hand and not an index. It leaves out companies that had already failed.</li>
    <li><strong>The simulated benchmark is a model.</strong> It treats breadth as a simple persistent series and returns as independent draws. Real returns have changing volatility, which would widen the benchmark further.</li>
    <li><strong>This is not a trading result.</strong> No costs, fills or positions were modelled. Readings appear hours after the close, so the close-to-close return used here could not have been earned.</li>
    <li><strong>Not peer reviewed.</strong></li>
  </ul>

  <h2>Reproduce it</h2>
  <div class="qm-formula">git clone https://github.com/certurk23/certurk23.github.io.git
cd certurk23.github.io
pip install -r quantmedia-research/requirements-verified.txt
python quantmedia-research/breadth-predictive-test/analysis.py
python quantmedia-research/tests/test_breadth_predictive.py    # expected: 7 passed</div>
  <p>The analysis runs offline from three committed files and takes about half a minute. <code>build_inputs.py</code> shows how those files were derived from the site&rsquo;s own version history and from Yahoo Finance prices; it needs a network connection.</p>
  <p>Files: <a href="{GITHUB}/breadth-predictive-test">code, inputs and outputs on GitHub</a> &middot; <a href="/quantmedia-research/breadth-predictive-test/outputs/pairs.csv" download>all observation pairs (CSV)</a> &middot;
  <a href="/quantmedia-research/breadth-predictive-test/outputs/summary.json" download>every result (JSON)</a> &middot; <a href="/data/breadth_history.csv" download>breadth history with audit (CSV)</a></p>
''' + refs(
        'Boudoukh, J., Richardson, M. and Whitelaw, R. F. (2008). “The Myth of Long-Horizon Predictability.” <em>Review of Financial Studies</em> 21(4), 1577–1605.',
        'Holm, S. (1979). “A Simple Sequentially Rejective Multiple Test Procedure.” <em>Scandinavian Journal of Statistics</em> 6(2), 65–70.',
        'Künsch, H. R. (1989). “The Jackknife and the Bootstrap for General Stationary Observations.” <em>Annals of Statistics</em> 17(3), 1217–1241.',
        'Stambaugh, R. F. (1999). “Predictive Regressions.” <em>Journal of Financial Economics</em> 54(3), 375–421.')


def anatomy_body():
    S, R = _json('signal-anatomy', 'outputs', 'summary.json'), _csv('signal-anatomy', 'outputs', 'check_rates.csv')
    rate = {r['description']: float(r['passes_pct']) for r in R}
    rows = [(r['check'], r['family'], html.escape(r['description']), r['passes_pct'] + '%', r['passes_when_buy_pct'] + '%', r['passes_when_not_buy_pct'] + '%') for r in R]
    gap = sorted(R, key=lambda r: float(r['passes_when_buy_pct']) - float(r['passes_when_not_buy_pct']), reverse=True)
    tbl = ('<div class="q-scroll"><table class="q-table" data-sortable><caption>Share of stock-days on which each check passed, overall and split by the final decision.</caption><thead><tr>'
           + ''.join(f'<th{c}><button class="q-sort" type="button">{h}</button></th>' for h, c in (('#', ' class="n"'), ('Family', ''), ('Check', ''), ('Passes', ' class="n"'), ('When BUY', ' class="n"'), ('When not', ' class="n"')))
           + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td class="n">{c}</td>' if i in (0, 3, 4, 5) else f'<td>{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows) + '</tbody></table></div>')
    return f'''
  <div class="qm-answer"><span class="qm-answer-label">Short answer</span>
    <p>Our daily scan counts how many of 30 technical checks a stock passes, and 22 makes a BUY. Measured over {S['stock_days']:,} stock-days, those 30 checks carry about as much
    independent information as {K.words(round(S['effective_number_of_checks']))} unrelated ones would. Two of them are the same test written twice, and one never failed. &ldquo;22 of 30&rdquo; is a real rule, but it is much weaker evidence
    than 22 separate confirmations.</p></div>

  <h2>Why look inside the score</h2>
  <p>A score out of 30 sounds like 30 opinions. It is only that if the opinions are formed separately, and technical indicators are not: nearly all of them are arithmetic on the same closing prices. We had <a href="/learn/what-is-signal-confluence.html">said so in words</a>. This note measures it.</p>
  <p>The production code returns only a total. We wrote out each check on its own and confirmed that the 30 answers add up to the production score on every one of the {S['stock_days']:,} stock-days, from 17 August to 31 December 2026. So the table below describes the scan that is actually running.</p>

  <h2>The 30 checks</h2>
{tbl}
  <h2>What stands out</h2>
  <h3>One test is counted twice</h3>
  <p>Check 8 asks whether the 12-day exponential average is above the 26-day one. Check 9 asks whether MACD is above zero. MACD <em>is</em> the 12-day average minus the 26-day average, so the two questions are identical and pass together on every stock-day ({rate['12-day EMA above 26-day EMA']:.1f}% each).
  A stock in that position gets two points for one fact.</p>
  <h3>One point is free</h3>
  <p>Check 30 asks whether a stock&rsquo;s average daily range is above 0.5% of its price. In this universe it always is: it passed {rate['ATR(14) above 0.5% of price']:.0f}% of the time. Three more checks pass on over nine stock-days in ten. They separate almost nobody.</p>
  <h3>Two points are nearly unreachable</h3>
  <p>The two &ldquo;recovery&rdquo; checks, RSI crossing up through 40 and a bounce off the lower Bollinger band, pass on under 5% of stock-days, and almost never for a stock that ends up a BUY. That is why scores of 29 or 30 do not occur.</p>
  <h3>The rest mostly ask one question</h3>
  <p>If the checks were unrelated, their effective number would be 30. It is {S['effective_number_of_checks']}. A single common pattern, price being above its recent averages, accounts for {S['variance_in_first_component_pct']:.0f}% of all the variation. The checks that best separate BUY from the rest are all versions of it:
  &ldquo;{html.escape(gap[0]['description'].lower())}&rdquo;, &ldquo;{html.escape(gap[1]['description'].lower())}&rdquo; and &ldquo;{html.escape(gap[2]['description'].lower())}&rdquo;.</p>

  <h2>What this means for a BUY</h2>
  <ul>
    <li><strong>A BUY means &ldquo;in a broad short-term uptrend&rdquo;.</strong> That is a fair description of the state of a stock. It is not 22 reasons to own it.</li>
    <li><strong>Small differences in score mean little.</strong> A move from 22 to 24 may be one fact counted twice.</li>
    <li><strong>{S['buy_share_pct']:.0f}% of stock-days were a BUY,</strong> so the label is not rare. <a href="/indices/signal-breadth.html">Signal Breadth</a> tracks how that share moves.</li>
  </ul>

  <h2>We have not changed the scan</h2>
  <p>Removing the duplicate or the free point would shift every score and break the comparison with the published history. It would also be a new method that needs its own version number and its own record. The engine stays at version 2.0 with this note attached. If it is revised, the change will be announced and the old series kept.</p>

  <h2>Limitations</h2>
  <ul>
    <li>Pass rates belong to this list of 180 liquid US stocks over {S['sessions']} sessions. A calmer or wilder period would change them.</li>
    <li>&ldquo;Effective number of checks&rdquo; is the participation ratio of the correlation matrix. Other definitions give other numbers, but none would be near 30. The check that never failed has no correlation and is left out of the calculation.</li>
    <li>This measures redundancy, not usefulness. Whether the score relates to later returns is a separate question. For the index built from it, see <a href="/learn/does-signal-breadth-predict-returns.html">the pre-registered study</a>.</li>
  </ul>

  <h2>Reproduce it</h2>
  <div class="qm-formula">pip install -r requirements.txt
python quantmedia-research/signal-anatomy/anatomy.py</div>
  <p>The script downloads prices, so later price adjustments can move a figure in the last digit. It stops with an error if any stock-day disagrees with the production score.
  Files: <a href="{GITHUB}/signal-anatomy">code and output on GitHub</a> &middot; <a href="/quantmedia-research/signal-anatomy/outputs/check_rates.csv" download>pass rates (CSV)</a></p>
'''

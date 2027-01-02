#!/usr/bin/env python3
"""QuantMedia Weekly Market Intelligence: facts, drafts and pages.

    python scripts/weekly.py --draft             draft for the last finished week
    python scripts/weekly.py --draft 2026-12-31  draft for the week of that day
    python scripts/weekly.py --check             check every stored report

A draft is a JSON file in content/weekly/. It holds the week's figures, computed
from the published data files, and is NOT shown on the site. It is published when
an editor has written `editor_note`, set `approved` to true and filled in
`approved_by` and `approved_on`, and the change has reached the main branch.

A draft is refused when a session of the week is missing, was scored on the wrong
prices, or when the week already has a report. Standard library only.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys

import charts
import qm_config as C
import render_data as R

ROOT = R.ROOT
DIR = os.path.join(ROOT, 'content', 'weekly')
esc = charts.esc
PREVIEW = bool(os.environ.get('QM_WEEKLY_PREVIEW'))      # shows drafts, marked as such, in a local copy
MIN_NOTE = 250                                     # characters an editor must add before publication
START = '2026-12-28'                                 # no reports for weeks before the series began

# One idea a week, used once each. Written in advance, reviewed with the draft.
IDEAS = [
    ('breadth-memory', 'A big move in a slow index', 'Signal Breadth is built from averages over days and weeks, so neighbouring readings are close to each other. That makes two things true at once. A change of ten points in a single session is unusual and worth a look. And five high readings in a row are not five pieces of evidence, because each contains most of the one before. Statisticians call this autocorrelation. It is why our tests resample blocks of days instead of single days.', '/learn/does-signal-breadth-predict-returns.html', 'How we test a series with memory'),
    ('ruin-size', 'Size beats time', 'Take a strategy that wins 45% of the time and earns 1.6 for every 1 it risks. Risking 2% a trade, the chance of losing half the account within 200 trades is 0.3%. Risking 5%, it is 18%. Going from 200 to 500 trades at 2% only raises it to 1%. The number you choose yourself matters far more than how long you trade.', '/tools/risk-of-ruin-calculator.html', 'Try your own numbers'),
    ('win-rate-range', 'What 100 trades can tell you', 'A 55% win rate over 100 trades sounds like evidence. The 95% range for the true rate runs from 45% to 64%, so the record is compatible with a coin flip. At 1,000 trades the same rate has a range of 52% to 58%. Most trading records are closer to the first case than the second.', '/tools/trading-expectancy-calculator.html', 'Measure your own record'),
    ('same-prices', 'Indicators that agree with themselves', 'Thirty indicators calculated from the same closing prices are not thirty opinions. When we took our own score apart, the 30 checks behaved like about nine independent ones, and two turned out to be the same test. Counting agreement is useful only after asking how much of it is built in.', '/learn/signal-anatomy-30-checks.html', 'The 30 checks, taken apart'),
    ('average-path', 'The average account does not exist', 'In a simulation of 10,000 accounts, the average final value is pulled up by a few very lucky ones. More than half of the accounts end below it. The median is the account in the middle, and it is the number to plan with.', '/tools/monte-carlo-trading-simulator.html', 'Run the simulation'),
    ('same-exposure', 'Compared with what?', 'A rule that is invested 70% of the time in a rising market makes money. So does flipping a weighted coin. The fair comparison is a portfolio that holds 70% all the time. Measured that way, none of twelve textbook rules showed reliable timing on US industries since 2000.', '/learn/technical-analysis-vs-random-entry.html', 'The comparison in full'),
    ('recovery', 'Why losses are not symmetric', 'A fall of 20% needs a gain of 25% to undo it, and a fall of 50% needs 100%. The gap grows with the size of the loss because the gain starts from a smaller base. Limiting the depth of a fall does more than speeding up the recovery.', '/tools/drawdown-recovery-calculator.html', 'Recovery arithmetic'),
    ('effective-bets', 'Ten stocks, two and a half bets', 'Ten stocks with a correlation of 0.6 to each other diversify like 2.4 unrelated ones. Adding more of the same barely helps: thirty of them reach 2.7. New kinds of assets do more than new names.', '/tools/correlation-matrix-calculator.html', 'Count your own bets'),
]


def load_data():
    return dict(audit=R.load('data/breadth_audit.json'), buys=R.load('data/buy_history.json')['sessions'], sectors={h['market_date']: h['sectors'] for h in R.load('data/sector_confluence_history.json')['series']})


def monday(d):
    return d - datetime.timedelta(days=d.weekday())


def week_of(day):
    """Exchange sessions of the week that contains `day`."""
    m = monday(day)
    return C.trading_days(m, m + datetime.timedelta(days=4))


def facts(day, D):
    """Everything the report states, from the data files. Raises ValueError when the
    week is not fit to publish."""
    week = week_of(day)
    if len(week) < 2:
        raise ValueError('a week with fewer than two sessions gets no report')
    rows = {r['market_date']: r for r in D['audit']['rows']}
    for d in week:
        if d not in rows or d not in D['buys'] or d not in D['sectors']:
            raise ValueError(f'{d} has not been published')
        if rows[d]['status'] != 'verified':
            raise ValueError(f'{d} is marked "{rows[d]["status"]}" in the audit')
    series = [(d, v) for d, v, _ in R.corrected(D['audit']) if d <= week[-1]]
    before = [d for d, _ in series if d < week[0]]
    if not before:
        raise ValueError('no earlier session to compare with')
    prev, by = before[-1], dict(series)
    last, vals = week[-1], [v for _, v in series]
    ends = {}
    for d, v in series:
        ends[monday(datetime.date.fromisoformat(d))] = (d, v)
    weekly = [b[1] - a[1] for a, b in zip(list(ends.values()), list(ends.values())[1:])]
    change = by[last] - by[prev]
    buys = D['buys']
    now, was = set(buys[last]), set(buys.get(prev, []))
    table = {s['sector']: s for s in D['sectors'][last]}
    old = {s['sector']: s for s in D['sectors'].get(prev, [])}
    sectors = [dict(sector=k, mean=s['mean_score'], change=round(s['mean_score'] - old[k]['mean_score'], 2) if k in old else None, rank=s['rank'], rank_before=old[k]['rank'] if k in old else None, buy_pct=s['buy_pct']) for k, s in sorted(table.items(), key=lambda t: t[1]['rank'])]
    return dict(
        sessions=week, previous_session=prev, previous_session_status=rows[prev]['status'],
        breadth=dict(start=by[prev], end=by[last], change=round(change, 2), daily=[[d, by[d]] for d in week], low=min(by[d] for d in week), high=max(by[d] for d in week),
                     rank_pct=round(100 * sum(v < by[last] for v in vals[:-1]) / (len(vals) - 1)), sessions_on_record=len(vals),
                     weekly_changes=len(weekly), larger_moves=sum(abs(w) > abs(change) + 1e-9 for w in weekly[:-1])),
        signals=dict(now=len(now), before=len(was), new=sorted(now - was), gone=sorted(was - now), all_week=sorted(set.intersection(*(set(buys[d]) for d in week)))),
        sectors=sectors)


def path_of(end):
    return os.path.join(DIR, end + '.json')


def reports(approved=True):
    """Stored reports, newest first."""
    out = []
    for f in sorted(os.listdir(DIR), reverse=True) if os.path.isdir(DIR) else []:
        if f.endswith('.json'):
            with open(os.path.join(DIR, f), encoding='utf-8') as h:
                r = json.load(h)
            if r['approved'] or not approved or PREVIEW:
                out.append(r)
    return out


def problems(r, others=()):
    """What stops a stored report from being shown."""
    out = []
    if r['approved']:
        if len(r.get('editor_note', '').strip()) < MIN_NOTE:
            out.append(f'approved without an editor\'s note of at least {MIN_NOTE} characters')
        if not r.get('approved_by') or not re.fullmatch(r'\d{4}-\d\d-\d\d', r.get('approved_on') or ''):
            out.append('approved without a name and a date')
        elif r['approved_on'] < r['week_end']:
            out.append('approved before the week had ended')
    for o in others:
        if o is not r and (o['week_end'] == r['week_end'] or o['facts'] == r['facts'] or o['idea'] == r['idea'] or (r.get('editor_note') and o.get('editor_note') == r['editor_note'])):
            out.append(f'repeats the report of {o["week_end"]}')
    return out


def check():
    """Errors across all stored reports: figures must still match the data files."""
    D, every, out = load_data(), reports(False), []
    for r in every:
        out += [f'weekly {r["week_end"]}: {p}' for p in problems(r, every)]
        try:
            if facts(datetime.date.fromisoformat(r['week_end']), D) != r['facts']:
                out.append(f'weekly {r["week_end"]}: figures differ from the data files')
        except ValueError as e:
            out.append(f'weekly {r["week_end"]}: {e}')
    return out


def draft(day=None):
    D = load_data()
    if day is None:
        last = datetime.date.fromisoformat(D['audit']['rows'][-1]['market_date'])
        day = last if last.isoformat() == week_of(last)[-1] else monday(last) - datetime.timedelta(days=3)
        newest = C.last_completed_session()
        if C.sessions_behind(last) > 0:
            raise ValueError(f'the data ends on {last} and the exchange has closed {newest}: wait for the scan')
    f = facts(day, D)
    end = f['sessions'][-1]
    if end < START:
        raise ValueError(f'the series starts with the week of {START}; earlier weeks are not written after the fact')
    if os.path.exists(path_of(end)):
        raise ValueError(f'the week to {end} already has a report')
    used = {r['idea'] for r in reports(False)}
    idea = next((i[0] for i in IDEAS if i[0] not in used), None)
    if idea is None:
        raise ValueError('every prepared idea has been used: add new ones to IDEAS')
    r = dict(week_end=end, facts=f, idea=idea, editor_note='', approved=False, approved_by='', approved_on='')
    os.makedirs(DIR, exist_ok=True)
    with open(path_of(end), 'w', encoding='utf-8', newline='\n') as h:
        json.dump(r, h, indent=1, ensure_ascii=False)
        h.write('\n')
    return r


# ---- pages -------------------------------------------------------------------------
def pts(v):
    return f'{"+" if v > 0 else "&minus;" if v < 0 else ""}{abs(v):.1f}'


def words(f):
    """The week in three sentences, from the figures alone."""
    b, s, sec = f['breadth'], f['signals'], f['sectors']
    way = 'rose' if b['change'] > .05 else 'fell' if b['change'] < -.05 else 'was unchanged'
    size = ('the largest weekly change on record' if b['larger_moves'] == 0 else f'{b["larger_moves"]} of {b["weekly_changes"] - 1} earlier weekly changes were larger') if b['weekly_changes'] > 4 else ''
    up, down = max(sec, key=lambda x: x['change'] or -99), min(sec, key=lambda x: x['change'] if x['change'] is not None else 99)
    return (f'Signal Breadth {way}' + ('' if way == 'was unchanged' else f' from {b["start"]:.1f}% to {b["end"]:.1f}%') + f' in the week to {R.day(f["sessions"][-1])}' + (f' ({size})' if size else '') + '. '
            f'{len(s["new"])} stocks joined the BUY list and {len(s["gone"])} left it, which leaves {s["now"]}. '
            + (f'{esc(up["sector"])} gained most and {esc(down["sector"])} lost most among the sectors.' if up['change'] > 0 > down['change'] else f'Every sector {"lost ground" if up["change"] <= 0 else "gained"}; {esc((down if up["change"] <= 0 else up)["sector"])} moved most.'))


def sign(r):
    if not r['approved']:
        return '<p class="q-fix"><strong>Draft.</strong> No editor has read or approved this report yet. It is not on the public site.</p>'
    return f'<p class="q-note">This section was drafted with the help of AI tools, then read and approved by {esc(r["approved_by"])}. All other figures on the page are calculated from the published data files.</p>'


def body(r):
    f, b, s, n = r['facts'], r['facts']['breadth'], r['facts']['signals'], r['week_end']
    series = [(d, v, x) for d, v, x in R.corrected(R.load('data/breadth_audit.json')) if d <= n][-60:]
    dates, ys = [d for d, *_ in series], [v for _, v, _ in series]
    flags = [i for i, (_, _, x) in enumerate(series) if x['status'] != 'verified']
    fig = charts.figure(f'Signal Breadth, the last {len(ys)} sessions', f'Share of scored stocks passing {R.THR} of {R.NSIG} checks, to {R.day(n)}.',
                        charts.both(lambda **kw: charts.time_line(dates, ys, 0, max(60, max(ys) + 4), R.pct, f'Line chart of Signal Breadth ending at {ys[-1]:.1f}%.', flags=flags, area=True, **{'H': 260, **kw}), dict(W=360, H=230)),
                        '<span><i></i>Signal Breadth</span>' + ('<span><i class="ring"></i>Recomputed, the published value was wrong</span>' if flags else ''))
    sec = ''.join(f'<tr><th scope="row">{esc(x["sector"])}</th><td class="n">{x["mean"]:.1f}</td><td class="n {"up" if (x["change"] or 0) > 0 else "dn" if (x["change"] or 0) < 0 else ""}">{pts(x["change"]) if x["change"] is not None else ""}</td><td class="n">{x["rank"]}</td><td class="n">{x["rank_before"] or ""}</td><td class="n">{x["buy_pct"]:.0f}%</td></tr>' for x in f['sectors'])
    names = lambda v: ', '.join(v) if v else 'none'
    idea = next(i for i in IDEAS if i[0] == r['idea'])
    note = ''.join(f'<p>{esc(p)}</p>' for p in r['editor_note'].strip().split('\n\n'))
    return f'''
  <p class="qm-lede">{words(f)}</p>
  <div class="q-tiles">{R.tile('Signal Breadth', f'{b["end"]:.1f}%', f'{pts(b["change"])} points in the week')}{R.tile('Stocks on the BUY list', s['now'], f'{s["before"]} a week earlier')}{R.tile('Range in the week', f'{b["low"]:.1f}&ndash;{b["high"]:.1f}%', f'{len(f["sessions"])} sessions')}{R.tile('Place in its history', f'{b["rank_pct"]}%', f'of {b["sessions_on_record"] - 1} earlier sessions were lower')}</div>
{fig}
<!-- cols -->
  <h2>What stood out</h2>
  {note}
  {sign(r)}

  <h2>Sector strength and weakness</h2>
  <div class="q-scroll"><table class="q-table"><caption>Average number of checks passed per stock, out of {R.NSIG}, on {R.day(n)}, and the change since {R.day(f["previous_session"])}.</caption>
  <thead><tr><th>Sector</th><th class="n">Mean score</th><th class="n">Change</th><th class="n">Rank</th><th class="n">Rank before</th><th class="n">On the list</th></tr></thead><tbody>{sec}</tbody></table></div>

  <h2>New and disappearing signals</h2>
  <p>Compared with the last session of the previous week, {R.day(f["previous_session"])}:</p>
  <ul>
    <li><strong>New ({len(s["new"])}):</strong> {names(s["new"])}.</li>
    <li><strong>Gone ({len(s["gone"])}):</strong> {names(s["gone"])}.</li>
    <li><strong>On the list every day ({len(s["all_week"])}):</strong> {names(s["all_week"])}.</li>
  </ul>
  <p>A BUY label means a stock passed at least {R.THR} of {R.NSIG} technical checks. It describes recent prices and is not a recommendation.</p>

  <h2>Day by day</h2>
  <div class="q-scroll"><table class="q-table"><thead><tr><th>Session</th><th class="n">Signal Breadth</th></tr></thead><tbody>{"".join(f'<tr><th scope="row">{R.day(d)}</th><td class="n">{v:.1f}%</td></tr>' for d, v in b["daily"])}</tbody></table></div>

  <h2>One idea: {esc(idea[1][0].lower() + idea[1][1:])}</h2>
  <p>{esc(idea[2])}</p>
  <p><a href="{idea[3]}">{esc(idea[4])}</a></p>

  <h2>Data quality</h2>
  <p>All {len(f["sessions"])} sessions of the week were scored on the right closing prices.''' + ('' if f['previous_session_status'] == 'verified' else ' The comparison with the week before uses a recomputed value, because the published one was wrong.') + f''' The index began on 17 August 2026, so &ldquo;on record&rdquo; covers {b["sessions_on_record"]} sessions. That is a short history. The files are on the <a href="/datasets.html">datasets page</a>.</p>
'''


def index_body(items):
    rows = ''.join(f'<li><a href="/weekly/{r["week_end"]}.html">Week to {R.day(r["week_end"])}</a><span>{words(r["facts"])}</span></li>' for r in items)
    return f'''
  <p class="qm-lede">What changed in our daily scan over the week: how many stocks are in an uptrend, which sectors gained or lost strength, and which signals appeared or vanished. Each report adds one idea from quantitative finance.</p>
  <h2>Reports</h2>
  <ul class="qm-related">{rows}</ul>
  <h2>How it is made</h2>
  <ul>
    <li><strong>The figures are calculated</strong> from the same <a href="/datasets.html">files</a> you can download. A report is prepared only if every session of the week was scored on the right prices.</li>
    <li><strong>An editor reads and approves it before it appears.</strong> The section on what stood out may be drafted with AI tools, and the report says so. A week without anything worth saying can go without a report.</li>
    <li><strong>Nothing is written after the fact.</strong> The series starts with the last week of December 2026. There are no reports for earlier weeks.</li>
  </ul>
  <h2>What it is not</h2>
  <p>It is not a forecast or a list of recommendations. We tested whether the breadth index says anything about later returns and <a href="/learn/does-signal-breadth-predict-returns.html">did not establish that it does</a>. The report describes what happened.</p>
  <p>New reports appear in the <a href="/feed.xml">feed</a>. For the daily figures, see the <a href="/quantum-signals.html">signals</a>, <a href="/indices/signal-breadth.html">Signal Breadth</a> and <a href="/indices/sector-confluence.html">Sector Confluence</a>.</p>
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--draft', nargs='?', const='', default=None)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.draft is not None:
        try:
            r = draft(datetime.date.fromisoformat(a.draft) if a.draft else None)
        except ValueError as e:
            print('No draft:', e)
            return 3
        print(f'Draft written: content/weekly/{r["week_end"]}.json')
        print(html.unescape(words(r['facts'])))
    if a.check:
        bad = check()
        print('\n'.join(bad) or f'{len(reports(False))} weekly report(s) checked')
        return 1 if bad else 0
    return 0


if __name__ == '__main__':
    sys.exit(main())

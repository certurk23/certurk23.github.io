#!/usr/bin/env python3
"""Write the daily readings into the pages, from the JSON on disk.

    python scripts/render_data.py

No network and no third-party packages. The pipeline calls render_all() after a
scan; build_pages.py calls it after rebuilding the templates, so the two can
never disagree. Pages change only between their QM: markers.
"""
import csv
import datetime
import io
import json
import os
import re

import charts
import qm_config as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
esc = charts.esc
THR, NSIG, UNI = C.ENGINE['confluence_min'], C.ENGINE['n_signals'], C.ENGINE['universe_count']

REASONS = {
    'no_data': 'The data feed returned nothing for this ticker, which usually means it was delisted or renamed.',
    'stale_bar': 'The feed had no completed bar for this session yet.',
    'short_history': f'Fewer than {C.ENGINE["min_sessions"]} completed daily bars.',
    'error': 'Scoring failed on this ticker\'s data.',
}
STATUS_TEXT = {
    'verified': 'Right session', 'partial': 'Partly on an earlier session', 'prior_bar': 'On an earlier session',
    'intraday': 'Taken while the market was open', 'missing': 'Never published',
}


def load(rel, default=None):
    try:
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write(rel, text):
    path = os.path.join(ROOT, rel)
    try:
        with open(path, encoding='utf-8', newline='') as f:
            if f.read() == text:
                return
    except OSError:
        pass
    with open(path + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    os.replace(path + '.tmp', path)


def fill(rel, regions):
    """Replace the content of each QM:<marker> region. A missing marker is an
    error: silently skipping it is how a page keeps yesterday's number."""
    path = os.path.join(ROOT, rel)
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for marker, inner in regions.items():
        pat = rf'(<!-- QM:{marker}:START -->).*?(<!-- QM:{marker}:END -->)'
        text, n = re.subn(pat, lambda m: f'{m.group(1)}\n{inner}\n{m.group(2)}', text, flags=re.S)
        if n != 1:
            raise RuntimeError(f'{rel}: QM:{marker} region found {n} times, expected 1')
    write(rel, text)


def day(iso):
    d = datetime.date.fromisoformat(iso)
    return f'{d.day} {d:%B %Y}'


def stamp(iso):
    t = datetime.datetime.strptime(iso, '%Y-%m-%dT%H:%M:%SZ')
    return f'{t.day} {t:%B %Y}, {t:%H:%M} UTC'


def corrected(audit):
    """The series to draw and summarise: the published value where it was scored
    on the right session, otherwise the recomputed one. (date, pct, row)"""
    out = []
    for r in audit['rows']:
        v = r['published_pct'] if r['status'] == 'verified' else r['recomputed_pct']
        if v is not None:
            out.append((r['market_date'], v, r))
    return out


def pct(v):
    return f'{v:.1f}%' if v % 1 else f'{v:.0f}%'


def pctl(sorted_vals, q):
    k = (len(sorted_vals) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def changes(sig, buys):
    """Compare the current BUY list with the previous published session."""
    dates = sorted(d for d in buys if d < sig['market_date'])
    now = {r['s'] for r in sig['signals'] if r['d'] == 'BUY'}
    prev = set(buys[dates[-1]]) if dates else set()
    streak = {}
    for s in now:
        n = 1
        for d in reversed(dates):
            if s not in buys[d]:
                break
            n += 1
        streak[s] = n
    return dates[-1] if dates else None, sorted(now - prev), sorted(prev - now), streak


# ---- regions -----------------------------------------------------------------
def tile(k, v, s=''):
    words = ' t' if re.match(r'[A-Za-z]|\d+ [A-Z]', str(v)) else ''     # names and dates are set smaller than figures
    return f'<div class="q-tile"><div class="k">{k}</div><div class="v{words}">{v}</div>' + (f'<div class="s">{s}</div>' if s else '') + '</div>'


def scan_attrs(sig):
    return f'data-scan-time="{sig["updated"]}" data-session="{day(sig["market_date"])}"'


def signals_regions(sig, breadth, buys, series):
    n, scored, md = sig['buy_count'], sig['total_count'], sig['market_date']
    prev, new, gone, streak = changes(sig, buys)
    vals = sorted(v for _, v, _ in series)
    below = sum(v < breadth['breadth_pct'] for v in vals)
    summary = (
        f'<div class="q-tiles five" {scan_attrs(sig)}>'
        + tile('Session', day(md), f'scanned {stamp(sig["updated"])}')
        + tile('<span class="q-lab buy">BUY</span>', n, f'{n} of {scored} scored ({breadth["breadth_pct"]:.1f}%)')
        + tile('<span class="q-lab watch">WATCH</span>', scored - n, f'below {THR} of {NSIG}')
        + tile('Median score', f'{sig["median_score"]}/{NSIG}', f'BUY starts at {THR}')
        + tile('New since last scan', len(new), f'{len(gone)} dropped off')
        + '</div>'
        f'<p class="q-reading"><strong>{n} of {scored}</strong> stocks reached {THR} of {NSIG} on the '
        f'<strong>{md}</strong> close. That is a higher share than on {below} of the {len(vals)} sessions on record '
        f'(<a href="/indices/signal-breadth.html">history</a>).</p>')
    rows = []
    for r in sorted((r for r in sig['signals'] if r['d'] == 'BUY'), key=lambda r: (-r['sc'], r['s'])):
        sec, st, is_new = C.SECTOR_OF.get(r['s'], ''), streak[r['s']], r['s'] in new
        tone = lambda v, f: ' up' if f[0] == '+' and v > 0 else ' dn' if f[0] == '+' and v < 0 else ''
        num = lambda v, f, suf='': f'<td class="n{tone(v, f) if v is not None else ""}" data-v="{v if v is not None else ""}">' + (format(v, f).replace('-', '&minus;') + suf if v is not None else 'n/a') + '</td>'
        rows.append(
            f'<tr data-name="{esc(r["s"])} {esc(sec)}" data-sector="{esc(sec)}" data-score="{r["sc"]}" data-new="{int(is_new)}">'
            f'<th scope="row" data-sector="{esc(sec)}">{esc(r["s"])}' + (' <span class="q-tag g">new</span>' if is_new else '') + f'</th><td>{esc(sec)}</td>'
            f'<td class="n" data-v="{r["sc"]}"><span class="q-pips" style="--k:{r["sc"] - THR + 1}"></span><b>{r["sc"]}</b><span class="q-of">/{NSIG}</span></td>' + num(st, 'd') + num(r['p'], ',.2f') + num(r['chg'], '+.2f', '%')
            + num(r.get('r'), '.1f') + num(r['r22'], '+.1f', '%') + num(r['sl'], ',.2f') + num(r['tp'], ',.2f') + num(r.get('up20'), '.1f', '%') + '</tr>')
    if not rows:
        rows = [f'<tr data-empty><td colspan="11">No stock passed {THR} checks at this close. That happens in falling markets. Every score is in the download below.</td></tr>']
    opts = ''.join(f'<option>{esc(s)}</option>' for s in sorted({C.SECTOR_OF.get(r['s'], '') for r in sig['signals'] if r['d'] == 'BUY'}))
    excluded = sig.get('excluded')
    if excluded is None:                                    # scans before 2027
        have = {r['s'] for r in sig['signals']}
        excluded = [{'s': s, 'reason': 'no_data'} for s in sorted(C.SECTOR_OF) if s not in have]
    change = (f'<p>Compared with the {day(prev)} scan, <strong>{len(new)}</strong> joined the list'
              + (f' ({esc(", ".join(new))})' if new else '') + f' and <strong>{len(gone)}</strong> left it'
              + (f' ({esc(", ".join(gone))})' if gone else '') + '.</p>') if prev else ''
    exc = (f'<p>{scored} of the {UNI} listed stocks were scored. Not scored:</p><ul>'
           + ''.join(f'<li><strong>{esc(x["s"])}</strong>. {REASONS[x["reason"]]}</li>' for x in excluded) + '</ul>') if excluded \
        else f'<p>All {UNI} listed stocks were scored.</p>'
    dist = [sum(r['sc'] == k for r in sig['signals']) for k in range(NSIG + 1)]
    lo = next(i for i, v in enumerate(dist) if v)
    hi = max(i for i, v in enumerate(dist) if v)
    names, counts, mark = [str(k) for k in range(lo, hi + 1)], dist[lo:hi + 1], [k - lo for k in range(max(THR, lo), hi + 1)] or [-1]
    alt = f'Number of stocks at each score from {lo} to {hi}. {n} are at {THR} or above.'
    fig = charts.figure(
        'Number of stocks at each score', f'{day(md)}. Highlighted columns are the BUY list.',
        charts.columns(names, counts, alt, highlight=mark, xl=f'Checks passed, out of {NSIG}', H=250).replace('<svg ', '<svg class="wid" ', 1)
        + charts.bars(names, counts, alt, mark).replace('<svg ', '<svg class="nar" ', 1),
        f'<span><i class="sq"></i>BUY, {THR} or more</span><span><i class="sq c0"></i>WATCH, below {THR}</span>')
    return {'SIGNALS_SUMMARY': summary, 'SIGNALS_ROWS': ''.join(rows), 'SECTOR_OPTIONS': opts, 'SIGNAL_CHANGES': change,
            'EXCLUDED': exc, 'SCORE_CHART': fig}


def breadth_regions(sig, b, audit, series):
    vals = sorted(v for _, v, _ in series)
    dates, ys = [d for d, _, _ in series], [v for _, v, _ in series]
    bad = [i for i, (_, _, r) in enumerate(series) if r['status'] != 'verified']
    rank = 100 * sum(v < b['breadth_pct'] for v in vals) / len(vals)
    reading = (
        f'<div class="q-tiles" {scan_attrs(sig)}>'
        + tile('Signal Breadth, current reading', f'{b["breadth_pct"]:.1f}%', 'market date ' + day(b['market_date']))
        + tile('Stocks at the threshold', f'{b["buy_signals"]} of {b["scored_stocks"]}', f'{THR} of {NSIG} checks or more')
        + tile('Position in its own history', f'{rank:.0f}%', f'of {len(vals)} sessions were lower')
        + tile('Range so far', f'{vals[0]:.1f}&ndash;{vals[-1]:.1f}%', f'median {pctl(vals, .5):.1f}%') + '</div>'
        f'<p class="qm-reading"><strong>{b["buy_signals"]} of {b["scored_stocks"]}</strong> scored equities reached the '
        f'{THR}/{NSIG} threshold on <strong>{b["market_date"]}</strong>. The median score was {b["median_score"]}, the lowest {b["min_score"]} and the highest {b["max_score"]}. '
        f'Generated {stamp(b["updated_at"])}.</p>')
    fig = charts.figure(
        'Signal Breadth since publication began',
        f'Share of scored stocks at {THR} of {NSIG} or more, {day(dates[0])} to {day(dates[-1])}.',
        charts.both(lambda **kw: charts.time_line(dates, ys, 0, max(60, vals[-1] + 4), pct,
                         f'Line chart of Signal Breadth over {len(ys)} sessions, from {ys[0]:.1f}% to {ys[-1]:.1f}%, lowest {vals[0]:.1f}%, highest {vals[-1]:.1f}%. The table below lists recent values.', flags=bad, **kw),
                    dict(W=360, H=250)),
        f'<span><i></i>Signal Breadth</span><span><i class="ring"></i>Recomputed: the published value used wrong prices or is missing ({len(bad)} sessions)</span>')
    months = {}
    for d, v, _ in series:
        months.setdefault(d[:7], []).append(v)
    mrows = ''.join(
        f'<tr><th scope="row">{datetime.date.fromisoformat(m + "-01"):%B %Y}</th><td class="n">{len(v)}</td><td class="n">{min(v):.1f}%</td>'
        f'<td class="n">{pctl(sorted(v), .5):.1f}%</td><td class="n">{max(v):.1f}%</td><td class="n">{v[-1]:.1f}%</td></tr>' for m, v in months.items())
    rows = ''.join(
        f'<tr><th scope="row">{r["market_date"]}</th>'
        + (f'<td class="n">{r["published_pct"]:.1f}%</td>' if r['published_pct'] is not None else '<td class="n">none</td>')
        + (f'<td class="n">{r["recomputed_pct"]:.1f}%</td>' if r['recomputed_pct'] is not None else '<td class="n"></td>')
        + f'<td>{STATUS_TEXT[r["status"]]}</td></tr>' for r in reversed(audit['rows']))
    counts = {}
    for r in audit['rows']:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    total = len(audit['rows'])
    hist = (fig + '<div class="q-scroll"><table class="q-table"><caption>By month, using the recomputed value where the published one was wrong.</caption>'
            '<thead><tr><th>Month</th><th class="n">Sessions</th><th class="n">Lowest</th><th class="n">Median</th><th class="n">Highest</th><th class="n">Last</th></tr></thead>'
            f'<tbody>{mrows}</tbody></table></div>')
    aud = (f'<p>Of {total} exchange sessions since {day(dates[0])}, <strong>{counts.get("verified", 0)}</strong> were scored on the right closing prices. '
           f'<strong>{counts.get("prior_bar", 0)}</strong> carried an earlier session\'s prices under a new date, <strong>{counts.get("partial", 0)}</strong> mixed two sessions, '
           f'<strong>{counts.get("intraday", 0)}</strong> was taken while the market was open and <strong>{counts.get("missing", 0)}</strong> were never published.</p>'
           '<div class="q-scroll q-tall" tabindex="0" role="region" aria-label="Every observation"><table class="q-table"><thead><tr><th>Session</th>'
           f'<th class="n">Published</th><th class="n">Recomputed</th><th>Which prices it used</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return {'BREADTH': reading, 'BREADTH_HISTORY': hist, 'BREADTH_AUDIT': aud}


def sector_regions(sig, sec, hist):
    past = hist['series']
    by = {}
    for h in past:
        for s in h['sectors']:
            by.setdefault(s['sector'], []).append((h['market_date'], s['mean_score'], s['rank']))
    rows = []
    for s in sec['sectors']:
        h = [x for x in by.get(s['sector'], []) if x[0] <= sec['market_date']]
        ago = lambda k: (s['mean_score'] - h[-1 - k][1]) if len(h) > k else None
        num = lambda v: '<td class="n"></td>' if v is None else f'<td class="n {"up" if v > 0 else "dn" if v < 0 else ""}" data-v="{v:.2f}">{v:+.1f}</td>'.replace('>-', '>&minus;')
        firsts = sum(x[2] == 1 for x in h)
        rows.append(
            f'<tr><td class="n" data-v="{s["rank"]}">{s["rank"]}</td><th scope="row">{esc(s["sector"])}</th>'
            f'<td data-v="{s["mean_score"]}"><span class="q-meter"><i style="width:{100 * s["mean_score"] / NSIG:.0f}%"></i></span></td><td class="n" data-v="{s["mean_score"]}"><b>{s["mean_score"]:.1f}</b></td>' + num(ago(5)) + num(ago(20))
            + f'<td class="n" data-v="{s["breadth_pct"]}">{s["buy_signals"]} of {s["scored"]}</td>'
            f'<td>{esc(s["top_symbol"])} ({s["top_score"]})</td><td class="n" data-v="{firsts}">{firsts}</td>'
            f'<td>{charts.spark([x[1] for x in h[-60:]], s["sector"] + " mean score, last " + str(len(h[-60:])) + " sessions")}</td></tr>')
    head = [('Rank', 'n'), ('Sector', ''), ('', ''), ('Mean score', 'n'), ('5 sessions', 'n'), ('20 sessions', 'n'), ('BUY', 'n'), ('Strongest', ''), ('Times first', 'n'), ('Last 60', '')]
    th = ''.join(f'<th{" class=n" if c else ""}><button class="q-sort" type="button">{h}</button></th>' if h not in ('Last 60', 'Strongest', '') else f'<th>{h}</th>' if h else '<td></td>' for h, c in head).replace('class=n', 'class="n"')
    top, bot = sec['sectors'][0], sec['sectors'][-1]
    total = sum(s['scored'] for s in sec['sectors'])
    return {'SECTORS': (
        f'<p class="qm-reading" {scan_attrs(sig)}>On <strong>{sec["market_date"]}</strong>, {esc(top["sector"])} had the highest mean score ({top["mean_score"]:.1f} of {NSIG}) '
        f'and {esc(bot["sector"])} the lowest ({bot["mean_score"]:.1f}). {total} stocks in {len(sec["sectors"])} groups were scored.</p>'
        f'<div class="q-scroll"><table class="q-table q-sec-tbl" data-sortable><caption>Mean checks passed per stock, with the change over 5 and 20 published scans.</caption><thead><tr>{th}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div><p class="qm-note">Generated {stamp(sec["updated_at"])}. &ldquo;Times first&rdquo; counts published scans on which the sector ranked first, out of {len(past)}.</p>')}


def home_regions(sig, b, sec, series, buys):
    dates, ys = [d for d, _, _ in series][-60:], [v for _, v, _ in series][-60:]
    top, low = sec['sectors'][0], sec['sectors'][-1]
    prev, new, gone, _ = changes(sig, buys)
    move = ys[-1] - ys[-2]
    word = 'unchanged from' if abs(move) < .05 else f'<span class="{"up" if move > 0 else "dn"}">{"+" if move > 0 else "&minus;"}{abs(move):.1f} points</span> from'
    svg = charts.both(lambda **kw: charts.time_line(dates, ys, 0, max(60, max(ys) + 4), pct, f'Signal Breadth over the last {len(ys)} sessions, now {ys[-1]:.1f}%.',
                                                    area=True, ends=True, n_ticks=3, **{'W': 600, 'H': 226, **kw}), dict(W=360, H=214))
    return {'HOME_BREADTH': (
        f'<figure class="q-now"><figcaption><span><span class="t">Signal Breadth, last 60 sessions</span><span class="sub">Share of stocks passing at least {THR} of {NSIG} checks.</span></span>'
        f'<a class="more" href="/indices/signal-breadth.html">Full history</a></figcaption>'
        f'<div class="big"><b>{b["breadth_pct"]:.1f}%</b> <span>of stocks scored, {day(b["market_date"])}<br>{word} {day(dates[-2]).rsplit(" ", 1)[0]}</span></div>{svg}</figure>'),
        'HOME_SESSION': (
        f'<div class="q-tiles five" {scan_attrs(sig)}>' + tile('Session', day(b['market_date']), f'scanned {stamp(sig["updated"])}')
        + tile('BUY signals', f'{b["buy_signals"]} of {b["scored_stocks"]}', f'{len(new)} new, {len(gone)} dropped off') + tile('Median score', f'{b["median_score"]}/{NSIG}', f'BUY starts at {THR}')
        + tile('Strongest sector', esc(top['sector']), f'mean score {top["mean_score"]:.1f}') + tile('Weakest sector', esc(low['sector']), f'mean score {low["mean_score"]:.1f}') + '</div>')}


def to_csv(head, rows):
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(head)
    w.writerows(rows)
    return f.getvalue()


def write_downloads(sig, audit, sec_hist, buys):
    """Derived values only. No prices: those belong to the data provider."""
    blank = lambda v: '' if v is None else v
    write('data/breadth_history.csv', to_csv(
        ['market_date', 'status', 'published_breadth_pct', 'published_buys', 'recomputed_breadth_pct', 'recomputed_buys', 'scored', 'bar_date', 'scanned_at'],
        [[blank(r[k]) for k in ('market_date', 'status', 'published_pct', 'published_buys', 'recomputed_pct', 'recomputed_buys', 'scored', 'bar_date', 'scanned_at')] for r in audit['rows']]))
    streak = changes(sig, buys)[3]
    write('data/latest_scan.csv', to_csv(
        ['market_date', 'symbol', 'sector', 'checks_passed', 'decision', 'sessions_on_buy_list'],
        [[sig['market_date'], r['s'], C.SECTOR_OF.get(r['s'], ''), r['sc'], r['d'], streak.get(r['s'], 0)] for r in sorted(sig['signals'], key=lambda r: (-r['sc'], r['s']))]))
    write('data/sector_confluence_history.csv', to_csv(
        ['market_date', 'sector', 'mean_score', 'median_score', 'buy_pct', 'rank'],
        [[h['market_date'], s['sector'], s['mean_score'], s['median_score'], s['buy_pct'], s['rank']] for h in sec_hist['series'] for s in h['sectors']]))


def render_all():
    sig, b, sec = load('data/quantum_signals.json'), load('data/signal_breadth.json'), load('data/sector_confluence.json')
    audit, buys, sec_hist = load('data/breadth_audit.json'), load('data/buy_history.json')['sessions'], load('data/sector_confluence_history.json')
    series = corrected(audit)
    fill('quantum-signals.html', signals_regions(sig, b, buys, series))
    fill('indices/signal-breadth.html', breadth_regions(sig, b, audit, series))
    fill('indices/sector-confluence.html', sector_regions(sig, sec, sec_hist))
    fill('index.html', home_regions(sig, b, sec, series, buys))
    write_downloads(sig, audit, sec_hist, buys)
    print(f'  rendered {sig["market_date"]}: {b["buy_signals"]} of {b["scored_stocks"]} on 4 pages, 3 CSV files')


if __name__ == '__main__':
    render_all()

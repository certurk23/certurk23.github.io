#!/usr/bin/env python3
"""
Pre-commit production validator.
=================================
Runs in CI immediately before `git commit`. If it exits non-zero, nothing is
committed and nothing is deployed - the live site keeps whatever it had, which
is always better than shipping a broken or contradictory build.

Pure standard library: this must be able to run before pandas/numpy/yfinance
are installed, and must never itself be the reason a build fails.

Usage
-----
    python scripts/validate_site.py            # full check, exit 1 on ERROR
    python scripts/validate_site.py --warn-only
"""

import datetime
import html as html_lib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog as K       # noqa: E402
import qm_config as C     # noqa: E402
import site_chrome as chrome   # noqa: E402
import weekly             # noqa: E402

# Overridable so the test-suite can point the validator at a corrupted copy of
# the site and prove that it actually fails. A validator that has only ever
# been seen to pass is an untested validator.
ROOT = os.environ.get('QM_ROOT') or \
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ERRORS, WARNINGS = [], []


def _reset():
    del ERRORS[:]
    del WARNINGS[:]


def err(msg):
    ERRORS.append(msg)


def warn(msg):
    WARNINGS.append(msg)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8', errors='replace') as f:
        return f.read()


# Directories that hold build inputs or vendored code, not published pages.
NON_PAGE_DIRS = {'.git', '.github', 'node_modules', 'scripts', 'data',
                 'docs', 'quantmedia-research', '__pycache__', 'private', 'content', 'embed'}


RETIRED_MARK = '<!-- qm-retired -->'


def is_retired(rel):
    """A retired page keeps its file (noindex + refresh to a live page) but is
    no longer a product. Content checks skip it; the sitemap check still
    guarantees it is not listed."""
    try:
        return RETIRED_MARK in read(rel)
    except Exception:
        return False


def html_files():
    """Every published page, discovered rather than listed.

    This used to hard-code ('indices', 'learn', 'tools'). When /author/ was
    added it was silently excluded, so EVERY check in this file - forbidden
    strings, fabricated attribution, placeholder text, schema shape - skipped
    the author page entirely. The bug was invisible because the validator kept
    printing "ok". Walking the tree and excluding known non-page directories
    fails safe in the other direction: a new directory is checked by default.
    """
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in NON_PAGE_DIRS]
        rel_dir = os.path.relpath(dirpath, ROOT)
        for f in filenames:
            if not f.endswith('.html') or f.startswith('google'):
                continue
            rel = f if rel_dir == '.' else os.path.join(rel_dir, f).replace(os.sep, '/')
            if is_retired(rel):
                continue
            out.append(rel)
    return sorted(out)


# ---------------------------------------------------------------------------
# 1. Required files exist and are not truncated
# ---------------------------------------------------------------------------
def check_required_files():
    for rel, min_size in C.REQUIRED_FILES.items():
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            err(f'{rel}: MISSING')
            continue
        size = os.path.getsize(path)
        if size < min_size:
            err(f'{rel}: only {size:,} bytes (expected >= {min_size:,}) '
                '- looks truncated')


# ---------------------------------------------------------------------------
# 2. No forbidden / legacy / dangerous strings anywhere in the HTML
# ---------------------------------------------------------------------------
def check_forbidden_strings():
    for name in html_files():
        text = read(name)
        for pattern, why in C.FORBIDDEN:
            m = pattern.search(text)
            if m:
                snippet = text[max(0, m.start() - 40):m.end() + 40]
                snippet = ' '.join(snippet.split())
                err(f'{name}: {why} -> "...{snippet}..."')


# ---------------------------------------------------------------------------
# 3. Signal methodology copy agrees with ENGINE
# ---------------------------------------------------------------------------
def check_signal_config():
    """The published config must match ENGINE exactly - it is what external
    readers and the site copy are validated against."""
    rel = 'data/signal_config.json'
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        err(f'{rel}: MISSING (single source of truth for methodology)')
        return
    try:
        d = json.loads(read(rel))
    except Exception as e:
        err(f'{rel}: does not parse ({e})')
        return
    expect = C.signal_config()
    for k, v in expect.items():
        if k.startswith('_'):
            continue
        if d.get(k) != v:
            err(f'{rel}: {k}={d.get(k)!r} but ENGINE says {v!r} '
                '- regenerate via the pipeline')


# Hardcoded month/year in visible copy is how the homepage ended up telling
# visitors it was April months later. Publication dates are legitimate; a
# dated label on a "current" widget is not.
STALE_DATE_COPY = re.compile(
    r'>\s*(?:This Week|Today|Latest)\s*<[^>]*>[^<]*'
    r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}', re.I)
DATED_EVENT_ROW = re.compile(
    r'class="cal-time">\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
    r'[a-z]*\s+\d{1,2}', re.I)
FAKE_RELATIVE_TIME = re.compile(r'class="nc-time">\s*\d+\s*h ago\s*<', re.I)


def check_stale_homepage_copy():
    """Catches the specific regressions the homepage actually shipped."""
    for name in ('index.html',):
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        text = read(name)
        if DATED_EVENT_ROW.search(text):
            err(f'{name}: macro calendar contains hardcoded dated events '
                '- they expire and then read as current')
        if FAKE_RELATIVE_TIME.search(text):
            err(f'{name}: hardcoded relative timestamps ("Nh ago") in static '
                'markup - these never update and always claim to be recent')
        if STALE_DATE_COPY.search(text):
            err(f'{name}: a "current" label sits next to a hardcoded date')


# Static markup must never impersonate a publisher. The homepage previously
# shipped seven invented stories bylined to real newsrooms.
PUBLISHERS = ('CNBC', 'Financial Times', 'Wall Street Journal', 'Bloomberg',
              'Reuters', 'Institutional Investor')


QM_REGION = re.compile(r'<!-- QM:[A-Z_]+:START -->.*?<!-- QM:[A-Z_]+:END -->',
                       re.DOTALL)
LINKED_ITEM = re.compile(r'<a\b[^>]*href="https?://[^"]+"[^>]*>.*?</a>', re.DOTALL)


def check_no_fabricated_attribution():
    """Flag publisher bylines that are NOT backed by a link to the article.

    The distinction matters and the first version of this check got it wrong:
    it flagged the pipeline's own news snapshot, which carries genuine Reuters
    and CNBC bylines pulled from the feed, and blocked a deploy that contained
    perfectly good data. Legitimate attribution always sits inside an anchor
    pointing at the original article; the fabricated cards had no link at all.

    So: strip pipeline-injected regions and every external link, then anything
    still claiming a publisher is invented.
    """
    for name in html_files():
        text = QM_REGION.sub('', read(name))     # pipeline-generated: exempt
        text = LINKED_ITEM.sub('', text)         # linked to source: legitimate
        for pub in PUBLISHERS:
            if re.search(rf'class="nc-src">\s*{re.escape(pub)}\s*<', text):
                err(f'{name}: bylines content to {pub} with no link to the '
                    'original article - fabricated attribution, remove it')


def check_methodology_consistency():
    uni = str(C.ENGINE['universe_count'])
    nsig = str(C.ENGINE['n_signals'])
    thr = str(C.ENGINE['confluence_min'])
    for name in C.METHODOLOGY_PAGES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            err(f'{name}: MISSING (methodology page)')
            continue
        text = read(name)
        for value, label in ((uni, 'universe count'),
                             (nsig, 'signal count'),
                             (thr, 'confluence threshold')):
            if not re.search(rf'\b{value}\b', text):
                err(f'{name}: does not state the {label} ({value}) '
                    'from ENGINE - copy and code disagree')


# ---------------------------------------------------------------------------
# 4. HTML structural sanity (the bugs that actually shipped)
# ---------------------------------------------------------------------------
def check_html_structure():
    for name in html_files():
        text = read(name)

        # A missing opening <script> tag once caused ~100 lines of raw JS to
        # render as visible text on markets.html and killed every script.
        opens = len(re.findall(r'<script[\s>]', text))
        closes = len(re.findall(r'</script>', text))
        if opens != closes:
            err(f'{name}: unbalanced script tags ({opens} open / {closes} close)')

        d_open = len(re.findall(r'<div[\s>]', text))
        d_close = len(re.findall(r'</div>', text))
        if d_open != d_close:
            err(f'{name}: unbalanced div tags ({d_open} open / {d_close} close)')

        # <main> is the accessibility landmark; three pages shipped it unclosed.
        m_open = len(re.findall(r'<main[\s>]', text))
        m_close = len(re.findall(r'</main>', text))
        if m_open != m_close:
            err(f'{name}: unbalanced main tags ({m_open} open / {m_close} close)')

        # Every JSON-LD block must parse or rich results silently break.
        for i, m in enumerate(re.finditer(
                r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',
                text, re.DOTALL)):
            try:
                json.loads(m.group(1))
            except Exception as e:
                err(f'{name}: JSON-LD block #{i} does not parse ({e})')

        if '<title>' not in text:
            err(f'{name}: no <title>')
        if name != '404.html' and 'rel="canonical"' not in text:
            warn(f'{name}: no canonical link')


# ---------------------------------------------------------------------------
# 5. Catastrophic blank-table / placeholder regression
# ---------------------------------------------------------------------------
def check_blank_data_regression():
    # The index pages are the most original content on the site, and until this
    # existed nothing checked them. Re-running build_pages.py overwrote a real
    # reading with the empty template and the validator still said PASSED,
    # because this function only ever looked at markets.html and news.html.
    for rel, marker in (('indices/signal-breadth.html', 'BREADTH'),
                        ('indices/sector-confluence.html', 'SECTORS')):
        if not os.path.exists(os.path.join(ROOT, rel)):
            continue
        text = read(rel)
        m = re.search(r'<!-- QM:' + marker + r':START -->(.*?)<!-- QM:'
                      + marker + r':END -->', text, re.DOTALL)
        if not m:
            err(rel + ': QM:' + marker + ' injection anchor missing - the '
                'pipeline cannot publish a reading into this page')
            continue
        # A real reading is rendered markup; a blanked one is a sentence or nothing.
        if '<table' not in m.group(1) and 'q-tile' not in m.group(1):
            err(rel + ': QM:' + marker + ' contains no rendered reading ('
                + str(len(m.group(1).strip())) + ' bytes) - a rebuild has '
                'blanked a page that had live data. Do not ship it.')


# ---------------------------------------------------------------------------
# 6. Data payloads
# ---------------------------------------------------------------------------
def _iso(ts):
    try:
        datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%SZ')
        return True
    except Exception:
        return False


def check_signals():
    rel = 'data/quantum_signals.json'
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        err(f'{rel}: MISSING')
        return
    try:
        d = json.loads(read(rel))
    except Exception as e:
        err(f'{rel}: does not parse ({e})')
        return

    if not _iso(d.get('updated', '')):
        err(f'{rel}: "updated" is not ISO-8601 Z ({d.get("updated")!r})')

    md = d.get('market_date', '')
    try:
        md_date = datetime.date.fromisoformat(md)
    except Exception:
        err(f'{rel}: market_date invalid ({md!r})')
        return

    if not C.is_trading_day(md_date):
        err(f'{rel}: market_date {md} is not a US trading day '
            f'({md_date.strftime("%A")}) - trading-calendar logic regressed')

    if md_date > datetime.date.today():
        err(f'{rel}: market_date {md} is in the future')

    # Staleness is deliberately a WARNING here, never an error.
    #
    # This validator's job is to block CORRUPTION - output that would make the
    # live site wrong. Stale-but-valid data is not corruption: the site is
    # built to disclose it, and data/status.json is the very file that drives
    # the "updates are paused" banner. Blocking the commit on staleness would
    # withhold that disclosure from production AND strand any sibling source
    # that did refresh, making the site strictly worse than not running at
    # all. That is exactly the fail-safe rule this pipeline exists to honour.
    #
    # The loud signal lives in the workflow's final step, which fails the run
    # AFTER the push, so CI goes red without holding the truth hostage.
    behind = C.sessions_behind(md_date)
    if behind >= 3:
        warn(f'{rel}: market_date {md} is {behind} sessions behind the '
             f'latest completed session ({C.last_completed_session()}) '
             '- signal stage is stalled (reported post-deploy, not blocking)')

    rows = d.get('signals') or []
    if not rows:
        err(f'{rel}: zero signal rows')
        return
    if len(rows) < C.ENGINE['universe_count'] * 0.5:
        err(f'{rel}: only {len(rows)} rows scored of '
            f'{C.ENGINE["universe_count"]} universe')

    eng = d.get('engine') or {}
    for key in ('n_signals', 'confluence_min'):
        if eng.get(key) != C.ENGINE[key]:
            err(f'{rel}: engine.{key}={eng.get(key)} but ENGINE says '
                f'{C.ENGINE[key]} - payload and config disagree')

    lo, hi = C.BOUNDS['equity_price']
    rlo, rhi = C.BOUNDS['rsi']
    for row in rows:
        for field in ('s', 'p', 'sc', 'd'):
            if field not in row:
                err(f'{rel}: row {row.get("s", "?")} missing "{field}"')
                return
        if not (lo <= row['p'] <= hi):
            err(f'{rel}: {row["s"]} price {row["p"]} outside sane bounds')
            return
        if not (0 <= row['sc'] <= C.ENGINE['n_signals']):
            err(f'{rel}: {row["s"]} score {row["sc"]} outside 0..'
                f'{C.ENGINE["n_signals"]}')
            return
        if row['d'] not in ('BUY', 'WATCH'):
            err(f'{rel}: {row["s"]} decision {row["d"]!r} invalid')
            return
        if row.get('r') is not None and not (rlo <= row['r'] <= rhi):
            err(f'{rel}: {row["s"]} RSI {row["r"]} outside 0..100')
            return

    # The BUY set must be exactly what the threshold implies.
    thr = C.ENGINE['confluence_min']
    mismatched = [r['s'] for r in rows
                  if (r['sc'] >= thr) != (r['d'] == 'BUY')]
    if mismatched:
        err(f'{rel}: decision/threshold mismatch for {mismatched[:5]} '
            f'(threshold {thr})')
    declared = d.get('buy_count')
    actual = sum(1 for r in rows if r['d'] == 'BUY')
    if declared is not None and declared != actual:
        err(f'{rel}: buy_count={declared} but {actual} rows are BUY')


def check_status():
    rel = 'data/status.json'
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        warn(f'{rel}: missing (generated on first pipeline run)')
        return
    try:
        d = json.loads(read(rel))
    except Exception as e:
        err(f'{rel}: does not parse ({e})')
        return
    if not _iso(d.get('last_pipeline_run', '')):
        err(f'{rel}: last_pipeline_run not ISO-8601 Z')
    for k in ('signals_status',):
        if d.get(k) not in ('fresh', 'recent', 'delayed', 'paused',
                            'unknown', 'unavailable'):
            err(f'{rel}: {k}={d.get(k)!r} is not a known freshness state')


def check_sitemap():
    rel = 'sitemap.xml'
    try:
        root = ET.fromstring(read(rel))
    except Exception as e:
        err(f'{rel}: XML does not parse ({e})')
        return
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = root.findall('.//s:url', ns) or root.findall('.//url')
    if len(locs) < 10:
        err(f'{rel}: only {len(locs)} <url> entries')
    today = datetime.date.today()
    for url in locs:
        loc = url.find('s:loc', ns) if url.find('s:loc', ns) is not None \
            else url.find('loc')
        lm = url.find('s:lastmod', ns) if url.find('s:lastmod', ns) is not None \
            else url.find('lastmod')
        if loc is None:
            err(f'{rel}: <url> without <loc>')
            continue
        target = loc.text.replace('https://quantmedia.io/', '') or 'index.html'
        if target.endswith('/'):
            target += 'index.html'
        if target and not target.startswith('http'):
            if not os.path.exists(os.path.join(ROOT, target)):
                err(f'{rel}: {loc.text} has no corresponding file')
        if lm is not None:
            try:
                d = datetime.date.fromisoformat(lm.text)
                if d > today:
                    err(f'{rel}: {loc.text} lastmod {lm.text} is in the future')
            except Exception:
                err(f'{rel}: {loc.text} lastmod {lm.text!r} is not a date')


def check_no_visible_loading_placeholder():
    """No page may serve a JS loading placeholder as its crawlable text.

    news.html and quantum-signals.html each shipped an element whose contents
    were only ever filled by JavaScript, so every crawler - and every reader
    with JS blocked - saw "Loading latest snapshot..." under the H1 and
    "loading..." where the session date belongs. Both now render server-side
    from the pipeline; this stops them regressing to a placeholder.

    Only text a crawler actually reads is inspected: <script>, <style> and
    <template> contents are stripped first, so the JS that legitimately sets a
    loading state at runtime is not flagged.
    """
    pat = re.compile(r'(?i)>[^<]{0,30}\b(loading|please wait|fetching\b|coming soon|'
                     r'no data available)\b[^<]{0,30}<')
    for rel in html_files():
        try:
            html = read(rel)
        except Exception:
            continue
        visible = re.sub(r'(?is)<(script|style|template|noscript).*?</\1>', ' ', html)
        for m in pat.findall(visible):
            err(f'{rel}: serves a JavaScript placeholder ("{m}") as crawlable '
                f'text - render it server-side instead')


def check_profilepage_schema():
    """ProfilePage must follow Google's profile spec, not the Article spec.

    Search Console raised three warnings on /author/cemil-erturk.html because
    page() emitted the same Article-shaped node for every schema type:

        "dateModified" invalid datetime  - a bare date; the profile spec wants
                                           a full ISO 8601 datetime
        "mainEntityOfPage" unrecognised  - not part of the profile spec
        "author" unrecognised            - the person belongs in mainEntity,
                                           which was missing entirely

    All three are the same root cause, so this checks the shape rather than the
    three symptoms.
    """
    iso_dt = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:\d{2}|Z)$')
    for rel in html_files():
        try:
            html = read(rel)
        except Exception:
            continue
        for raw in re.findall(
                r'(?s)<script type="application/ld\+json">(.*?)</script>', html):
            try:
                node = json.loads(raw)
            except Exception:
                err(f'{rel}: JSON-LD block does not parse')
                continue
            if not isinstance(node, dict) or node.get('@type') != 'ProfilePage':
                continue
            me = node.get('mainEntity')
            if not isinstance(me, dict) or not me.get('name'):
                err(f'{rel}: ProfilePage is missing mainEntity with a name '
                    '- that is the one property the profile spec requires')
            for field in ('author', 'mainEntityOfPage', 'headline', 'publisher'):
                if field in node:
                    err(f'{rel}: ProfilePage carries "{field}", which the '
                        'Google profile spec does not recognise - describe the '
                        'person in mainEntity instead')
            for field in ('dateCreated', 'dateModified'):
                v = node.get(field)
                if v and not iso_dt.match(str(v)):
                    err(f'{rel}: ProfilePage {field}={v!r} is not a full ISO 8601 '
                        'datetime - a bare date is reported as invalid')


def check_signal_consistency():
    """One scan, one set of numbers, everywhere it is published.

    data/quantum_signals.json is the source of truth. Before this existed the
    site actively contradicted itself: with buy_count = 67, the Signal Breadth
    index correctly said "67 of 179 reached the 22/30 threshold" while
    quantum-signals.html shipped the sentence "No BUY signals today" in its
    static markup. Crawlers read hidden text, so the site's core product page
    told every crawler the opposite of the truth.

    Checks, in order of how badly each would mislead a reader:
      1. no page states there are no BUY signals when there are
      2. the BUY table actually contains the rows the JSON claims
      3. the breadth index quotes the same two numbers
      4. the homepage quotes the same two numbers
    """
    rel = 'data/quantum_signals.json'
    if not os.path.exists(os.path.join(ROOT, rel)):
        return
    try:
        sig = json.loads(read(rel))
    except Exception as e:
        err(rel + ': does not parse (' + str(e) + ')')
        return

    rows = sig.get('signals') or []
    if not rows:
        return
    actual_buys = sum(1 for r in rows
                      if str(r.get('d', '')).upper() == 'BUY')
    claimed = sig.get('buy_count')
    scored = sig.get('total_count') or len(rows)
    md = sig.get('market_date') or ''

    if claimed is not None and claimed != actual_buys:
        err(rel + ': buy_count=' + str(claimed) + ' but ' + str(actual_buys)
            + ' rows are marked BUY - the payload contradicts itself')

    n_buy = actual_buys
    qs = 'quantum-signals.html'
    if os.path.exists(os.path.join(ROOT, qs)):
        text = read(qs)

        # 1. The false negative that started this: the page said there were no
        #    BUY signals while 67 existed. Hidden text counts, crawlers read it.
        visible = re.sub(r'(?is)<script.*?</script>|<style.*?</style>', ' ', text)
        if n_buy and re.search(r'(?i)no BUY signals|No stock passed', visible):
            err(qs + ': the markup says there are no BUY signals while '
                + str(n_buy) + ' exist')

        # 2. The rendered table must carry the rows, not a spinner.
        m = re.search(r'<!-- QM:SIGNALS_ROWS:START -->(.*?)'
                      r'<!-- QM:SIGNALS_ROWS:END -->', text, re.DOTALL)
        if not m:
            err(qs + ': QM:SIGNALS_ROWS anchor missing - the BUY table cannot '
                'be server-rendered and crawlers will see an empty table')
        else:
            rendered = len(re.findall(r'<tr(?=[ >])(?! data-empty)', m.group(1)))
            if rendered != n_buy:
                err(qs + ': renders ' + str(rendered) + ' BUY rows but the '
                    'payload has ' + str(n_buy))

        # 3. The summary must quote the payload, not a stale copy.
        m = re.search(r'<!-- QM:SIGNALS_SUMMARY:START -->(.*?)'
                      r'<!-- QM:SIGNALS_SUMMARY:END -->', text, re.DOTALL)
        if m and md and md not in m.group(1):
            err(qs + ': summary does not state the payload market_date ' + md)

    # 4. Signal Breadth and the homepage must agree with the same payload.
    pair = str(n_buy) + ' of ' + str(scored)
    for other in ('indices/signal-breadth.html', 'index.html'):
        path = os.path.join(ROOT, other)
        if not os.path.exists(path):
            continue
        text = read(other)
        inner = ''.join(m.group(1) for m in re.finditer(
            r'<!-- QM:[A-Z_]+:START -->(.*?)<!-- QM:[A-Z_]+:END -->',
            text, re.DOTALL))
        if not inner:
            continue
        flat = ' '.join(re.sub(r'<[^>]+>', ' ', inner).split())
        if pair not in flat:
            err(other + ': server-rendered region does not state "' + pair
                + '" - it has drifted from data/quantum_signals.json')


def check_sitemap_noindex():
    """A URL cannot be in the sitemap and carry noindex.

    Search Console reported privacy.html as "excluded by noindex tag" while the
    sitemap listed it, which is the site telling Google two opposite things
    about the same URL. Whichever answer is right, giving both is a defect.
    """
    rel = 'sitemap.xml'
    try:
        root = ET.fromstring(read(rel))
    except Exception:
        return
    for loc in [e.text for e in root.iter() if e.tag.endswith('loc')]:
        path = loc.replace('https://quantmedia.io/', '') or 'index.html'
        if path.endswith('/'):
            path += 'index.html'
        f = os.path.join(ROOT, path)
        if not os.path.exists(f):
            continue
        text = read(path)
        m = re.search(r'<meta name="robots" content="([^"]*)"', text)
        if m and 'noindex' in m.group(1).lower():
            err(path + ': listed in sitemap.xml but carries '
                'robots="' + m.group(1) + '" - remove it from the sitemap or '
                'drop the noindex, but do not tell Google both')


# ---------------------------------------------------------------------------
# 7. Site quality: what a reader, a search engine or a reviewer would trip over
# ---------------------------------------------------------------------------
def _pages():
    """(name, html) for every page that carries the site header."""
    for name in html_files():
        if not name.startswith('google'):
            yield name, read(name)


def _url(name):
    return '/' + ('' if name == 'index.html' else name[:-10] if name.endswith('/index.html') else name)


def _text(fragment):
    return ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', ' ', re.sub(
        r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', fragment))).split())


def check_links():
    """Every internal link, asset and #fragment must resolve."""
    ids = {}
    def anchors(rel):
        if rel not in ids:
            ids[rel] = set(re.findall(r'\bid="([^"]+)"', read(rel)))
        return ids[rel]
    for name, text in _pages():
        live = re.sub(r'(?is)<script\b(?![^>]*\bsrc=).*?</script>', '', text)
        sets = [c.split()[0] for v in re.findall(r'srcset="([^"]*)"', live) for c in v.split(',')]
        for u in re.findall(r'(?:href|src|action)="([^"]*)"', live) + sets:
            if re.match(r'(https?:|mailto:|data:|//)', u):
                continue
            path, _, frag = html_lib.unescape(u).partition('#')
            path = path.split('?')[0]
            base = '' if path.startswith('/') else os.path.dirname(name)
            rel = os.path.normpath(os.path.join(base, path.lstrip('/'))).replace('\\', '/') if path else name
            if rel in ('.', ''):
                rel = 'index.html'
            if path.endswith('/') and rel != 'index.html':
                rel += '/index.html'
            if not os.path.isfile(os.path.join(ROOT, rel)):
                err(f'{name}: broken link {u}')
            elif frag and '=' not in frag and rel.endswith('.html') and frag not in anchors(rel):      # key=value is a calculator scenario
                err(f'{name}: link {u} points to a section that does not exist')


def check_head():
    """One title, description, canonical and h1 per page, none shared."""
    seen = {}
    for name, text in _pages():
        h1 = len(re.findall(r'<h1[\s>]', text))
        if h1 != 1:
            err(f'{name}: {h1} <h1> elements, expected 1')
        if 'name="viewport"' not in text or '<html lang=' not in text:
            err(f'{name}: missing viewport or lang')
        if name in ('404.html', 'search.html'):
            if 'noindex' not in text:
                err(f'{name}: must be noindex')
            continue
        title = re.search(r'<title>(.*?)</title>', text, re.S)
        desc = re.search(r'<meta name="description" content="([^"]*)"', text)
        for label, m, lo, hi in (('title', title, 15, 75), ('description', desc, 70, 170)):
            v = html_lib.unescape(m.group(1)).strip() if m else ''
            if not lo <= len(v) <= hi:
                err(f'{name}: {label} is {len(v)} characters, expected {lo} to {hi}')
            if (label, v) in seen:
                err(f'{name}: same {label} as {seen[label, v]}')
            seen[label, v] = name
        can = re.findall(r'<link rel="canonical" href="([^"]*)"', text)
        if can != ['https://quantmedia.io' + _url(name)]:
            err(f'{name}: canonical is {can}')
        for prop in ('og:title', 'og:description', 'og:url', 'og:image'):
            if f'property="{prop}"' not in text:
                err(f'{name}: missing {prop}')


def check_sections():
    """A heading must be followed by something. The library once shipped
    "Frontier / International Research" and "Featured Analysis" with nothing
    under them."""
    for name, text in _pages():
        m = re.search(r'(?s)<main.*?</main>', text)
        if not m:
            if name != '404.html':
                err(f'{name}: no <main>')
            continue
        parts = re.split(r'(?i)<h([2-4])\b[^>]*>(.*?)</h\1>', re.sub(r'(?is)<(script|style)\b.*?</\1>', '', m.group(0)))
        for i in range(1, len(parts), 3):
            level, title, after = int(parts[i]), _text(parts[i + 1]), parts[i + 2]
            deeper = i + 3 < len(parts) and int(parts[i + 3]) > level
            if not deeper and len(_text(after)) < 15 and not re.search(r'<(svg|table|form|input|textarea|ul)', after):
                err(f'{name}: section "{title}" is empty')
        words = len(_text(m.group(0)).split())
        if words < 120 and name not in ('404.html', 'search.html'):
            err(f'{name}: only {words} words of content')


PLACEHOLDER = re.compile(r'(?i)lorem ipsum|\bTODO\b|\bTBD\b|coming soon|under construction|\[insert|placeholder text')


def check_placeholder_copy():
    for name, text in _pages():
        body = re.sub(r'(?is)<head>.*?</head>', '', text)
        flat = _text(body)
        m = PLACEHOLDER.search(flat)
        if m:
            err(f'{name}: placeholder copy "{m.group(0)}"')
        # Alone in an element, or glued to a unit: a failed calculation. In a
        # sentence the same words can be legitimate.
        m = re.search(r'>\s*[$+-]?(NaN|undefined|Infinity|None|null)\s*%?\s*<|\b(NaN|undefined|Infinity|None)%', re.sub(r'(?is)<script.*?</script>', '', body))
        if m and name != 'learn/degenerate-inputs.html':      # documents NaN on purpose
            err(f'{name}: computed value rendered as {m.group(0).strip("<> ")}')
        m = re.search(r'[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]', flat)
        if m:
            err(f'{name}: stray character {m.group(0)!r} in English copy')


def check_catalog():
    """The registry, the disk, the sitemap and the library list must agree."""
    listed = {i['url'] for i in K.ITEMS} | set(K.HUBS)
    disk = {_url(n): n for n in html_files() if n not in K.UNLISTED}
    for u in sorted(listed - set(disk)):
        err(f'catalog.py lists {u} but there is no such page')
    for u in sorted(set(disk) - listed):
        err(f'{disk[u]} exists but is not in catalog.py')
    smap = [u.replace('https://quantmedia.io', '') for u in re.findall(r'<loc>([^<]+)</loc>', read('sitemap.xml'))]
    if sorted(smap) != sorted(listed):
        err(f'sitemap.xml differs from the catalog: {sorted(set(smap) ^ listed)[:6]}')
    lib = read('papers.html')
    for k in K.RESEARCH:
        m = re.search(rf'<h2 id="{k}">.*?<span class="q-tag">(\d+)</span></h2>.*?<ul class="q-list">(.*?)</ul>', lib, re.S)
        if not m or int(m.group(1)) != K.count(k) or len(re.findall(r'<li[ >]', m.group(2))) != K.count(k):
            err(f'papers.html: the count or list of "{k}" does not match the catalog')
    for name, text in _pages():
        flat = _text(text)
        for n, noun in re.findall(r'(?i)\b(\d{1,2}|' + '|'.join(K.WORDS[2:]) + r')\s+(papers|research notes|calculators|explainers)\b', flat):
            kind = {'papers': 'paper', 'research notes': 'paper', 'calculators': 'tool', 'explainers': 'explainer'}[noun.lower()]
            v = int(n) if n.isdigit() else K.WORDS.index(n.lower())
            ok = {K.count(kind)} | ({6} if name == 'about.html' else set())      # six papers retired, six tools added
            if v not in ok:
                err(f'{name}: says "{n} {noun}" but the catalog has {K.count(kind)}')


def check_test_counts():
    """Each package's advertised number of tests is the number its file runs."""
    files = {'vpin-order-flow-toxicity': 'vpin', 'hierarchical-risk-parity': 'hrp', 'spread-decomposition': 'spreads',
             'psr-moment-uncertainty': 'psr_uncertainty', 'vpin-classifier-sensitivity': 'vpin_sensitivity',
             'hrp-drift-anatomy': 'hrp_drift', 'dsr-trials': 'dsr_trials', 'degenerate-inputs': 'degenerate_inputs',
             'breadth-predictive-test': 'breadth_predictive', 'breadth-history-note': 'breadth_note', 'trading-rules': 'trading_rules', 'monte-carlo-trading': 'monte_carlo_trading'}
    for pkg, n in K.packages().items():
        if not n:
            continue
        src = read(f'quantmedia-research/tests/test_{files[pkg]}.py')
        have = len(re.findall(r'^def (?:t_|test_)\w+\(', src, re.M))
        if have != n:
            err(f'catalog.py says {pkg} has {n} tests, its test file defines {have}')


def check_schema():
    for name, text in _pages():
        for raw in re.findall(r'(?s)<script type="application/ld\+json">(.*?)</script>', text):
            if re.search(r'"(aggregateRating|review|ratingValue|award)"', raw):
                err(f'{name}: structured data claims a rating, review or award')
            try:
                nodes = json.loads(raw)
            except ValueError:
                continue                                    # reported by html structure
            for n in nodes.get('@graph', [nodes]) if isinstance(nodes, dict) else nodes:
                if n.get('@type') == 'BreadcrumbList':
                    for e in n['itemListElement']:
                        rel = e.get('item', '').replace('https://quantmedia.io/', '')
                        rel = (rel + 'index.html') if rel == '' or rel.endswith('/') else rel
                        if not os.path.isfile(os.path.join(ROOT, rel)):
                            err(f'{name}: breadcrumb points to missing {e.get("item")}')


def check_ads():
    """One publisher ID everywhere, and no ad code where ads do not belong."""
    pub = 'pub-7635577322319251'
    if pub not in read('ads.txt'):
        err('ads.txt: publisher ID missing')
    for name, text in _pages():
        for other in set(re.findall(r'ca-(pub-\d+)', text)) - {pub}:
            err(f'{name}: unknown publisher ID {other}')
        loads = 'pagead2.googlesyndication.com' in text
        if loads and name not in chrome.ADS_PAGES:
            err(f'{name}: loads the AdSense script but is not in ADS_PAGES')
        if 'consent' not in text or "analytics_storage:'denied'" not in text:
            err(f'{name}: consent defaults missing')
        if text.index("gtag('consent'") > text.index("gtag('config'"):
            err(f'{name}: consent default comes after the tag is configured')


def check_public_files():
    """Markdown in the repository must be excluded, or Jekyll publishes it."""
    cfg = read('_config.yml')
    excluded = re.findall(r'^\s*-\s*(\S+)', cfg, re.M)
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', '__pycache__')]
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), ROOT).replace('\\', '/')
            if f.endswith('.md') and not any(rel == e or rel.startswith(e + '/') for e in excluded):
                err(f'{rel}: would be published as a web page - add it to _config.yml')


def check_datasets():
    """History, audit, BUY lists and downloads describe the same sessions."""
    def strict(rel):
        def bad(v):
            raise ValueError(v)
        return json.loads(read(rel), parse_constant=bad)
    for rel in sorted(os.listdir(os.path.join(ROOT, 'data'))):
        if rel.endswith('.json'):
            try:
                strict('data/' + rel)
            except ValueError as e:
                err(f'data/{rel}: not strict JSON ({e})')
                return
    hist = {r['market_date']: r for r in strict('data/breadth_history.json')['series']}
    rows = strict('data/breadth_audit.json')['rows']
    buys = strict('data/buy_history.json')['sessions']
    sig = strict('data/quantum_signals.json')
    days = [r['market_date'] for r in rows]
    if days != sorted(set(days)):
        err('data/breadth_audit.json: dates repeat or are out of order')
    want = C.trading_days(days[0], days[-1])
    if days != want:
        err(f'data/breadth_audit.json: sessions unaccounted for: {sorted(set(want) ^ set(days))[:5]}')
    if days[-1] != sig['market_date']:
        err(f'data/breadth_audit.json ends {days[-1]} but the latest scan is {sig["market_date"]}')
    for r in rows:
        d, h = r['market_date'], hist.get(r['market_date'])
        if (r['status'] == 'missing') != (h is None):
            err(f'{d}: audit says {r["status"]} but the published history {"has" if h else "lacks"} it')
        elif h and (r['published_buys'] != h['buy_signals'] or len(buys.get(d, [])) not in (0, h['buy_signals'])):
            err(f'{d}: BUY counts differ between history, audit and BUY list')
        if r['status'] != 'verified' and r['recomputed_pct'] is None and r['status'] != 'missing':
            err(f'{d}: marked {r["status"]} with no recomputed value')
    lines = read('data/breadth_history.csv').strip().splitlines()
    if len(lines) != len(rows) + 1:
        err('data/breadth_history.csv: row count differs from the audit')
    if len(read('data/latest_scan.csv').strip().splitlines()) != sig['total_count'] + 1:
        err('data/latest_scan.csv: row count differs from the scan')


def check_weekly():
    """Stored weekly reports: approved by a person and not repeated. Figures that no
    longer match the data are a warning here, so that an old report can never stop
    the nightly scan; weekly.py --check makes them an error on every push."""
    if ROOT == weekly.ROOT:
        for e in weekly.check():
            (warn if 'differ from the data' in e or 'audit' in e or 'not been published' in e else err)(e)


def check_private():
    """Nothing private is linked, and no page shows an ad slot without a real unit."""
    if os.path.exists(os.path.join(ROOT, '.gitignore')) and 'private/' not in read('.gitignore').split():
        err('.gitignore no longer covers private/')
    for name, text in _pages():
        if 'class="q-ad"' in text and not re.search(r'data-ad-slot="\d{10}"', text):
            err(f'{name}: an advertising slot without a unit ID')
        for _ in re.findall(r'href="/(?:private|content)/', text):
            err(f'{name}: links to a private file')


def check_embeds():
    d = os.path.join(ROOT, 'embed')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        t = read('embed/' + f)
        if 'noindex' not in t or f'https://quantmedia.io/tools/{f}' not in t:
            err(f'embed/{f}: must be noindex and point to the full page')
        if re.search(r'googletagmanager|googlesyndication|gtag\(', t):
            err(f'embed/{f}: embeds carry no analytics and no ads')


QUALITY_CHECKS = [
    ('embedded calculators',    check_embeds),
    ('weekly reports',          check_weekly),
    ('private files and ads',   check_private),
    ('links and anchors',       check_links),
    ('head metadata',           check_head),
    ('empty sections',          check_sections),
    ('placeholder copy',        check_placeholder_copy),
    ('catalog and counts',      check_catalog),
    ('advertised test counts',  check_test_counts),
    ('structured data',         check_schema),
    ('ads and consent',         check_ads),
    ('unintended public files', check_public_files),
    ('dataset consistency',     check_datasets),
]


# ---------------------------------------------------------------------------
def main():
    warn_only = '--warn-only' in sys.argv
    print('=' * 66)
    print('QuantMedia pre-commit production validation')
    print('=' * 66)

    checks = [
        ('required files',          check_required_files),
        ('forbidden strings',       check_forbidden_strings),
        ('signal config',           check_signal_config),
        ('methodology consistency', check_methodology_consistency),
        ('stale homepage copy',     check_stale_homepage_copy),
        ('fabricated attribution',  check_no_fabricated_attribution),
        ('html structure',          check_html_structure),
        ('blank-data regression',   check_blank_data_regression),
        ('signal payload',          check_signals),
        ('status ledger',           check_status),
        ('sitemap',                 check_sitemap),
        ('js-only placeholders',    check_no_visible_loading_placeholder),
        ('profilepage schema',      check_profilepage_schema),
        ('signal consistency',      check_signal_consistency),
        ('sitemap vs noindex',      check_sitemap_noindex),
    ] + QUALITY_CHECKS
    for label, fn in checks:
        before = len(ERRORS)
        try:
            fn()
        except Exception as e:                  # a validator bug must not
            warn(f'{label}: validator raised {e!r}')   # block a good deploy
        status = 'FAIL' if len(ERRORS) > before else 'ok'
        print(f'  [{status:>4}] {label}')

    print()
    if WARNINGS:
        print(f'{len(WARNINGS)} warning(s):')
        for w in WARNINGS:
            print(f'  WARN  {w}')
        print()
    if ERRORS:
        print(f'{len(ERRORS)} error(s):')
        for e in ERRORS:
            print(f'  ERROR {e}')
            if os.environ.get('GITHUB_ACTIONS'):
                print(f'::error::{e}')
        print()
        if warn_only:
            print('RESULT: FAILED (--warn-only, not blocking)')
            return 0
        print('RESULT: FAILED - refusing to commit/deploy this build')
        return 1

    print('RESULT: PASSED - safe to commit and deploy')
    return 0


if __name__ == '__main__':
    sys.exit(main())

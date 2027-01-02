#!/usr/bin/env python3
"""Build every generated page, plus sitemap, feed, search index and llms.txt.

    python scripts/build_pages.py

Standard library only, no network, and the same input always gives the same
output: CI runs it and fails if the committed files differ. Content lives in the
page_content_*.py modules and tool_pages.py; what exists is listed in catalog.py;
daily readings are filled in by render_data.py, which this runs at the end.
"""
import html as html_mod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import brand                              # noqa: E402
import catalog as K                       # noqa: E402
import page_content as PC                 # noqa: E402
import page_content_examples as PCE       # noqa: E402
import page_content_experiments as PCX    # noqa: E402
import page_content_identity as PCI       # noqa: E402
import page_content_mc as MC              # noqa: E402
import page_content_reports as PCR        # noqa: E402
import page_content_rules as RU           # noqa: E402
import page_content_site as PS            # noqa: E402
import page_content_studies as ST         # noqa: E402
import page_content_topics as TP          # noqa: E402
import qm_config as C                     # noqa: E402
import records                            # noqa: E402
import render_data                        # noqa: E402
import sim_page                           # noqa: E402
import site_chrome as chrome              # noqa: E402
import tool_pages as T                    # noqa: E402
import tool_pages2 as T2                  # noqa: E402
import weekly                             # noqa: E402

E = C.ENGINE
SITE = 'https://quantmedia.io'
# knowsAbout lists only subjects with published work behind them on this site.
# No affiliation, credential, job title or award appears here, because none can
# be verified - and an unverifiable claim in structured data is still a claim.
#
# This is the ProfilePage's mainEntity, not a separate node. Emitting it twice
# would describe two Persons rather than one.
PERSON = {
    '@type': 'Person',
    'name': 'Cemil Ertürk',
    'identifier': 'cemil-erturk',
    'url': 'https://quantmedia.io/author/cemil-erturk.html',
    'email': 'mailto:contact@quantmedia.io',
    'description': ('Independent quantitative researcher and engineer. Writes the '
                    'research and builds the data pipeline behind QuantMedia.'),
    'knowsAbout': ['Market microstructure', 'Order flow toxicity', 'VPIN',
                   'Hierarchical Risk Parity', 'Portfolio construction',
                   'Probabilistic Sharpe Ratio', 'Backtest overfitting',
                   'Transaction cost analysis', 'Slippage modelling',
                   'Systematic trading signals'],
    'sameAs': ['https://github.com/certurk23', 'https://x.com/certurk23'],
    'worksFor': {'@type': 'Organization', 'name': 'QuantMedia',
                 'url': 'https://quantmedia.io/'},
}

AUTHOR_REF = {'@type': 'Person', 'name': 'Cemil Ertürk',
              'url': 'https://quantmedia.io/author/cemil-erturk.html'}
PUBLISHER = {'@type': 'Organization', 'name': 'QuantMedia',
             'url': 'https://quantmedia.io/', 'logo': {'@type': 'ImageObject', 'url': 'https://quantmedia.io/logo.png'}}


def _ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, indent=1) + '</script>'


def card(slug):
    """Social preview: the page's own card if one was drawn, else the site's."""
    rel = f'assets/cards/{chrome.url_of(slug).strip("/").replace("/", "-").replace(".html", "") or "home"}.jpg'
    return rel if os.path.exists(os.path.join(ROOT, rel)) else 'og-card.png'


def main_schema(kind, name, description, url, published, modified, extra, image='og-card.png'):
    """The page's own node. Each type gets the fields its spec recognises:
    ProfilePage in particular takes none of the Article ones."""
    base = {'@context': 'https://schema.org', '@type': kind}
    if kind == 'ProfilePage':
        base.update(dateCreated=f'{published}T00:00:00+00:00', dateModified=f'{modified}T00:00:00+00:00', mainEntity=PERSON)
    elif kind == 'WebApplication':
        base.update(name=name, description=description, url=url, applicationCategory='FinanceApplication',
                    operatingSystem='Any modern browser', browserRequirements='Requires JavaScript',
                    offers={'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'}, author=AUTHOR_REF,
                    publisher=PUBLISHER, datePublished=published, dateModified=modified, isAccessibleForFree=True)
    elif kind == 'Article':
        base.update(headline=name, description=description, image=f'{SITE}/{image}', author=AUTHOR_REF,
                    publisher=PUBLISHER, datePublished=published, dateModified=modified, mainEntityOfPage=url, isAccessibleForFree=True)
    elif kind == 'WebSite':
        base.update(name='QuantMedia', url=url, description=description, publisher=PUBLISHER, inLanguage='en')
    elif kind == 'Dataset':
        base.update(name=name, description=description, url=url, creator=AUTHOR_REF, publisher=PUBLISHER,
                    datePublished=published, isAccessibleForFree=True)
    else:
        base.update(name=name, description=description, url=url, publisher=PUBLISHER)
    base.update(extra or {})
    return base


def byline(item):
    """Author, dates and evidence under the title of a research page."""
    quill = f'<svg viewBox="0 0 {brand.MARK_W} 240" aria-hidden="true"><path fill-rule="evenodd" d="{brand.MARK}"/></svg>'
    bits = [f'<span class="q-by">{quill}<span>By <b><a href="/author/cemil-erturk.html">Cemil Ertürk</a></b></span></span>',
            f'<span>Published <b>{PS.nice(item["published"])}</b></span>']
    if item['revised'] != item['published']:
        bits.append(f'<span>Revised <b>{PS.nice(item["revised"])}</b></span>')
    if item['code']:
        bits.append(f'<span>Code <b><a href="{K.GITHUB}/{item["code"]}">{item["code"]}</a></b>' + (f', {item["tests"]} tests' if item['tests'] else '') + '</span>')
    bits.append('<span>Not peer reviewed</span>')
    return f'<div class="q-record">{"".join(bits)}</div>'


def page(slug, title, description, h1, crumb, body, schema_type='Article', extra_schema=None,
         noindex=False, show_related=False, scripts='', dataset=None, cite=False):
    item = K.BY_URL.get(chrome.url_of(slug))
    published = item['published'] if item else '2026-08-07'
    modified = item['revised'] if item else published
    url = SITE + chrome.url_of(slug)
    esc = lambda s: html_mod.escape(s, quote=True)
    name = title.split(' | ')[0]

    trail = [('Home', '/')] + ([crumb] if crumb else [])
    nodes = [main_schema(schema_type, name, description, url, published, modified, extra_schema, card(slug))]
    if dataset:
        nodes.append({'@context': 'https://schema.org', '@type': 'Dataset', 'name': dataset['name'], 'description': dataset['description'], 'url': url + '#data', 'creator': AUTHOR_REF, 'publisher': PUBLISHER, 'datePublished': published,
                      'license': url + '#data', 'isAccessibleForFree': True, 'variableMeasured': dataset['variableMeasured'],
                      'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'text/csv' if f.endswith('csv') else 'application/json', 'contentUrl': f'{SITE}/{f}'} for f in dataset['files']]})
    if slug == 'index.html':
        nodes.append({'@context': 'https://schema.org', '@type': 'Organization', '@id': SITE + '/#organization', **{k: v for k, v in PUBLISHER.items() if k != '@type'},
                      'description': 'Independent quantitative finance research, calculators and open data.', 'email': 'contact@quantmedia.io', 'founder': AUTHOR_REF, 'sameAs': ['https://github.com/certurk23/certurk23.github.io']})
    if slug != 'index.html':
        nodes.append({'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u}
            for i, (n, u) in enumerate(trail + [(h1, chrome.url_of(slug))])]})
    crumbs = ('' if slug == 'index.html' else '<nav class="qm-crumb" aria-label="Breadcrumb">' + ' &rsaquo; '.join(
        f'<a href="{u}">{n}</a>' for n, u in trail) + f'<span class="last"> &rsaquo; <span aria-current="page">{h1}</span></span></nav>')
    record = byline(item) if item and item['kind'] in K.RESEARCH else ''
    rel = PS.related(item['url']) if show_related and item else ''
    og = 'article' if schema_type == 'Article' else 'website'
    research = bool(item and item['kind'] in K.RESEARCH)
    # Layout. What stands before the <!-- cols --> marker uses the full width (data,
    # tools, listings); the rest is set as a reading column with a contents list.
    full, split, text = body.partition('<!-- cols -->')
    if not split:
        full, text = ('', body) if slug not in ('index.html', 'papers.html') else (body, '')
    if research or cite or item and item['kind'] == 'weekly':
        text += records.record(item)
    text += rel
    place = 'home' if slug == 'index.html' else 'tool' if item and item['kind'] == 'tool' else 'article'
    full = full.replace('<!-- AD -->', chrome.ad('home', slug))
    if place == 'article' and research or place == 'tool':
        text = chrome.between_sections(text, chrome.ad(place, slug), .5 if place == 'article' else .2)
    lede = re.match(r'\s*<p class="qm-lede">.*?</p>', text if not full else full, re.S) if slug != 'index.html' else None
    lede = lede.group(0) if lede and not research else ''
    if lede:
        full, text = full.replace(lede, '', 1), text.replace(lede, '', 1)
    if slug == 'index.html':
        top = ''
    elif research:
        art = PS.picture(item, lead=True)
        top = f'<header class="q-mast{" art" if art else ""}"><div>{crumbs}{PS.kind_link(item)}<h1>{h1}</h1>{record}</div>{art}</header>'
    else:
        sig = slug in ('about.html', '404.html')               # the logo at full detail
        quill = '<img src="/assets/brand/quill.svg" alt="" width="229" height="247">' if sig else ''
        top = f'<header class="q-top{" sig" if sig else ""}">{crumbs}<h1>{h1}</h1>{quill}</header>{lede}'
    cols = ''
    if text.strip():
        text, heads = chrome.anchor(text)
        contents = chrome.toc(heads) if len(heads) > 3 else ''
        cols = f'<div class="q-cols{" toc" if contents else ""}">{contents}<div class="q-body">{text}</div></div>'
    if full.strip() and slug != 'index.html':
        full = f'<div class="q-full">{full}</div>'
    robots = 'noindex, follow' if noindex else 'index, follow, max-snippet:-1, max-image-preview:large'
    return f'''<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>try{{var _t=localStorage.getItem('qm-theme');if(_t)document.documentElement.setAttribute('data-theme',_t);}}catch(e){{}}</script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="Cemil Ertürk">
<meta name="google-adsense-account" content="{chrome.CLIENT}">
<meta name="google-site-verification" content="HKyAQdTztuG3RsSI5kEpSMn0exLBXqjfR7t">
<meta name="theme-color" content="#0b0e0d">
<meta property="og:type" content="{og}">
<meta property="og:title" content="{esc(name)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="QuantMedia">
<meta property="og:image" content="{SITE}/{card(slug)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{chr(10).join(_ld(n) for n in nodes)}
{chrome.analytics(slug)}
</head>
<body>
{chrome.header(slug)}
<main id="content">
<div class="page-wrap{' dash' if slug in DASH else ''}">
{top}{full}{cols}
</div>
</main>
{chrome.footer()}
{scripts}
</body>
</html>
'''


# Pages that open on today's figures: a compact head, so the data starts on the first screen.
DASH = ('quantum-signals.html', 'indices/signal-breadth.html', 'indices/sector-confluence.html')

QM_ANCHOR = re.compile(
    r'<!-- QM:([A-Z_]+):START -->(.*?)<!-- QM:[A-Z_]+:END -->', re.DOTALL)


def write(slug, html):
    """Write a generated page, PRESERVING any pipeline-injected content.

    The index pages carry live readings inside QM: anchors, written after each
    close by daily_update.py. This generator only knows the empty template, so
    a plain overwrite silently replaced a real reading - "67 of 179 equities
    reached the 22/30 threshold on 2026-08-21" - with the placeholder "The
    current reading publishes after the next post-close scan."

    That is the exact failure the whole pipeline design forbids: a rebuild must
    never leave production worse than it was. Carrying the existing anchor
    contents across means regenerating the chrome is now safe at any time, not
    only in the minutes after a scan.
    """
    path = os.path.join(ROOT, slug)
    os.makedirs(os.path.dirname(path), exist_ok=True)

    kept = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for name, inner in QM_ANCHOR.findall(f.read()):
                if inner.strip():
                    kept[name] = inner

    if kept:
        def restore(m):
            name = m.group(1)
            if name not in kept:
                return m.group(0)
            return (f'<!-- QM:{name}:START -->{kept[name]}'
                    f'<!-- QM:{name}:END -->')
        html, n = QM_ANCHOR.subn(restore, html)

    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)


# ---- pages -------------------------------------------------------------------
LIB = ('Research', '/papers.html')
DATA = ('Data', '/datasets.html')
ABOUT = ('About', '/about.html')
P = []


def add(slug, title, description, h1, crumb, body, **kw):
    P.append(dict(slug=slug, title=title, description=description, h1=h1, crumb=crumb, body=body, **kw))


def dataset_schema(files, measured):
    return {'license': f'{SITE}/datasets.html', 'temporalCoverage': '2026-08-17/..', 'variableMeasured': measured,
            'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'text/csv' if f.endswith('csv') else 'application/json',
                              'contentUrl': f'{SITE}/data/{f}'} for f in files]}


def build_specs():
    U, NS, TH = E['universe_count'], E['n_signals'], E['confluence_min']
    add('index.html', 'QuantMedia: Quantitative Finance Research, Tools and Daily Data',
        f'Original quant finance studies, {K.count("tool")} free calculators and a daily scan of {U} US stocks. Methods are tested against known answers, and errors are published.',
        'Understand the method. Run the numbers.', None,
        PS.home(), schema_type='WebSite')
    add('tools/embed.html', 'Embed a Free Finance Calculator | QuantMedia', 'Put a free Monte Carlo trading simulator or a position size, ruin, Kelly, expectancy, CAGR or drawdown calculator on your site. No tracking, attribution optional.', 'Embed a calculator', ('Tools', '/tools/'), embed_page(), schema_type='WebPage')
    add('papers.html', 'Quantitative Finance Research Library | QuantMedia',
        'Studies, simulations, research notes, verification reports and explainers on Sharpe ratios, VPIN, risk parity, market breadth and trading costs. With code.',
        'Research library', None, PS.library(), schema_type='CollectionPage',
        extra_schema={'mainEntity': {'@type': 'ItemList', 'numberOfItems': sum(K.count(k) for k in K.RESEARCH), 'itemListElement': [
            {'@type': 'ListItem', 'position': n + 1, 'name': i['title'], 'url': SITE + i['url']} for n, i in enumerate(PS.newest(K.of(*K.RESEARCH)))]}})
    add('tools/index.html', 'Free Quant Finance Calculators | QuantMedia',
        'A Monte Carlo trading simulator, a portfolio backtester and calculators for ruin, Kelly, overfitting, Sharpe ratios and costs. Every step shown, nothing uploaded.',
        'Calculators', None, PS.tools_hub(), schema_type='CollectionPage')
    add('datasets.html', 'Datasets: Signal Breadth and Sector Scores | QuantMedia',
        f'Download daily breadth, sector and stock scores for {U} US equities as CSV or JSON, with column definitions and an audit of every wrong reading.',
        'Datasets', None, PS.datasets(), schema_type='Dataset',
        extra_schema=dataset_schema(['breadth_history.csv', 'latest_scan.csv', 'sector_confluence_history.csv', 'breadth_audit.json'], ['Signal Breadth', 'Checks passed per stock', 'Mean score per sector']))
    add('search.html', 'Search | QuantMedia', 'Search QuantMedia research, calculators and datasets.', 'Search', None, PS.SEARCH, schema_type='WebPage', noindex=True)
    add('methodology.html', 'Methodology & Data Sources | QuantMedia',
        f'How the daily scan of {U} US stocks works, where prices come from, how research is checked, and what the site does not do.',
        'Methodology', ABOUT, PS.methodology())
    add('quantum-signals.html', 'Daily US Stock Signals: Post-Close Signal Dashboard | QuantMedia',
        f'{U} liquid US stocks scored on {NS} technical checks after every close. Filter and download the stocks passing {TH} or more. Free, rules-based, research use only.',
        'Daily US Stock Signals: Post-Close Signal Dashboard', None, PS.signals(), show_related=True)
    add('indices/signal-breadth.html', 'Signal Breadth Index: Daily US Market Breadth | QuantMedia',
        f'The share of {U} US stocks passing {TH} of {NS} technical checks after every close. Chart, full history, formula, downloads and an audit of past errors.',
        'Signal Breadth Index', DATA, PS.breadth(), schema_type='Dataset', show_related=True,
        extra_schema=dataset_schema(['breadth_history.csv', 'breadth_history.json'], 'Signal Breadth'))
    add('indices/sector-confluence.html', 'Sector Confluence Index: US Sector Strength | QuantMedia',
        f'US sectors ranked by average technical score after every close, with 5 and 20-session changes, history and downloads. {U} stocks, {NS} checks.',
        'Sector Confluence Index', DATA, PS.sector(), schema_type='Dataset', show_related=True,
        extra_schema=dataset_schema(['sector_confluence_history.csv', 'sector_confluence.json'], 'Mean checks passed per stock'))
    add('about.html', 'About QuantMedia | Independent Quant Finance Research',
        'QuantMedia is an independent quantitative finance site written and run by Cemil Ertürk. What it publishes, how it is funded, and what has gone wrong so far.',
        'About QuantMedia', None, PS.about(), schema_type='AboutPage')
    add('contact.html', 'Contact QuantMedia | Questions and Error Reports',
        'How to reach QuantMedia, what to include when reporting an error in research, data or a calculator, and what we cannot help with.',
        'Contact', ABOUT, PS.CONTACT, schema_type='ContactPage')
    add('privacy.html', 'Privacy Policy | QuantMedia',
        'What QuantMedia records when you visit, the services involved, regional consent defaults for analytics and advertising, and how to opt out.',
        'Privacy policy', ABOUT, PS.PRIVACY, schema_type='WebPage')

    add('404.html', 'Page not found | QuantMedia', 'This address does not exist on QuantMedia.', 'Page not found', None,
        '<p class="qm-lede">There is nothing at this address. Some older pages, including the news, currency and cryptocurrency pages and six research papers, were removed in September 2026.</p>'
        '<ul><li><a href="/search.html">Search the site</a></li><li><a href="/papers.html">Research library</a></li><li><a href="/tools/">Calculators</a></li>'
        '<li><a href="/quantum-signals.html">Daily signals</a></li></ul><p>If a link on this site brought you here, please <a href="/contact.html">tell us</a>.</p>',
        schema_type='WebPage', noindex=True)

    js = lambda *names: '\n'.join(f'<script src="{chrome.asset("assets/" + n)}"></script>' for n in names)
    add('tools/monte-carlo-trading-simulator.html', 'Monte Carlo Trading Simulator – Free Backtest & Risk Tool | QuantMedia',
        'Free Monte Carlo simulator for trading strategies. Use a win rate or your own trade list (CSV) to see drawdowns, losing streaks and risk of ruin. No upload.',
        'Monte Carlo Trading Simulator', ('Tools', '/tools/'), sim_page.body().replace('{engine}', chrome.asset('assets/mc-engine.js')), schema_type='WebApplication', show_related=True, cite=True,
        extra_schema={'name': 'Monte Carlo Trading Simulator', 'featureList': ['Win rate and payoff simulation', 'Bootstrap of a trade list', 'Moving-block bootstrap', 'Trade order permutation', 'CSV import', 'Drawdown, risk of ruin and losing streaks', 'Position size comparison', 'CSV and HTML report'], 'softwareHelp': {'@type': 'CreativeWork', 'url': f'{SITE}/tools/monte-carlo-trading-simulator.html#how-to'}},
        scripts=js('qm-math.js', 'mc-engine.js', 'mc-text.js', 'tools.js', 'mc-ui.js'))
    for spec in T.TOOL_PAGES + T2.TOOL_PAGES:
        add(spec['slug'], spec['title'], spec['description'], spec['h1'], ('Tools', '/tools/'), spec['body'], schema_type='WebApplication', show_related=True,
            scripts=js('qm-math.js', 'mc-engine.js', 'qm-series.js', 'tools.js', 'tools-more.js') if spec.get('more') else js('qm-math.js', 'tools.js'))
    add('tools/probabilistic-sharpe-ratio-calculator.html', 'Probabilistic Sharpe Ratio Calculator | QuantMedia',
        'Free PSR calculator: enter observed Sharpe, benchmark, observations, skewness and kurtosis to get the probability the true Sharpe beats the benchmark.',
        'Probabilistic Sharpe Ratio calculator', ('Tools', '/tools/'), strip_related(PC.PSR_TOOL_BODY), schema_type='WebApplication', show_related=True,
        scripts=f'<script src="{chrome.asset("assets/qm-math.js")}"></script>\n<script src="{chrome.asset("assets/tools.js")}"></script>')

    add('learn/does-signal-breadth-predict-returns.html', 'Does Signal Breadth Predict S&P 500 Returns? | QuantMedia',
        'A pre-registered test on 85 daily readings: no next-day link, a negative five-session correlation that fails correction, and 22 wrong dates found in our data.',
        'Does Signal Breadth Predict S&amp;P 500 Returns? Evidence From a Pre-Registered Study', LIB, ST.study_body(), show_related=True)
    add('learn/signal-anatomy-30-checks.html', 'What 30 Technical Signals Really Measure | QuantMedia',
        'We split our 30-check stock score into its parts on 17,184 stock-days. The checks act like about nine independent ones, and two are the same test.',
        'What 30 technical signals really measure', LIB, ST.anatomy_body(), show_related=True)

    for slug, title, desc, h1, body in [
        ('learn/what-is-vpin.html', 'What Is VPIN? Order Flow Toxicity Explained | QuantMedia', 'VPIN measures order-flow toxicity with equal-volume buckets. Definition, formula, worked numeric example, what a high reading means, and the criticism.', 'What is VPIN?', PC.VPIN_BODY),
        ('learn/what-is-probabilistic-sharpe-ratio.html', 'What Is the Probabilistic Sharpe Ratio? | QuantMedia', 'The Probabilistic Sharpe Ratio: probability a true Sharpe beats a benchmark, adjusted for track length, skew and kurtosis. Formula, example, limits.', 'What is the Probabilistic Sharpe Ratio?', PC.PSR_BODY),
        ('learn/hrp-vs-mean-variance.html', 'HRP vs Mean-Variance Optimisation Compared | QuantMedia', 'Hierarchical Risk Parity never inverts the covariance matrix; mean-variance does. Stability, concentration, turnover and out-of-sample behaviour compared.', 'HRP vs mean-variance optimisation', PC.HRP_BODY),
        ('learn/how-to-model-slippage-in-backtests.html', 'How to Model Slippage in Backtests | QuantMedia', 'Model slippage as spread, square-root impact and delay cost, not one flat number. Formula, worked example, and what turnover does to returns net of costs.', 'How to model slippage in backtests', PC.SLIPPAGE_BODY),
        ('learn/deflated-sharpe-ratio.html', 'What Is the Deflated Sharpe Ratio? Formula, Example | QuantMedia', 'The Deflated Sharpe Ratio raises the benchmark to the Sharpe expected from luck alone after N trials. Formula, worked example, how it differs from PSR.', 'What is the Deflated Sharpe Ratio?', PC.DSR_BODY),
        ('learn/what-is-signal-confluence.html', 'What Is Signal Confluence in Stock Screening? | QuantMedia', f'Signal confluence means several technical conditions must agree before acting. How QuantMedia scores {NS} checks per stock and why the threshold is {TH}.', 'What is signal confluence?', PC.CONFLUENCE_BODY),
        ('learn/what-is-market-breadth.html', 'What Is Market Breadth? Measures Compared | QuantMedia', 'Market breadth measures how many stocks join a move. Advance/decline, percent above the 200-day, new highs minus lows and Signal Breadth compared.', 'What is market breadth?', PC.BREADTH_LEARN_BODY),
        ('learn/psr-uncertainty-at-n-24.html', 'PSR Uncertainty at n = 24: A Monte Carlo Check | QuantMedia', "At n = 24 sample kurtosis reads 4 when the truth is 7, and a marginal edge's plug-in PSR spans 0.70 to 1.00. Monte Carlo and bootstrap, code included.", 'How uncertain is a Probabilistic Sharpe Ratio at n = 24?', PCX.PSR_UNCERTAINTY_BODY),
        ('learn/vpin-classifier-noise-floor.html', 'VPIN: Why BVC and the Tick Rule Disagree | QuantMedia', "Same tape, VPIN 0.44 with BVC and 0.18 with the tick rule. The gap is each classifier's noise floor, predicted in closed form; bucket, window and dof grids.", 'VPIN: why BVC and the tick rule disagree on the same tape', PCX.VPIN_NOISE_FLOOR_BODY),
        ('learn/hrp-drift-anatomy.html', 'HRP vs Minimum Variance: Where Drift Comes From | QuantMedia', "Minimum variance's +13.6% drift is +13.5% in-sample optimism and +0.1% luck, measured against the panel's true covariance. Training length, shrinkage, 50 seeds.", 'HRP vs minimum variance: where the out-of-sample drift comes from', PCX.HRP_DRIFT_BODY),
        ('learn/dsr-trials-experiment.html', 'Deflated Sharpe Ratio: False Positives and Power | QuantMedia', 'Best-of-N winners pass a naive PSR 99% of the time at N = 100; DSR lets 0.1% through and finds a real edge 19% of the time at N = 10. Closed form checked.', 'The Deflated Sharpe Ratio in practice: false positives, power and correlated trials', PCX.DSR_TRIALS_BODY),
        ('learn/how-to-verify-a-quant-implementation.html', 'How to Verify a Quant Implementation | QuantMedia', 'Eight steps for checking quantitative finance code against inputs with a known answer, each illustrated by a defect found and fixed here: VPIN, HRP and PSR.', 'How to verify a quantitative finance implementation against a known answer', PCX.VERIFY_METHOD_BODY),
        ('learn/degenerate-inputs.html', 'Degenerate Inputs: Two More Defects Found | QuantMedia', 'Twenty-six obvious-answer inputs run through the VPIN, HRP and PSR code. A flat tape read VPIN = 1 under the tick rule; a constant asset broke HRP. Both fixed.', 'Degenerate inputs: what the implementations return when the answer is obvious', PCX.DEGENERATE_BODY),
        ('learn/signal-breadth-twenty-days.html', 'Signal Breadth: What Twenty Days Can Say | QuantMedia', 'Twenty observations of the Signal Breadth Index, what so short a series can support, and the pre-registered test that has since been run.', 'Signal Breadth: what twenty observations can and cannot say', PCX.BREADTH_NOTE_BODY),
    ]:
        add(slug, title, desc, h1, LIB, strip_related(body), show_related=True)

    add('learn/monte-carlo-trading-drawdown-position-sizing.html', 'Monte Carlo Trading Simulation: What 100,000 Paths Reveal | QuantMedia',
        'Drawdown, ruin and losing streaks for 44 trading scenarios, simulated and exact. Why clustered losses break the usual bootstrap. Data and Python included.',
        'Monte Carlo Trading Simulation: What 100,000 Paths Reveal About Drawdown, Risk and Position Sizing', LIB, MC.body(), show_related=True, dataset=MC.DATASET)
    for slug, title, desc, h1, body in [
        ('technical-analysis-vs-random-entry', 'Does Technical Analysis Beat Random Entry? 12 Rules Tested', 'Twelve trading rules against 1,000 random versions of each on 49 US industries, 2000 to 2026. None beat chance after correction. Method, code and data.', 'Does technical analysis beat random entry?', RU.random_body()),
        ('does-rsi-still-work', 'Does RSI Still Work in US Stocks? Tested 1970 to 2026', 'Buying RSI below 30 added +0.7% a year since 2000, interval -1.7% to +2.8%, and lost money before. 49 industries, no survivorship bias, code included.', 'Does RSI still work in US stocks?', RU.rsi_body()),
        ('moving-average-crossover-failure-rate', 'How Often Do Moving Average Crossovers Fail?', 'The golden cross failed 49% of the time since 2000, the 10/50 crossover 55%, price over the 200-day 66%. 12,812 trades, costs included, code public.', 'How often do moving average crossovers fail?', RU.crossover_body())]:
        add(f'learn/{slug}.html', title + ' | QuantMedia', desc, h1, LIB, body, show_related=True)
    add('topics/index.html', 'Topic Guides: Risk, Backtesting, Portfolios, Breadth | QuantMedia', 'Five guides to quantitative finance questions: trading risk, backtest validation, portfolio weights, trading rules and market breadth, with tools and evidence.', 'Topic guides', None, TP.index(), schema_type='CollectionPage')
    for s, h1, title, desc, f in TP.PAGES:
        add(f'topics/{s}.html', title + ' | QuantMedia', desc, h1, ('Topics', '/topics/'), f())
    if K.of('weekly'):
        add('weekly/index.html', 'QuantMedia Weekly Market Intelligence', 'A weekly reading of market breadth, sector strength and changing technical signals across 180 US stocks, checked by an editor, with the data to download.', 'QuantMedia Weekly Market Intelligence', None, weekly.index_body(weekly.reports()), schema_type='CollectionPage')
    for r in weekly.reports():
        e, b = r['week_end'], r['facts']['breadth']
        add(f'weekly/{e}.html', f'Market Breadth, Week to {PS.nice(e)} | QuantMedia Weekly', f'Signal Breadth went from {b["start"]:.1f}% to {b["end"]:.1f}% in the week to {PS.nice(e)}. Sector strength, new and vanished signals across 180 US stocks, with data.', f'The week to {PS.nice(e)}', ('Weekly report', '/weekly/'), weekly.body(r), show_related=True)

    table = T.table(['Method', 'Result', 'Defects found'], [
        (f'<a href="{i["url"]}">{html_mod.escape(i["title"])}</a>', v, str(i['defects'])) for i, v in zip(K.of('report'), [
            'Passes after two fixes, in August and September 2026', 'Passes after three fixes, in August and September 2026',
            'The published example and the code in the note were both wrong. Corrected in August 2026 and January 2027'])], num=False)
    PCR_INDEX = PCR.INDEX_BODY.replace('<!-- REPORT_TABLE -->', table)
    for slug, title, h1, desc, body, kw in [
        ('reports/index.html', 'Verification Reports: VPIN, HRP and PSR Checked | QuantMedia', 'Verification Reports: Quant Finance Code Checked Against Ground Truth',
         'VPIN, Hierarchical Risk Parity and Probabilistic Sharpe Ratio code run against inputs with known answers: what passed, what failed and how it was fixed.', PCR_INDEX, dict(schema_type='CollectionPage')),
        ('reports/vpin-example.html', 'VPIN Verification Report, Two Defects Fixed | QuantMedia', 'VPIN Verification Report: One Tape, Two Classifiers, Two Defects Fixed',
         'Reproduce VPIN on 20,000 synthetic trades. Compare bulk volume classification with the tick rule and inspect the test results.', PCR.VPIN_VERDICT + PCE.VPIN_BODY + PCR.VPIN_VERIFICATION, dict(show_related=True)),
        ('reports/hrp-example.html', 'HRP Verification Report, Three Defects Fixed | QuantMedia', 'HRP Verification Report: Six Allocators, Three Defects Fixed',
         'Compare HRP, minimum variance, shrinkage and equal weight on a synthetic 20-asset panel with reproducible Python output.', PCR.HRP_VERDICT + PCE.HRP_BODY + PCR.HRP_VERIFICATION, dict(show_related=True)),
        ('reports/psr-worked-example.html', 'PSR Verification Report, Example Corrected | QuantMedia', 'PSR Verification Report: A Published Example, Corrected',
         'Check the PSR formula step by step, reproduce it in Python and see the two errors this site published and corrected.', PCR.PSR_VERDICT + PCE.PSR_BODY + PCR.PSR_VERIFICATION, dict(show_related=True))]:
        add(slug, title, desc, h1, None if slug.endswith('index.html') else ('Verification reports', '/reports/'), body, **kw)

    add('reproducibility.html', 'Research Reproducibility: Code, Data and Tools | QuantMedia',
        'Runnable code behind QuantMedia research: VPIN, risk parity, spreads, Sharpe experiments and the breadth study, with data, expected output and tests.',
        'Research reproducibility', LIB, PC.REPRO_BODY)
    add('author/cemil-erturk.html', 'Cemil Ertürk - Quantitative Researcher | QuantMedia',
        'Cemil Ertürk is the researcher behind QuantMedia: market microstructure, portfolio construction, execution costs and systematic signals, with code.',
        'Cemil Ertürk', ABOUT, PCI.AUTHOR_BODY, schema_type='ProfilePage')
    add('editorial-policy.html', 'Editorial Policy, Corrections and Disclosures | QuantMedia',
        'How QuantMedia research is produced, funded, versioned and corrected: data sources, independence, AI-tool disclosure, every correction so far.',
        'Editorial policy', ABOUT, PCI.EDITORIAL_BODY)


# ---- calculators for other people's pages --------------------------------------
EMBEDS = ('monte-carlo-trading-simulator', 'position-size-calculator', 'risk-of-ruin-calculator', 'kelly-criterion-calculator', 'trading-expectancy-calculator', 'cagr-calculator', 'drawdown-recovery-calculator')


def embed_page():
    rows = ''
    for s in EMBEDS:
        i = K.BY_URL[f'/tools/{s}.html']
        snip = html_mod.escape(f'<iframe src="{SITE}/embed/{s}.html" title="{i["title"]}" width="100%" height="900" style="border:1px solid #ccc" loading="lazy"></iframe>')
        rows += f'<h2>{i["title"]}</h2><p>{i["summary"]} <a href="{i["url"]}">Full page with method and limits</a>, <a href="/embed/{s}.html">preview of the embedded version</a>.</p><pre class="qm-formula" id="e-{s}" style="white-space:pre-wrap">{snip}</pre><div class="q-btns"><button class="q-btn alt" type="button" data-copy="e-{s}" data-track="share_click">Copy the code</button></div>'
    return f'''
  <p class="qm-lede">Teachers, bloggers and course authors can put these calculators on their own pages. They are free, need no account and work on phones.</p>
  <h2>What you should know first</h2>
  <ul>
    <li><strong>No tracking.</strong> The embedded versions load no analytics and no advertising, and they send the numbers nowhere. They do load two typefaces from Google Fonts.</li>
    <li><strong>Attribution is optional.</strong> A small line under each calculator names QuantMedia and links to the method. You do not have to add a link of your own. If you do, please mark it <code>rel="nofollow"</code>: we do not trade tools for links.</li>
    <li><strong>Light and dark.</strong> Add <code>?theme=light</code> or <code>?theme=dark</code> to the address. Light is the default.</li>
    <li><strong>They show results, not advice.</strong> Please do not present them as a recommendation.</li>
  </ul>
{rows}
'''


def write_embeds():
    """The calculator block of each tool page, in a bare document."""
    specs = {s['slug'][6:-5]: s for s in T.TOOL_PAGES + T2.TOOL_PAGES}
    specs['monte-carlo-trading-simulator'] = dict(body=sim_page.body().replace('{engine}', chrome.asset('assets/mc-engine.js')))
    for s in EMBEDS:
        spec, i = specs[s], K.BY_URL[f'/tools/{s}.html']
        block = re.search(r'<div class="q-tool[ "].*?(?=\n  <p class="q-note">Everything)', spec['body'], re.S).group(0)
        block = re.sub(r'href="(#[a-z]|/assets/)', lambda m: f'target="_blank" rel="noopener" href="{SITE}' + (i['url'] if m.group(1)[0] == '#' else '') + m.group(1), block)
        files = ['qm-math.js', 'mc-engine.js', 'mc-text.js', 'site.js', 'tools.js', 'mc-ui.js'] if s.startswith('monte') else ['qm-math.js', 'mc-engine.js', 'qm-series.js', 'site.js', 'tools.js', 'tools-more.js'] if spec.get('more') else ['qm-math.js', 'site.js', 'tools.js']
        js = ''.join(f'<script src="{chrome.asset("assets/" + n)}"></script>\n' for n in files)
        put(f'embed/{s}.html', f'''<!DOCTYPE html>
<html lang="en" data-theme="light" class="js">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html_mod.escape(i["title"])}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{SITE}{i["url"]}">
<script>(function(){{var t=new URLSearchParams(location.search).get('theme');if(t==='dark')document.documentElement.setAttribute('data-theme','dark');}})();</script>
<link rel="stylesheet" href="{chrome.FONTS}">
{chrome.css("assets/base.css", "assets/site.css")}
<style>.embed{{max-width:1240px;margin:0 auto;padding:14px}}.embed .q-tool{{margin:0 0 10px}}.embed p{{font-size:14px;color:var(--tx3)}}.embed a{{text-decoration:underline}}</style>
</head>
<body>
<main class="embed">{block}
<p>{html_mod.escape(i["title"])} by <a href="{SITE}{i["url"]}" target="_blank" rel="noopener">QuantMedia</a>: method, example and limits. For education, not advice. Nothing you type leaves this page.</p></main>
{js}</body>
</html>
''')


def full_text():
    """llms-full.txt: the research, guides and methods as plain text, for readers
    and programs that prefer one file. Built from the pages, so it cannot drift."""
    def text(url):
        with open(os.path.join(ROOT, url.lstrip('/')), encoding='utf-8') as f:
            t = re.search(r'<main.*?</main>', f.read(), re.S).group(0)
        t = re.sub(r'(?is)<(script|style|noscript|svg|form|button|nav|picture)\b.*?</\1>|<details class="q-toc">.*?</details>|<p class="q-artnote">.*?</p>|<div class="q-author">.*?(?=<h2>Related)|<h2[^>]*>Related</h2>.*?</ul>', ' ', t)
        t = re.sub(r'(?is)<(pre|div class="qm-formula")[^>]*>(.*?)</(pre|div)>', lambda m: '\n\n' + re.sub(r'<[^>]+>', '', m.group(2)).replace('\n', '\0') + '\n\n', t)
        t = re.sub(r'(?i)<h1[^>]*>', '\n\n# ', t)
        t = re.sub(r'(?i)<h2[^>]*>', '\n\n## ', t)
        t = re.sub(r'(?i)<h3[^>]*>', '\n\n### ', t)
        t = re.sub(r'(?i)<li[^>]*>', '\n- ', t)
        t = re.sub(r'(?i)</(td|th)>\s*(?=<t[dh])', ' | ', t)
        t = re.sub(r'(?i)</(p|h1|h2|h3|ul|ol|table|figure|dl|tr|dd|caption|figcaption)>', '\n', t)
        t = html_mod.unescape(re.sub(r'<[^>]+>', ' ', t))
        t = '\n'.join(re.sub(r'[ \t]+', ' ', l).strip() for l in t.split('\n'))
        return re.sub(r'\n{3,}', '\n\n', t).strip().replace('\0', '\n')
    parts = [f'QuantMedia: studies, experiments, guides and explainers as plain text.\nIndependent research by Cemil Ertürk. Not peer reviewed. Not investment advice.\nFree to quote with attribution and a link. The pages are the authoritative version.\nIndex: {SITE}/llms.txt   Corrections: {SITE}/editorial-policy.html#corrections']
    for i in PS.newest(K.of('study', 'experiment', 'topic', 'report', 'explainer')):
        parts.append(f'Source: {SITE}{i["url"]}\nPublished: {i["published"]}   Revised: {i["revised"]}\n\n{text(i["url"])}')
    put('llms-full.txt', ('\n\n' + '=' * 72 + '\n\n').join(parts) + '\n')


def strip_related(body):
    """Drop a hand-typed Related list: page() adds one from the catalog."""
    return re.sub(r'\s*<h2>Related</h2>\s*<ul class="qm-related">.*?</ul>', '', body, flags=re.S)


# ---- site-wide files ---------------------------------------------------------
def put(rel, text):
    os.makedirs(os.path.dirname(os.path.join(ROOT, rel)) or ROOT, exist_ok=True)
    with open(os.path.join(ROOT, rel), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def sitemap(session):
    """lastmod is the real date of the last change in substance, not of a build."""
    rows = [('/', session)]
    newest = lambda *k: max(i['revised'] for i in K.of(*k))
    rows += [('/papers.html', newest(*K.RESEARCH)), ('/tools/', newest('tool')), ('/reports/', newest('report')), ('/topics/', newest('topic'))] + ([('/weekly/', newest('weekly'))] if K.of('weekly') else [])
    rows += [(i['url'], session if i.get('daily') else i['revised']) for i in K.ITEMS]
    body = ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in rows)
    put('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Built by scripts/build_pages.py. The daily pipeline updates lastmod on data pages only. -->\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n')


def feed():
    items = PS.newest(K.of(*K.RESEARCH, 'tool', 'weekly'))[:25]
    e = lambda s: html_mod.escape(s, quote=True)
    body = ''.join(f'<entry><title>{e(i["title"])}</title><link href="{SITE}{i["url"]}"/><id>{SITE}{i["url"]}</id><published>{i["published"]}T00:00:00Z</published>'
                   f'<updated>{i["revised"]}T00:00:00Z</updated><summary>{e(i["summary"])}</summary></entry>\n' for i in items)
    put('feed.xml', f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><title>QuantMedia</title><subtitle>Quantitative finance research, tools and data</subtitle>'
        f'<link href="{SITE}/"/><link rel="self" href="{SITE}/feed.xml"/><id>{SITE}/</id><updated>{max(i["revised"] for i in items)}T00:00:00Z</updated><author><name>Cemil Ertürk</name></author>\n{body}</feed>\n')


def search_index():
    out = []
    for i in K.ITEMS:
        rel = i['url'].lstrip('/')
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            text = f.read()
        main = re.search(r'<main.*?</main>', text, re.S).group(0)
        heads = ' '.join(re.sub(r'<[^>]+>', ' ', h) for h in re.findall(r'<h[23][^>]*>(.*?)</h[23]>', main, re.S))
        out.append({'t': html_mod.unescape(i['title']), 'u': i['url'], 's': i['summary'], 'c': K.KINDS[i['kind']][0],
                    'k': ' '.join(i['topics']) + ' ' + rel.replace('-', ' ').replace('/', ' ').replace('.html', ''),
                    'x': ' '.join(html_mod.unescape(heads).lower().split())})
    put('assets/search-index.json', json.dumps(out, ensure_ascii=False, separators=(',', ':')))


def llms():
    sec = lambda title, kinds: f'## {title}\n\n' + ''.join(f'- [{i["title"]}]({SITE}{i["url"]}): {i["summary"]}\n' for i in PS.newest(K.of(*kinds))) + '\n'
    put('llms.txt', f'''# QuantMedia

> Independent quantitative finance research by Cemil Ertürk. Published methods are run against inputs with a known
> answer, a daily scan of {E["universe_count"]} US stocks is published as open data, and errors are documented. Not peer reviewed.
> Not investment advice. Free to read and to cite with attribution.

''' + sec('Studies and experiments (results computed here)', ('study', 'experiment')) + sec('Verification reports', ('report',)) + sec('Research notes', ('paper',))
        + sec('Explainers', ('explainer',)) + sec('Topic guides', ('topic',)) + sec('Calculators', ('tool',)) + sec('Daily data', ('index',)) + (sec('Weekly reports', ('weekly',)) if K.of('weekly') else '') + f'''## Known limits

- Some Signal Breadth readings from 2026 were scored on the wrong session. Use the status column in {SITE}/data/breadth_history.csv.
- The daily BUY list has no verified trading record, and none is claimed.
- No VPIN is computed for real securities: that needs trade data this site does not have.

Full text of the studies, experiments, guides and explainers: {SITE}/llms-full.txt
Code: {K.GITHUB}
Methodology: {SITE}/methodology.html
Corrections: {SITE}/editorial-policy.html#corrections
''')


def main():
    print('Building')
    build_specs()
    for spec in P:
        write(spec['slug'], page(**spec))
    chrome.sync()
    put('data/signal_config.json', json.dumps(C.signal_config(), separators=(',', ':'), ensure_ascii=False))
    render_data.render_all()
    search_index()
    feed()
    llms()
    full_text()
    write_embeds()
    sitemap(render_data.load('data/quantum_signals.json')['market_date'])
    print(f'  {len(P)} pages generated')
    return 0


if __name__ == '__main__':
    sys.exit(main())

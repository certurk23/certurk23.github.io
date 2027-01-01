#!/usr/bin/env python3
"""Header, menus, footer and shared <head> tags for every page.

Generated pages call these directly. sync() rewrites the same blocks inside the
hand-written pages, so there is one navigation, not fourteen.

    python scripts/site_chrome.py        (build_pages.py also runs it)
"""
import glob
import hashlib
import html
import os
import re

import catalog as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT = 'ca-pub-7635577322319251'
GA = 'G-QX7WEBS0LK'

# The AdSense script loads only on pages with substantial content of their own.
# Never on error, search, contact, policy, identity or listing pages. After an
# approval, add '/learn/', '/reports/' or '/tools/' here to widen it.
ADS_PAGES = {'index.html', 'quantum-signals.html', 'methodology.html',
             'paper-bid-ask-spread-dynamics.html', 'paper-hierarchical-risk-parity.html',
             'paper-probabilistic-sharpe-ratio.html', 'paper-slippage-latency-modeling.html',
             'paper-vpin-order-flow-toxicity.html'}

# Where consent must come before analytics or advertising cookies: the EEA, the
# UK, Switzerland and Türkiye. Storage stays off there until a consent platform
# says otherwise.
CONSENT_REGIONS = ('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE '
                   'IS LI NO GB CH TR').split()

NAV = [
    ('Home', '/', None),
    ('Daily Signals', '/quantum-signals.html', None),
    ('Indices', None, [('Signal Breadth', '/indices/signal-breadth.html'),
                       ('Sector Confluence', '/indices/sector-confluence.html'),
                       ('Datasets and downloads', '/datasets.html')]),
    ('Tools', None, [('All calculators', '/tools/'),
                     ('Probabilistic Sharpe Ratio', '/tools/probabilistic-sharpe-ratio-calculator.html'),
                     ('Deflated Sharpe Ratio', '/tools/deflated-sharpe-ratio-calculator.html'),
                     ('Sharpe confidence and track record', '/tools/sharpe-ratio-confidence-calculator.html'),
                     ('Portfolio risk', '/tools/portfolio-risk-calculator.html'),
                     ('Position size', '/tools/position-size-calculator.html'),
                     ('Drawdown and recovery', '/tools/drawdown-recovery-calculator.html'),
                     ('Transaction costs', '/tools/transaction-cost-calculator.html')]),
    ('Research', None, [('Research library', '/papers.html'),
                        ('Does breadth predict returns?', '/learn/does-signal-breadth-predict-returns.html'),
                        ('How to verify quant code', '/learn/how-to-verify-a-quant-implementation.html'),
                        ('Reproducibility and code', '/reproducibility.html')]),
    ('Verification Reports', '/reports/', None),
    ('About', None, [('About QuantMedia', '/about.html'), ('Author', '/author/cemil-erturk.html'),
                     ('Methodology', '/methodology.html'), ('Editorial policy', '/editorial-policy.html'),
                     ('Contact', '/contact.html')]),
]


def asset(rel):
    """Asset URL with a content hash, so a changed file is never served stale."""
    with open(os.path.join(ROOT, rel), 'rb') as f:
        return f'/{rel}?v={hashlib.sha256(f.read().replace(bytes([13, 10]), bytes([10]))).hexdigest()[:8]}'


def css(*rels):
    """Stylesheets inlined into the page. Separate files cost a blocking round
    trip each and made the largest paint up to 0.7 s later on a slow phone."""
    text = ''
    for rel in rels:
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            text += f.read()
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    text = re.sub(r'\s*\n\s*', ' ', text)
    return '<style>' + re.sub(r'\s*([{};])\s*', r'\1', text).strip() + '</style>'


def url_of(slug):
    slug = slug.replace('\\', '/')
    if slug == 'index.html':
        return '/'
    return '/' + (slug[:-len('index.html')] if slug.endswith('/index.html') else slug)


def _a(label, href, here):
    cur = ' aria-current="page"' if href == here else ''
    return f'<a href="{href}"{cur}>{html.escape(label)}</a>'


def header(slug):
    here = url_of(slug)
    desk, mob = [], []
    for label, href, kids in NAV:
        if href:
            desk.append(_a(label, href, here))
            mob.append(_a(label, href, here))
            continue
        on = ' on' if any(h == here for _, h in kids) else ''
        mid = 'menu-' + label.lower()
        desk.append(f'<div class="q-dd{on}"><button type="button" aria-expanded="false" aria-controls="{mid}">{label}</button>'
                    f'<div class="q-menu" id="{mid}">' + ''.join(_a(a, b, here) for a, b in kids) + '</div></div>')
        mob.append(f'<p>{label}</p>' + ''.join(_a(a, b, here) for a, b in kids))
    sun = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
           '<circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>')
    glass = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
             '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>')
    bars = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
            '<path d="M3 6h18M3 12h18M3 18h18"/></svg>')
    return (
        '<!-- CHROME:HEADER:START -->\n<a class="q-skip" href="#content">Skip to content</a>\n'
        '<header class="site-header q-head"><div class="q-in">'
        '<a href="/" class="site-logo" aria-label="QuantMedia home"><img src="/logo.webp" alt="QuantMedia" width="57" height="38" fetchpriority="high"></a>'
        f'<nav class="q-nav" aria-label="Main">{"".join(desk)}</nav>'
        f'<div class="q-act"><a class="q-ico" href="/search.html" aria-label="Search the site">{glass}</a>'
        f'<button class="q-ico" id="qTheme" type="button" aria-label="Switch between dark and light">{sun}</button>'
        f'<button class="q-ico q-burger" id="hamburger" type="button" aria-label="Menu" aria-expanded="false" aria-controls="mobileNav">{bars}</button>'
        '</div></div></header>\n'
        f'<nav class="mobile-nav q-mob" id="mobileNav" aria-label="Mobile">{"".join(mob)}</nav>\n<!-- CHROME:HEADER:END -->')


def footer():
    cols = [
        ('Data', [('Daily signals', '/quantum-signals.html'), ('Signal Breadth', '/indices/signal-breadth.html'),
                  ('Sector Confluence', '/indices/sector-confluence.html'), ('Datasets', '/datasets.html')]),
        ('Tools', [('All calculators', '/tools/'), ('Probabilistic Sharpe', '/tools/probabilistic-sharpe-ratio-calculator.html'),
                   ('Portfolio risk', '/tools/portfolio-risk-calculator.html'), ('Transaction costs', '/tools/transaction-cost-calculator.html')]),
        ('Research', [('Library', '/papers.html'), ('Verification reports', '/reports/'), ('Reproducibility', '/reproducibility.html'),
                      ('Code on GitHub', K.GITHUB), ('Feed', '/feed.xml')]),
        ('QuantMedia', [('About', '/about.html'), ('Author', '/author/cemil-erturk.html'), ('Methodology', '/methodology.html'),
                        ('Editorial policy', '/editorial-policy.html'), ('Contact', '/contact.html'), ('Privacy', '/privacy.html')]),
    ]
    body = ''.join(f'<div><h2>{t}</h2>' + ''.join(f'<a href="{h}">{l}</a>' for l, h in links) + '</div>' for t, links in cols)
    return (
        '<!-- CHROME:FOOTER:START -->\n<footer class="q-foot"><div class="q-cols"><div><h2>QuantMedia</h2>'
        '<p>Independent quantitative finance research by Cemil Ertürk. Methods are run against inputs with a known answer, '
        'and what goes wrong is published with what goes right.</p>'
        '<p>For education and research. Nothing here is investment advice.</p></div>'
        f'{body}</div><div class="q-base">&copy; 2026&ndash;2027 QuantMedia. Not peer reviewed. Not affiliated with any fund, broker or exchange.</div></footer>\n'
        '<!-- CHROME:FOOTER:END -->')


def analytics(slug):
    ads = (f'\n<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={CLIENT}" crossorigin="anonymous"></script>'
           if slug in ADS_PAGES else '')
    regions = ','.join(f"'{r}'" for r in CONSENT_REGIONS)
    return (
        "<!-- CHROME:HEAD:START -->\n<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
        "gtag('consent','default',{ad_storage:'granted',ad_user_data:'granted',ad_personalization:'granted',analytics_storage:'granted'});"
        "gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',"
        f"region:[{regions}],wait_for_update:500}});"
        f"gtag('js',new Date());gtag('config','{GA}');</script>\n"
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>{ads}\n'
        '<link rel="alternate" type="application/atom+xml" title="QuantMedia research" href="/feed.xml">\n'
        f'{css("assets/site.css")}\n<script defer src="{asset("assets/site.js")}"></script>\n<!-- CHROME:HEAD:END -->')


OLD_HEAD = [
    r'<!-- CHROME:HEAD:START -->.*?<!-- CHROME:HEAD:END -->\n?',
    r'<script async src="https://www\.googletagmanager\.com/gtag/js[^>]*></script>\n?',
    r'<script>window\.dataLayer=.*?</script>\n?',
    r'<script>if\(/Googlebot.*?</script>\n?',
    r'<script async src="https://pagead2\.googlesyndication\.com[^>]*></script>\n?',
]
# Menu and theme handlers that lived in each page and now live in site.js. Whole
# script elements only: cutting lines out of a script can cut a function in half.
OLD_JS = r"<script>(?:(?!</script>).)*?function toggleMenu\(\)(?:(?!</script>).)*?</script>\n?"


def apply(text, slug):
    for pat in OLD_HEAD:
        text = re.sub(pat, '', text, flags=re.S)
    text = text.replace('</head>', analytics(slug) + '\n</head>', 1)
    head = header(slug)
    if '<!-- CHROME:HEADER:START -->' in text:
        text = re.sub(r'<!-- CHROME:HEADER:START -->.*?<!-- CHROME:HEADER:END -->', lambda m: head, text, flags=re.S)
    else:
        text = re.sub(r'<div class="mobile-nav".*?</div>\s*', '', text, count=1, flags=re.S)
        text = re.sub(r'<header class="site-header">.*?</header>', lambda m: head, text, count=1, flags=re.S)
    if '<!-- CHROME:FOOTER:START -->' in text:
        text = re.sub(r'<!-- CHROME:FOOTER:START -->.*?<!-- CHROME:FOOTER:END -->', lambda m: footer(), text, flags=re.S)
    else:
        text = re.sub(r'<footer\b.*?</footer>', lambda m: footer(), text, count=1, flags=re.S)
    if 'id="content"' not in text:
        text = re.sub(r'<main(?=[\s>])', '<main id="content"', text, count=1)
    if '<!-- CHROME:RELATED:START -->' in text:
        import page_content_site as PS
        rel = f'<div class="qm-sec">{PS.related(url_of(slug))}</div>'
        text = re.sub(r'<!-- CHROME:RELATED:START -->.*?<!-- CHROME:RELATED:END -->',
                      lambda m: f'<!-- CHROME:RELATED:START -->{rel}<!-- CHROME:RELATED:END -->', text, flags=re.S)
    text = re.sub(OLD_JS, '', text, flags=re.S)
    return text


def sync():
    changed = 0
    for path in glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True):
        slug = os.path.relpath(path, ROOT).replace('\\', '/')
        if slug.startswith('google'):
            continue
        with open(path, encoding='utf-8') as f:
            old = f.read()
        new = apply(old, slug)
        if new != old:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(new)
            changed += 1
    print(f'  navigation, footer and head tags: {changed} page(s) updated')


if __name__ == '__main__':
    sync()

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

import brand
import catalog as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT = 'ca-pub-7635577322319251'
GA = 'G-QX7WEBS0LK'
# preload+onload: a plain stylesheet link would block first paint on a
# third-party round trip. base.css holds local stand-ins with the same widths,
# so nothing moves when these arrive. <noscript> keeps them without scripting.
FONTS = ('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
         '&family=IBM+Plex+Sans:ital,wght@0,400..700;1,400&family=Source+Serif+4:opsz,wght@60,600&display=swap')

# The AdSense script loads only on pages with substantial content of their own.
# Never on error, search, contact, policy, identity or listing pages. By an
# owner decision, add pages here to widen it.
ADS_PAGES = {'index.html', 'quantum-signals.html', 'methodology.html',
             'paper-bid-ask-spread-dynamics.html', 'paper-hierarchical-risk-parity.html',
             'paper-probabilistic-sharpe-ratio.html', 'paper-slippage-latency-modeling.html',
             'paper-vpin-order-flow-toxicity.html'}

# Ad units, by place. Paste the unit ID from AdSense (ten digits) to switch a place
# on. Empty means nothing is rendered, not even a gap. The script above may still
# place ads by itself if Auto ads is on in the AdSense account.
AD_UNITS = {'home': '', 'article': '', 'tool': ''}


def ad(place, slug):
    """One labelled, fixed-height slot, or nothing. Called only between sections:
    never inside a form, a chart, a table or next to a control."""
    if os.environ.get('QM_AD_PREVIEW'):                      # layout tests only
        return '<aside class="q-ad" aria-label="Advertisement"><span>Advertisement</span><div class="box"></div></aside>'
    unit = AD_UNITS[place]
    if not unit or slug not in ADS_PAGES:
        return ''
    return (f'<aside class="q-ad" aria-label="Advertisement"><span>Advertisement</span><ins class="adsbygoogle" data-ad-client="{CLIENT}" '
            f'data-ad-slot="{unit}" data-ad-format="rectangle, horizontal" data-full-width-responsive="false"></ins></aside>')


def between_sections(html_text, block, share=.5):
    """Put `block` before the section heading nearest to `share` of the text."""
    at = [m.start() for m in re.finditer(r'<h2[ >]', html_text)][1:]
    if not block or len(at) < 3:
        return html_text
    k = min(at, key=lambda p: abs(p - share * len(html_text)))
    return html_text[:k] + block + html_text[k:]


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
                       *([('Weekly report', '/weekly/')] if K.of('weekly') else []),
                       ('Datasets and downloads', '/datasets.html')]),
    ('Tools', None, [('All calculators', '/tools/'),
                     ('Monte Carlo simulator', '/tools/monte-carlo-trading-simulator.html'),
                     ('Portfolio backtest', '/tools/portfolio-backtest-simulator.html'),
                     ('Risk of ruin', '/tools/risk-of-ruin-calculator.html'),
                     ('Kelly criterion', '/tools/kelly-criterion-calculator.html'),
                     ('Position size', '/tools/position-size-calculator.html'),
                     ('Backtest overfitting', '/tools/backtest-overfitting-calculator.html'),
                     ('Deflated Sharpe Ratio', '/tools/deflated-sharpe-ratio-calculator.html'),
                     ('Portfolio risk', '/tools/portfolio-risk-calculator.html')]),
    ('Research', None, [('Research library', '/papers.html'),
                        ('Topic guides', '/topics/'),
                        ('Technical analysis against random entry', '/learn/technical-analysis-vs-random-entry.html'),
                        ('Does RSI still work?', '/learn/does-rsi-still-work.html'),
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
    ico = lambda cls, d: f'<svg{cls} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">{d}</svg>'
    sun = (ico(' class="su"', '<circle cx="12" cy="12" r="4.5"/><path d="M12 1.5v2.5M12 20v2.5M4.6 4.6l1.8 1.8M17.6 17.6l1.8 1.8M1.5 12H4M20 12h2.5M4.6 19.4l1.8-1.8M17.6 6.4l1.8-1.8"/>')
           + ico(' class="mo"', '<path d="M20.5 14.2A8.6 8.6 0 0 1 9.8 3.5a8.6 8.6 0 1 0 10.7 10.7z"/>'))
    glass = ico('', '<circle cx="11" cy="11" r="7"/><path d="m20.5 20.5-4.4-4.4"/>')
    bars = ico('', '<path d="M3 6.5h18M3 12h18M3 17.5h18"/>')
    return (
        '<!-- CHROME:HEADER:START -->\n<a class="q-skip" href="#content">Skip to content</a>\n'
        '<header class="site-header q-head"><div class="q-in">'
        f'<a href="/" class="site-logo" aria-label="QuantMedia home">{brand.lockup(40)}</a>'
        f'<nav class="q-nav" aria-label="Main">{"".join(desk)}</nav>'
        f'<div class="q-act"><a class="q-ico" href="/search.html" aria-label="Search the site">{glass}</a>'
        f'<button class="q-ico" id="qTheme" type="button" aria-label="Switch between dark and light">{sun}</button>'
        f'<button class="q-ico q-burger" id="hamburger" type="button" aria-label="Menu" aria-expanded="false" aria-controls="mobileNav">{bars}</button>'
        '</div></div></header>\n'
        f'<nav class="mobile-nav q-mob" id="mobileNav" aria-label="Mobile">{"".join(mob)}</nav>\n<!-- CHROME:HEADER:END -->')


def footer():
    cols = [
        ('Data', [('Daily signals', '/quantum-signals.html'), ('Signal Breadth', '/indices/signal-breadth.html'),
                  ('Sector Confluence', '/indices/sector-confluence.html'),
                  *([('Weekly report', '/weekly/')] if K.of('weekly') else []), ('Datasets', '/datasets.html')]),
        ('Tools', [('All calculators', '/tools/'), ('Monte Carlo simulator', '/tools/monte-carlo-trading-simulator.html'),
                   ('Portfolio risk', '/tools/portfolio-risk-calculator.html'), ('Transaction costs', '/tools/transaction-cost-calculator.html')]),
        ('Research', [('Library', '/papers.html'), ('Topic guides', '/topics/'), ('Verification reports', '/reports/'), ('Reproducibility', '/reproducibility.html'),
                      ('Code on GitHub', K.GITHUB), ('Feed', '/feed.xml')]),
        ('QuantMedia', [('About', '/about.html'), ('Author', '/author/cemil-erturk.html'), ('Methodology', '/methodology.html'),
                        ('Editorial policy', '/editorial-policy.html'), ('Contact', '/contact.html'), ('Privacy', '/privacy.html')]),
    ]
    body = ''.join(f'<div><h2>{t}</h2>' + ''.join(f'<a href="{h}">{l}</a>' for l, h in links) + '</div>' for t, links in cols)
    return (
        '<!-- CHROME:FOOTER:START -->\n<footer class="q-foot"><div class="q-cols2"><div>' + brand.lockup(46) +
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
        "<!-- CHROME:HEAD:START -->\n<script>document.documentElement.classList.add('js');window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
        "gtag('consent','default',{ad_storage:'granted',ad_user_data:'granted',ad_personalization:'granted',analytics_storage:'granted'});"
        "gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',"
        f"region:[{regions}],wait_for_update:500}});"
        f"gtag('js',new Date());(function(){{var u=new URL(location.href);u.hash='';u.searchParams.delete('q');gtag('set',{{page_location:u.href}});gtag('config','{GA}',{{page_location:u.href}});}})();</script>\n"
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>{ads}\n'
        '<link rel="alternate" type="application/atom+xml" title="QuantMedia research" href="/feed.xml">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        f'<link rel="preload" as="style" href="{FONTS}" onload="this.onload=null;this.rel=\'stylesheet\'">\n<noscript><link rel="stylesheet" href="{FONTS}"></noscript>\n'
        f'{css("assets/base.css", "assets/site.css")}\n<script defer src="{asset("assets/site.js")}"></script>\n<!-- CHROME:HEAD:END -->')


OLD_HEAD = [
    r'<!-- CHROME:HEAD:START -->.*?<!-- CHROME:HEAD:END -->\n?',
    r'<script async src="https://www\.googletagmanager\.com/gtag/js[^>]*></script>\n?',
    r'<script>window\.dataLayer=.*?</script>\n?',
    r'<script>if\(/Googlebot.*?</script>\n?',
    r'<script async src="https://pagead2\.googlesyndication\.com[^>]*></script>\n?',
    # Styles and fonts each page used to carry for itself.
    r'<style>.*?</style>\n?',
    r'<link rel="(?:preload|preconnect)"[^>]*fonts\.(?:googleapis|gstatic)[^>]*>\n?',
    r'<noscript><link rel="stylesheet" href="https://fonts[^>]*></noscript>\n?',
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
    import page_content_site as PS
    def part(name, make):
        nonlocal text
        if f'<!-- CHROME:{name}:START -->' in text:
            inner = make()
            text = re.sub(rf'<!-- CHROME:{name}:START -->.*?<!-- CHROME:{name}:END -->',
                          lambda m: f'<!-- CHROME:{name}:START -->{inner}<!-- CHROME:{name}:END -->', text, flags=re.S)
    part('RELATED', lambda: f'<div class="qm-sec">{PS.related(url_of(slug))}</div>')
    if slug.startswith('paper-') and '<!-- CHROME:AD:START -->' not in text:
        a, b = text.index('<main'), text.index('</main>')
        text = text[:a] + between_sections(text[a:b], '<!-- CHROME:AD:START --><!-- CHROME:AD:END -->') + text[b:]
    part('AD', lambda: ad('article', slug))
    card = f'assets/cards/{slug[:-5]}.jpg'
    if slug.startswith('paper-') and os.path.exists(os.path.join(ROOT, card)):      # the generated pages get theirs in build_pages.py
        url = 'https://quantmedia.io/' + card
        text = re.sub(r'(property="og:image" content=")[^"]*', rf'\g<1>{url}', text)
        if f'"image": "{url}"' not in text:
            text = re.sub(r'("@type":\s*"(?:Scholarly)?Article",)', rf'\1\n  "image": "{url}",', text, count=1)
    part('ART', lambda: PS.picture(K.BY_URL[url_of(slug)], lead=True))
    part('KIND', lambda: PS.kind_link(K.BY_URL[url_of(slug)]))
    if '<!-- CHROME:TOC:START -->' in text:
        a, b = text.index('<main'), text.index('</main>')
        body, heads = anchor(text[a:b])
        text = text[:a] + body + text[b:]
        part('TOC', lambda: toc(heads))
    text = re.sub(OLD_JS, '', text, flags=re.S)
    return text


def anchor(body):
    """Give every h2 an id. Returns the text and the (id, title) pairs."""
    heads, seen = [], set()
    def one(m):
        attrs, inner = m.group(1), m.group(2)
        title = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', inner)).split())
        have = re.search(r'\bid="([^"]+)"', attrs)
        i = have.group(1) if have else 's-' + '-'.join(re.findall(r'[a-z0-9]+', title.lower())[:7])
        while i in seen:
            i += '-2'
        seen.add(i)
        heads.append((i, title))
        return m.group(0) if have else f'<h2{attrs} id="{i}">{inner}</h2>'
    return re.sub(r'<h2([^>]*)>(.*?)</h2>', one, body, flags=re.S), heads


def toc(heads):
    """Contents list. site.js opens it where there is room for a side column."""
    return ('<details class="q-toc"><summary>On this page</summary><ol>'
            + ''.join(f'<li><a href="#{i}">{html.escape(h)}</a></li>' for i, h in heads) + '</ol></details>')


def sync():
    changed = 0
    for path in glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True):
        slug = os.path.relpath(path, ROOT).replace('\\', '/')
        if slug.startswith(('google', 'embed/', 'private/')):      # embeds carry no menus and no analytics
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

"""The record at the end of every generated research page: what was measured, on
what, when, and how to cite it. Plain HTML, readable without scripts."""
import html
import re

import catalog as K

SITE = 'https://quantmedia.io'
MONTHS = 'January February March April May June July August September October November December'.split()

# Facts that are not in the catalog. Every one can be found in the page or its package.
FACTS = {
    '/learn/monte-carlo-trading-drawdown-position-sizing.html': dict(
        q='How do win rate, payoff, costs, size, time and the order of trades change the risk of a trading account with a known edge?', data='Synthetic trades and accounts. No market data',
        sample='44 scenarios of 100,000 paths, two lists of ten trades, 30 clustered histories of 1,000 trades', run='2 January 2027, seed 20270102, numpy 2.4.6', limit='Simple models of wins, losses and clustering. Not evidence about any market'),
    '/learn/does-rsi-still-work.html': dict(
        q='Does buying US industries on an oversold RSI beat holding the same exposure all the time?', data='49 US industry portfolios, daily, CRSP via the Kenneth R. French Data Library. No survivorship bias',
        sample='6,748 trading days, 3 January 2000 to 30 October 2026 (test); 7,582 days from 1970 (development)', run='2 January 2027', limit='Industry portfolios, not single stocks. Two settings of one indicator'),
    '/learn/moving-average-crossover-failure-rate.html': dict(
        q='What share of moving average crossover trades loses money, and does the timing pay?', data='49 US industry portfolios, daily, CRSP via the Kenneth R. French Data Library. No survivorship bias',
        sample='12,812 completed trades, 2000 to October 2026', run='2 January 2027', limit='Trades in different industries happen together and are not independent'),
    '/learn/technical-analysis-vs-random-entry.html': dict(
        q='Do twelve textbook trading rules time the market better than random entry?', data='49 US industry portfolios, daily, CRSP via the Kenneth R. French Data Library. No survivorship bias',
        sample='6,748 trading days, 2000 to October 2026; 1,000 random versions of each rule', run='2 January 2027', limit='Twelve rules on closing prices. Gains below about 1.5 points a year could be missed'),
    '/learn/does-signal-breadth-predict-returns.html': dict(
        q='Does the Signal Breadth Index relate to later S&P 500 returns?', data='Signal Breadth as published by this site; S&P 500 closing levels from Yahoo Finance',
        sample='85 registered daily readings, 17 August to December 2026', run='1 January 2027, registered 15 September 2026', limit='Short, strongly autocorrelated series'),
    '/learn/signal-breadth-twenty-days.html': dict(q='What can twenty readings of a new index support?', data='Signal Breadth as published by this site', sample='20 daily readings from 17 August 2026', run='September 2026', limit='A description and a protocol, not a test'),
    '/learn/signal-anatomy-30-checks.html': dict(q='How many independent things do 30 technical checks measure?', data='Daily bars of the 180 scanned stocks, Yahoo Finance', sample='17,184 stock-days, August to December 2026', run='1 January 2027', limit='One list of stocks over 96 sessions'),
    '/learn/dsr-trials-experiment.html': dict(q='How often does the Deflated Sharpe Ratio pass a strategy with no skill, and miss one with skill?', data='Simulated returns, fixed seeds', sample='See the tables for the number of repetitions per setting', run='September 2026', limit='Normal, independent returns'),
    '/learn/psr-uncertainty-at-n-24.html': dict(q='How far can a Probabilistic Sharpe Ratio from 24 observations be trusted?', data='Simulated returns with known moments, fixed seeds', sample='24 observations per draw', run='September 2026', limit='One family of distributions'),
    '/learn/hrp-drift-anatomy.html': dict(q='Why does minimum variance deliver more risk than it promises?', data='Simulated 20-asset panel with a known covariance matrix', sample='50 seeds', run='September 2026', limit='Synthetic data: shows the mechanism, not the size in real markets'),
    '/learn/vpin-classifier-noise-floor.html': dict(q='Why do two trade classifiers give different VPIN on the same trades?', data='Simulated trade tape', sample='20,000 trades', run='September 2026', limit='No real trade data was available'),
    '/learn/degenerate-inputs.html': dict(q='What do the implementations return when the answer is obvious?', data='26 constructed inputs', sample='26 cases', run='September 2026', limit='Checks code, not markets'),
}


def nice(iso):
    return f'{int(iso[8:10])} {MONTHS[int(iso[5:7]) - 1]} {iso[:4]}'


def plain(t):
    return html.unescape(re.sub(r'<[^>]+>', '', t))


def key(i):
    words = [w for w in re.findall(r'[a-z0-9]+', plain(i['title']).lower()) if w not in ('the', 'a', 'of', 'in', 'is', 'what', 'how', 'does', 'do', 'and', 'vs', 'at', 'to', 'us')]
    return f'erturk{i["published"][:4]}{"".join(words[:2])}'


def citation(i):
    return f'Ertürk, C. ({i["published"][:4]}). {plain(i["title"]).rstrip("?")}{"?" if plain(i["title"]).endswith("?") else "."} QuantMedia. {SITE}{i["url"]}'


def bibtex(i):
    return (f'@misc{{{key(i)},\n  author       = {{Ert{{\\"u}}rk, Cemil}},\n  title        = {{{plain(i["title"]).replace("&", chr(92) + "&")}}},\n  year         = {{{i["published"][:4]}}},\n  month        = {{{MONTHS[int(i["published"][5:7]) - 1][:3].lower()}}},\n'
            f'  howpublished = {{QuantMedia}},\n  url          = {{{SITE}{i["url"]}}},\n  note         = {{Revised {i["revised"]}. Not peer reviewed}}\n}}')


def record(i):
    f = FACTS.get(i['url'], {})
    rows = [(a, f[k]) for a, k in (('Question', 'q'), ('Data', 'data'), ('Sample', 'sample'), ('Calculated', 'run'), ('Main limit', 'limit')) if k in f]
    rows += [('Published', nice(i['published']) + (f', revised {nice(i["revised"])}' if i['revised'] != i['published'] else ''))]
    if i['code']:
        rows.append(('Code and results', f'<a href="{K.GITHUB}/{i["code"]}">{i["code"]}</a>' + (f', {i["tests"]} tests' if i['tests'] else '')))
    rows += [('Review', 'Independent research by <a href="/author/cemil-erturk.html">Cemil Ertürk</a>. Not peer reviewed. <a href="/editorial-policy.html#corrections">Corrections</a> are published'),
             ('Permanent address', f'<a href="{i["url"]}">{SITE}{i["url"]}</a>')]
    escaped = ('Question', 'Data', 'Sample', 'Calculated', 'Main limit')
    facts = ''.join(f'<dt>{a}</dt><dd>{html.escape(b) if a in escaped else b}</dd>' for a, b in rows)
    return f'''
  <section class="qm-record" id="record">
    <h2>{"Study record" if f else "About this page"}</h2>
    <dl>{facts}</dl>
    <div class="qm-cite"><h3 id="cite">How to cite</h3>
      <pre class="plain" id="cite-text">{html.escape(citation(i))}</pre>
      <pre id="cite-bib">{html.escape(bibtex(i))}</pre>
      <div class="q-btns"><button class="q-btn alt" type="button" data-copy="cite-text" data-track="research_citation_copied">Copy citation</button><button class="q-btn alt" type="button" data-copy="cite-bib" data-track="research_citation_copied">Copy BibTeX</button></div>
    </div>
  </section>'''

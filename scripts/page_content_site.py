"""Bodies of the pages that describe or list the site. Counts and lists come from
catalog.py; engine parameters from qm_config.py. Nothing here is typed twice."""
import csv
import html
import json
import os

import catalog as K
import icons
import qm_config as C
from tool_pages import table

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = C.ENGINE
esc = lambda s: html.escape(str(s), quote=True)
MONTHS = 'January February March April May June July August September October November December'.split()


def nice(iso):
    return f'{int(iso[8:10])} {MONTHS[int(iso[5:7]) - 1]} {iso[:4]}'


def region(name, placeholder=''):
    return f'<!-- QM:{name}:START -->{placeholder}<!-- QM:{name}:END -->'


def dates(i):
    return nice(i['published']) + (f', revised {nice(i["revised"])}' if i['revised'] != i['published'] else '')


def evidence(i):
    """What backs a piece: tests on the linked code, or its absence."""
    if i['kind'] in ('tool', 'index', 'site'):
        return ''
    if i['tests']:
        return f' &middot; code with {i["tests"]} tests'
    return ' &middot; code' if i['code'] else ''


# One plate per piece, drawn by make_art.py. The text describes the picture; it is
# an illustration, never a result.
ART = {
    '/learn/monte-carlo-trading-drawdown-position-sizing.html': ('monte-carlo', 'Lines falling through a triangle of pins into a heap, one of them in green'),
    '/learn/technical-analysis-vs-random-entry.html': ('random-entry', 'Rows of the same bar pattern, each slid sideways by a different amount, one row in white'),
    '/learn/does-rsi-still-work.html': ('rsi-swing', 'A pendulum drawn at many points of its swing, the two ends in green'),
    '/learn/moving-average-crossover-failure-rate.html': ('crossover', 'A green line winding around a white one, each crossing marked with a ring'),
    '/learn/does-signal-breadth-predict-returns.html': ('breadth-predict', 'Many threads rise together, then break into scattered dots beyond a vertical line'),
    '/learn/signal-breadth-twenty-days.html': ('breadth-twenty', 'Eighty-five small discs in rows, the first twenty filled'),
    '/learn/signal-anatomy-30-checks.html': ('signal-anatomy', 'Thirty strands gathering into nine cords'),
    '/learn/dsr-trials-experiment.html': ('dsr-trials', 'A field of identical overlapping fans, one of them picked out in white'),
    '/learn/psr-uncertainty-at-n-24.html': ('psr-uncertainty', 'Twenty-four points inside many uneven rings'),
    '/learn/hrp-drift-anatomy.html': ('hrp-drift', 'Nested squares, each turned a little further than the last'),
    '/learn/vpin-classifier-noise-floor.html': ('vpin-noise', 'Two lattices of dots, slightly turned, making a new pattern where they overlap'),
    '/learn/degenerate-inputs.html': ('degenerate', 'A chequered field twisting into a single point'),
    '/learn/how-to-verify-a-quant-implementation.html': ('verify', 'Ruled lines, out of step inside a circle'),
    '/paper-vpin-order-flow-toxicity.html': ('vpin', 'Flow lines bending around four equal discs'),
    '/paper-hierarchical-risk-parity.html': ('hrp', 'A field divided again and again into hatched rectangles, one branch in green'),
    '/paper-probabilistic-sharpe-ratio.html': ('psr', 'A hill drawn in contour lines, bright beyond a threshold'),
    '/paper-bid-ask-spread-dynamics.html': ('spread', 'A solid wall and a ruled wall, with a gap between them that widens and narrows'),
    '/paper-slippage-latency-modeling.html': ('slippage', 'Rings spreading from a source that keeps moving'),
    '/reports/vpin-example.html': ('report-vpin', 'An engraved rosette, as on a certificate'),
    '/reports/hrp-example.html': ('report-hrp', 'A circle whose chords trace a heart-shaped curve'),
    '/reports/psr-worked-example.html': ('report-psr', 'Crossing waves, like the border of a banknote'),
}


def picture(i, lead=False, sizes='(max-width:700px) 345px, (max-width:960px) 92vw, 560px'):
    """The plate for a piece, or nothing. Fixed dimensions, so the page never jumps."""
    if i['url'] not in ART:
        return ''
    name, alt = ART[i['url']]
    img = (f'<picture><source type="image/avif" srcset="/assets/art/{name}-320.avif 320w, /assets/art/{name}-640.avif 640w, /assets/art/{name}-1280.avif 1280w" sizes="{sizes}">'
           f'<img src="/assets/art/{name}-640.webp" width="1280" height="720" alt="{esc("Illustration: " + alt[0].lower() + alt[1:]) if lead else ""}" '
           + ('fetchpriority="high"' if lead else 'loading="lazy"') + ' decoding="async"></picture>')
    if lead:
        return f'<div><div class="pic">{img}</div><p class="q-artnote">Illustration, drawn from equations. It shows no data.</p></div>'
    return f'<span class="pic">{img}</span>'


def kind_link(i):
    return f'<a class="q-kind k-{i["kind"]}" href="/papers.html#{i["kind"]}">{icons.kind(i["kind"])}{K.KINDS[i["kind"]][0]}</a>'


def meta(i):
    return f'<div class="m">{dates(i)}{evidence(i)}</div>'


def story(i, cls='', sizes='200px'):
    return (f'<article class="story {cls}">{picture(i, sizes=sizes)}<span class="q-kind k-{i["kind"]}">{icons.kind(i["kind"])}{K.KINDS[i["kind"]][0]}</span>'
            f'<h3><a href="{i["url"]}">{esc(i["title"])}</a></h3><p>{esc(i["summary"])}</p>{meta(i)}</article>')


def listing(items):
    return '<ul class="q-list">' + ''.join(
        f'<li data-topics="{" ".join(i["topics"])}"' + (' class="pix">' if i['url'] in ART else '>') + picture(i, sizes='150px')
        + f'<h3><a href="{i["url"]}">{esc(i["title"])}</a></h3><p>{esc(i["summary"])}</p>{meta(i)}</li>' for i in items) + '</ul>'


def instruments(items):
    """Calculators as a compact index, each with its own symbol."""
    return '<ul class="q-inst">' + ''.join(
        f'<li>{icons.tool(i["url"])}<h3><a href="{i["url"]}">{esc(i["title"])}</a></h3><p>{esc(i["summary"])}</p></li>' for i in items) + '</ul>'


AUTHOR = ('<div class="q-author"><div><b><a href="/author/cemil-erturk.html">Cemil Ertürk</a></b>'
          '<p>Independent quantitative researcher and engineer. Writes the research and builds the data pipeline behind QuantMedia.</p></div></div>')


def related(url, n=4):
    items = K.related(url, n)
    if not items:
        return ''
    g = K.guide(url)
    lead = f'<p class="q-guide">Part of the guide to <a href="{g["url"]}">{esc(g["title"][0].lower() + g["title"][1:])}</a>.</p>' if g else ''
    return ((AUTHOR if K.BY_URL[url]['kind'] in K.RESEARCH else '') + '<h2>Related</h2>' + lead + '<ul class="qm-related">' + ''.join(
        f'<li><a href="{i["url"]}">{esc(i["title"])}</a><span>{esc(i["summary"])}</span></li>' for i in items) + '</ul>')


def newest(items):
    return sorted(items, key=lambda i: (i['published'], i['kind'] == 'study'), reverse=True)


def audit_counts():
    with open(os.path.join(ROOT, 'quantmedia-research', 'breadth-predictive-test', 'outputs', 'summary.json'), encoding='utf-8') as f:
        s = json.load(f)['sample']
    c = s['status_counts']
    return c['prior_bar'] + c['partial'] + c['intraday'], s['published']


# ---- home --------------------------------------------------------------------
def home():
    wrong, published = audit_counts()
    tests = sum(K.packages().values())
    research = [K.BY_URL[u] for u in ('/learn/technical-analysis-vs-random-entry.html', '/learn/monte-carlo-trading-drawdown-position-sizing.html', '/learn/does-rsi-still-work.html', '/learn/does-signal-breadth-predict-returns.html')]
    kinds = ''.join(f'<li class="k-{k}">{icons.kind(k)}<a href="/papers.html#{k}">{K.KINDS[k][0]}</a><span>{K.count(k)} published. {K.KINDS[k][1]}</span></li>' for k in K.RESEARCH)
    return f'''
  <section class="q-hero"><div>
  <p class="q-eyebrow">Independent quantitative finance research</p>
  <h1><span>Understand the method.</span> <span>Run the numbers.</span></h1>
  <p class="qm-lede">Quantitative finance you can check. We run published methods against inputs with a known answer, study our own daily market data, and share the code, the files and the mistakes.</p>
  <div class="q-btns"><a class="q-btn" href="/tools/">Open the calculators</a><a class="q-btn alt" href="/learn/technical-analysis-vs-random-entry.html">Read the latest study</a></div>
  </div>
{region('HOME_BREADTH')}
  </section>

  <section class="q-close"><h2>After the latest close</h2>
{region('HOME_SESSION')}
  <p>Every trading day we score {E['universe_count']} liquid US stocks on {E['n_signals']} technical checks and publish what comes out: the <a href="/quantum-signals.html">full list</a>, the <a href="/indices/signal-breadth.html">share that qualify</a>,
  and the <a href="/indices/sector-confluence.html">sector averages</a>, with <a href="/datasets.html">downloads</a>. It describes the market&rsquo;s recent past. We tested whether it says anything about the future, and the answer is below.</p></section>

  <section class="q-sec"><div class="q-sh"><h2>Research with the code and the data behind it</h2><a href="/papers.html">Research library</a></div>
  <div class="q-lead">{story(research[0], 'big', '(max-width:700px) 345px, (max-width:960px) 92vw, 610px')}<div class="stack">{"".join(story(i) for i in research[1:])}</div></div></section>

  <section class="q-sec"><div class="q-sh"><h2>{K.words(K.count('tool')).capitalize()} calculators that show their working</h2><a href="/tools/">All calculators</a></div>
  <p class="q-sub">Each one prints every intermediate step, explains what the answer does not cover, and is tested against values computed separately in Python.</p>
{instruments([K.BY_URL[f'/tools/{s}.html'] for s in ('monte-carlo-trading-simulator', 'portfolio-backtest-simulator', 'risk-of-ruin-calculator', 'backtest-overfitting-calculator', 'kelly-criterion-calculator', 'deflated-sharpe-ratio-calculator', 'position-size-calculator', 'correlation-matrix-calculator')])}</section>

  <!-- AD -->
  <section class="q-sec"><div class="q-sh"><h2>Start with a question</h2><a href="/topics/">All guides</a></div>
  <ul class="q-shelf q-guides">{''.join(f'<li><a href="{i["url"]}">{esc(i["title"])}</a><span>{esc(i["summary"])}</span></li>' for i in K.of('topic'))}</ul></section>

  <section class="q-band"><div class="q-sh"><h2>We publish what goes wrong</h2></div>
  <p class="q-sub">Most finance sites show you results. We also show you the mistakes, because that is how you can judge the rest.</p>
  <ul class="q-three">
    <li><strong>{wrong} of our own {published} daily readings had been scored on the wrong prices.</strong> We found it while running a study on them, fixed the cause and <a href="/indices/signal-breadth.html#audit">marked every one</a>.</li>
    <li><strong>Our September test was too easy to pass.</strong> At one horizon it would raise a false alarm 12% of the time instead of 5%. <a href="/learn/does-signal-breadth-predict-returns.html">The study says so</a> and registers a stricter one.</li>
    <li><strong>{K.words(K.defects()).capitalize()} defects in our VPIN, risk parity and Sharpe ratio work</strong> are written up in the <a href="/reports/">verification reports</a>, each with the test that now guards against it.</li>
  </ul></section>

  <section class="q-sec"><div class="q-sh"><h2>The library</h2></div>
  <p class="q-sub">{sum(K.count(k) for k in K.RESEARCH)} pieces so far. The code behind them is public, with {tests} automated tests across {K.words(len(K.packages()))} packages.</p>
  <ul class="q-shelf">{kinds}</ul></section>

  <section class="q-news"><h2 id="newsletter">Hear about new work</h2>
  <p>New research appears in the <a href="/feed.xml">feed</a>, which any feed reader can follow. To hear by email instead,
  <a href="mailto:contact@quantmedia.io?subject=Research%20updates" data-track="newsletter_signup">write to contact@quantmedia.io</a> with the subject &ldquo;Research updates&rdquo;, and we will write when something new is published. There is no schedule and no daily mail.</p></section>
'''


# ---- library, tools, search --------------------------------------------------
TOPICS = [('rules', 'Trading rules'), ('risk', 'Risk'), ('sharpe', 'Sharpe ratios'), ('overfitting', 'Overfitting'), ('portfolio', 'Portfolios'), ('breadth', 'Market breadth'), ('signals', 'Signals'),
          ('microstructure', 'Microstructure'), ('execution', 'Trading costs'), ('statistics', 'Statistics'), ('verification', 'Verification')]


def library():
    parts = []
    for k in K.RESEARCH:
        items = newest(K.of(k))
        parts.append(f'<section data-kind="{k}"><div class="q-libh k-{k}">{icons.kind(k)}<h2 id="{k}">{K.KINDS[k][0]} <span class="q-tag">{len(items)}</span></h2><p>{K.KINDS[k][1]}</p></div><div class="q-two">{listing(items)}</div></section>')
    n = sum(K.count(k) for k in K.RESEARCH)
    kinds = ''.join(f'<a class="q-chip k-{k}" href="#{k}">{icons.kind(k)}<i>{K.count(k)}</i> {K.KINDS[k][0]}</a>' for k in K.RESEARCH)
    used = {x for i in K.of(*K.RESEARCH) for x in i['topics']}
    topics = ''.join(f'<button class="q-chip" type="button" aria-pressed="false" data-topic="{s}">{name}</button>' for s, name in TOPICS if s in used)
    return f'''
  <p class="qm-lede">{n} pieces in {K.words(len(K.RESEARCH))} groups. Studies and experiments contain results computed here, with code. Notes and explainers cover published methods and cite the original papers.
  Everything is free to read, nothing is peer reviewed, and each page says what it does not show.</p>
  <p class="q-sub" style="margin:12px 0 30px">Looking for something to use? See the <a href="/tools/">{K.words(K.count('tool'))} calculators</a> and the <a href="/datasets.html">datasets</a>. To run the code, start with <a href="/reproducibility.html">reproducibility</a>.</p>
  <div class="q-find" id="libFind">
    <nav aria-label="Kinds of research"><p class="lab">Jump to a kind</p><div class="q-chips">{kinds}</div></nav>
    <div data-topics-bar><p class="lab" id="topicLab">Show one topic</p><div class="q-chips" role="group" aria-labelledby="topicLab"><button class="q-chip" type="button" aria-pressed="true" data-topic="">All topics</button>{topics}</div></div>
    <p class="q-status" role="status" hidden></p>
  </div>
{"".join(parts)}
'''


def tools_hub():
    groups = [
        ('Simulate a strategy', 'What the same edge could have produced, and what a portfolio did produce.', ['monte-carlo-trading-simulator', 'portfolio-backtest-simulator']),
        ('How much should I risk?', 'Start with expectancy: without an edge no size works. Then look at ruin and Kelly for the limit, and position size for the order.',
         ['trading-expectancy-calculator', 'risk-of-ruin-calculator', 'kelly-criterion-calculator', 'position-size-calculator']),
        ('Is this backtest real?', 'Use the first if you kept the results of every version, the second if you know only how many you tried, the third if you have one return series.',
         ['backtest-overfitting-calculator', 'deflated-sharpe-ratio-calculator', 'strategy-robustness-analyzer', 'probabilistic-sharpe-ratio-calculator', 'sharpe-ratio-confidence-calculator']),
        ('What is in my portfolio?', 'Which holdings move together, and which one carries the risk.', ['correlation-matrix-calculator', 'portfolio-risk-calculator']),
        ('Measure a return series', 'From a list of returns or values.', ['cagr-calculator', 'rolling-returns-calculator', 'sortino-ratio-calculator', 'drawdown-recovery-calculator']),
        ('Does it survive trading?', 'What is left of a backtest after the market charges for it.', ['transaction-cost-calculator'])]
    assert sorted(x for *_, g in groups for x in g) == sorted(i['url'][7:-5] for i in K.of('tool'))
    body = ''.join(f'<section class="q-sec"><div class="q-sh"><h2>{t}</h2></div><p class="q-sub">{d}</p>' + instruments([K.BY_URL[f'/tools/{s}.html'] for s in slugs]) + '</section>' for t, d, slugs in groups)
    return f'''
  <p class="qm-lede">{K.words(K.count('tool')).capitalize()} free calculators for checking a strategy before you trust it. They run in your browser, need no account and send your numbers nowhere.</p>
{body}
<!-- cols -->
  <h2>How they are checked</h2>
  <ul>
    <li><strong>Against a second implementation.</strong> Expected values are computed in Python, using different methods where possible: a direct search instead of a formula for the minimum track record, every possible sequence counted for losing runs, full matrix algebra for portfolio risk.</li>
    <li><strong>Against every possible outcome.</strong> The trading simulator and the ruin calculator are compared with small cases in which every sequence of trades is listed and counted.</li>
    <li><strong>Against known answers.</strong> Perfectly correlated assets must show no diversification. A strategy traded at its break-even turnover must earn exactly zero.</li>
    <li><strong>Against bad input.</strong> Impossible values, such as a kurtosis below its mathematical minimum or correlations that contradict each other, get an explanation instead of a number.</li>
  </ul>
  <p>The <a href="https://github.com/certurk23/certurk23.github.io/blob/main/assets/qm-math.js">formulas</a>, <a href="https://github.com/certurk23/certurk23.github.io/tree/main/scripts">tests</a> and
  <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/tool_references.py">reference values</a> are public. The tools are for education and research, not investment advice. To put one on your own website, see <a href="/tools/embed.html">embedding</a>.</p>
'''


SEARCH = '''
  <div class="q-f" style="max-width:560px"><label for="q">Search research, tools and data</label><input type="search" id="q" autocomplete="off"></div>
  <p class="q-status" id="qn" role="status"></p>
  <ul class="q-list" id="qr"></ul>
  <noscript><p>Search needs JavaScript. The <a href="/papers.html">research library</a> and the <a href="/tools/">calculators</a> list everything.</p></noscript>
  <script>
  (function(){
    var box=document.getElementById('q'),out=document.getElementById('qr'),note=document.getElementById('qn'),items=null,wait;
    function el(t,s){var e=document.createElement(t);e.textContent=s;return e;}
    function run(){
      if(!items)return;
      var q=box.value.trim().toLowerCase(),w=q.split(/\\s+/).filter(Boolean),hits=[];
      if(q)items.forEach(function(i){
        var t=i.t.toLowerCase(),s=i.s.toLowerCase(),score=0;
        var ok=w.every(function(x){var h=0;if(t.indexOf(x)>-1)h+=6;if(i.k.indexOf(x)>-1)h+=3;if(s.indexOf(x)>-1)h+=2;if(i.x.indexOf(x)>-1)h+=1;score+=h;return h>0;});
        if(ok)hits.push([score,i]);
      });
      hits.sort(function(a,b){return b[0]-a[0];});
      out.textContent='';
      (q?hits.map(function(h){return h[1];}):[]).forEach(function(i){
        var li=document.createElement('li'),h=document.createElement('h2'),a=el('a',i.t);a.href=i.u;h.appendChild(a);li.appendChild(h);li.appendChild(el('p',i.s));var m=el('div',i.c);m.className='m';li.appendChild(m);out.appendChild(li);
      });
      note.textContent=!q?items.length+' pages indexed.':hits.length?hits.length+(hits.length===1?' result':' results'):'Nothing matches \\u201c'+box.value.trim()+'\\u201d. Try one word, such as Sharpe, breadth or slippage.';
      try{history.replaceState(null,'',location.pathname+(q?'#q='+encodeURIComponent(box.value.trim()):''));}catch(e){}
      clearTimeout(wait);if(q)wait=setTimeout(function(){if(window.QMSite)window.QMSite.track('internal_search',{results:hits.length?hits.length>5?'6 or more':'1 to 5':'none'});},1500);
    }
    box.value=new URLSearchParams(location.hash.slice(1)).get('q')||new URLSearchParams(location.search).get('q')||'';
    fetch('/assets/search-index.json').then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){items=d;run();}).catch(function(){note.textContent='The search index did not load. Reload the page, or browse the research library.';});
    box.addEventListener('input',run);box.focus();
  })();
  </script>
'''


# ---- daily pages -------------------------------------------------------------
def check_table():
    path = os.path.join(ROOT, 'quantmedia-research', 'signal-anatomy', 'outputs', 'check_rates.csv')
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    fam = {}
    for r in rows:
        fam.setdefault(r['family'], []).append(r)
    return table(['Family', 'Checks', 'What each one asks'], [
        (k, str(len(v)), '; '.join(esc(r['description']) for r in v)) for k, v in fam.items()], num=False)


def signals():
    U, NS, T = E['universe_count'], E['n_signals'], E['confluence_min']
    head = [('Symbol', ''), ('Sector', ''), ('Checks', 'n'), ('Scans on list', 'n'), ('Close', 'n'), ('Day', 'n'), ('RSI(14)', 'n'), ('22 days', 'n'), ('Lower band', 'n'), ('Upper band', 'n'), ('20-day up-rate', 'n')]
    th = ''.join('<th' + (' class="n"' if c else '') + f'><button class="q-sort" type="button">{h}</button></th>' for h, c in head)
    return f'''
  <p class="qm-lede">After each US close we score <strong>{U} liquid US-listed stocks</strong> on <strong>{NS} technical checks</strong>. A stock that passes <strong>{T} or more</strong> is listed as BUY. Anything below the threshold is WATCH. The label describes recent price behaviour. It is not a recommendation, and it has no verified trading record.</p>
  <nav class="q-jump" aria-label="Sections"><a href="#signals">The BUY list</a><a href="#changes">What changed</a><a href="#spread">Score spread</a><a href="#excluded">Not scored</a><a href="#decision-logic">How the scan decides</a><a href="#limits">What a BUY does not tell you</a></nav>
  <div class="q-sigtop">
{region('SIGNALS_SUMMARY')}
  <div class="q-lhead"><h2 id="signals">The BUY list</h2>
  <div class="q-toolbar" data-filters="signalTable">
    <button class="q-btn alt q-fbtn" type="button" aria-expanded="false">Filter the list</button>
    <label>Symbol or sector<input type="search" data-filter="name" autocomplete="off"></label>
    <label>Sector<select data-filter="sector"><option value="">All</option>{region('SECTOR_OPTIONS')}</select></label>
    <label>At least<select data-filter="score" data-min><option value="">{T} checks</option><option value="{T + 1}">{T + 1}</option><option value="{T + 2}">{T + 2}</option><option value="{T + 3}">{T + 3}</option></select></label>
    <label class="c"><input type="checkbox" data-filter="new"> New since the last scan</label>
    <p class="q-status" data-count role="status"></p>
  </div></div>
  <div class="q-views" role="group" aria-label="Columns to show"><button type="button" aria-pressed="true">Price</button><button type="button" aria-pressed="false">Momentum</button><button type="button" aria-pressed="false">Range</button><button type="button" aria-pressed="false">Sector</button></div>
  <div class="q-scroll q-page" tabindex="0" role="region" aria-label="BUY list"><table class="q-table q-sig cap" id="signalTable" data-view="0" data-sortable>
    <caption>End-of-day figures for the session above. Column meanings are explained below the table.</caption>
    <thead><tr>{th}</tr></thead><tbody id="signalBody">{region('SIGNALS_ROWS')}</tbody></table></div>
  </div>
  <div class="q-btns"><a class="q-btn alt" href="/data/latest_scan.csv" download>All scores for this session (CSV)</a><a class="q-btn alt" href="/data/quantum_signals.json" download>Full scan (JSON)</a></div>

  <h2 id="changes">What changed since the last scan</h2>
{region('SIGNAL_CHANGES')}
  <h2 id="spread">How the scores were spread</h2>
{region('SCORE_CHART')}
<!-- cols -->
  <h2 id="columns">What the columns mean</h2>
  <ul>
    <li><strong>Checks</strong>: how many of the {NS} the stock passes. More means broader agreement, not a better expected return.</li>
    <li><strong>Scans on list</strong>: published scans in a row on which it was a BUY, counting this one.</li>
    <li><strong>Lower and upper band</strong>: close minus {E['stop_atr']:g} and plus {E['target_atr']:g} times the 14-day average true range. They show how far the stock normally moves. They are not orders, stops or targets we recommend.</li>
    <li><strong>20-day up-rate</strong>: the share of 20-session windows in the past year in which this stock rose. It describes the stock, not this scan&rsquo;s success.</li>
  </ul>

  <h2 id="excluded">Stocks that were not scored</h2>
{region('EXCLUDED')}

  <h2 id="decision-logic">How the scan decides</h2>
  <p>Each check is a yes or no. The score is the number of yeses, and {T} is the line. There are no weights, no machine learning and no manual override. The threshold was not tuned on past returns, so it is not fitted to any period, and it is not claimed to be the best one either.</p>
{check_table()}
  <p>These checks overlap heavily, because most of them are arithmetic on the same closing prices. We <a href="/learn/signal-anatomy-30-checks.html">measured how much</a>: the {NS} behave like about nine independent ones, and two are the same test.</p>

  <h2 id="why-180">Why these {U} stocks</h2>
  <p>It is a fixed liquidity list, chosen for heavy, continuous trading, and not an index. It differs from the S&amp;P 500: it includes active names outside the index, such as Robinhood, Nu Holdings and Agnico Eagle, and leaves out most of the smaller members. A stock counts on a given day only if it has at least {E['min_sessions']} daily bars and its latest bar belongs to that session.</p>

  <h2 id="watch">What WATCH means</h2>
  <p>WATCH is every stock that passes fewer than {T} checks. It means &ldquo;below the threshold&rdquo; and nothing more: not &ldquo;hold&rdquo;, and not &ldquo;sell&rdquo;. WATCH stocks are left out of the table above and included in the download.</p>

  <h2 id="limits">What a BUY does not tell you</h2>
  <ul>
    <li><strong>Whether to buy.</strong> The scan knows nothing about earnings, valuation, news or your situation.</li>
    <li><strong>How it has performed.</strong> We publish no return, win rate or Sharpe ratio for this list, because no verified record exists. We did test the <a href="/learn/does-signal-breadth-predict-returns.html">index built from it</a>, and found no next-day relationship with the market.</li>
    <li><strong>Turning points.</strong> Requiring broad agreement means the list fills up in rising markets and empties in falling ones. It confirms moves late by design.</li>
    <li><strong>A price you could have had.</strong> Everything is based on the close, and the list appears hours later.</li>
  </ul>

  <h2 id="refresh">When it updates</h2>
  <p>Signals are post-close: they use completed daily prices and are never updated during the day. The scan is first attempted at 23:17 UTC on trading days, with retries at 02:43 and 08:23 UTC. The scheduler can start late. A scan is published only when at least {C.MIN_BAR_COVERAGE:.0%} of the list has completed prices for the session. Otherwise the previous scan stays, under its own date. Prices are end-of-day bars from Yahoo Finance, adjusted for splits and dividends.</p>
  <p class="q-note">&ldquo;Quantum&rdquo; in this page&rsquo;s address is an old product name. No quantum computing or AI is involved.</p>
'''


def breadth():
    U, NS, T = E['universe_count'], E['n_signals'], E['confluence_min']
    return f'''
  <p class="qm-lede">Signal Breadth is the share of {U} liquid US stocks that pass at least {T} of {NS} technical checks at the close. It shows how widely a trend is shared, rather than how far an index has moved.</p>
{region('BREADTH')}
  <h2 id="history">Current reading in context: full history</h2>
{region('BREADTH_HISTORY')}
  <div class="q-btns"><a class="q-btn alt" href="/data/breadth_history.csv" download>Full history with audit (CSV)</a><a class="q-btn alt" href="/data/breadth_history.json" download>As published (JSON)</a></div>

<!-- cols -->
  <h2 id="audit">Which readings were wrong</h2>
  <p>In January 2027 we checked every published reading against the prices it should have used. Some had been scored on the wrong session. They are kept as published and marked here, with the value recomputed later from the right prices.</p>
{region('BREADTH_AUDIT')}
  <p>The causes and the fix are described in <a href="/learn/does-signal-breadth-predict-returns.html">the study that uncovered them</a>. Recomputed values are never written into the published series.</p>

  <h2>How to read it</h2>
  <ul>
    <li><strong>Compare it with its own past.</strong> The level depends on our list and our threshold, so 30% has no universal meaning. The position in the history does.</li>
    <li><strong>It moves slowly.</strong> Most checks use averages over days or weeks, so today&rsquo;s value is close to yesterday&rsquo;s. Two high readings in a row are not two pieces of evidence.</li>
    <li><strong>It does not forecast tomorrow.</strong> We tested that in public. There was <a href="/learn/does-signal-breadth-predict-returns.html">no detectable link with the next session&rsquo;s return</a>, and a negative one over five sessions that we do not consider established.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">breadth = 100 * (stocks passing at least {T} checks) / (stocks scored)</div>
  <p>A stock without completed prices for the session is left out of both numbers. Counting it as a failure would lower breadth for a data reason. The individual checks are listed on the <a href="/quantum-signals.html#decision-logic">daily signals page</a>.</p>

  <h2>Limitations</h2>
  <ul>
    <li><strong>A fixed, hand-picked list.</strong> Other universes give other numbers, and the two cannot be compared.</li>
    <li><strong>A short history.</strong> Publication began on 17 August 2026, and the series is not backfilled. Earlier values do not exist, and we have not reconstructed any.</li>
    <li><strong>A sharp edge.</strong> When many stocks sit at {T - 1} or {T}, a small move shifts the reading a lot.</li>
  </ul>
'''


def sector():
    NS, T = E['n_signals'], E['confluence_min']
    small = [(s, len(v)) for s, v in C.SECTOR_MAP.items() if len(v) < 10]
    return f'''
  <p class="qm-lede">The same daily scan, averaged by sector. It shows where recent price strength is concentrated: which groups pass the most of our {NS} technical checks, and whether that is rising or fading.</p>
{region('SECTORS')}
  <div class="q-btns"><a class="q-btn alt" href="/data/sector_confluence_history.csv" download>Full sector history (CSV)</a><a class="q-btn alt" href="/data/sector_confluence.json" download>Latest reading (JSON)</a></div>

<!-- cols -->
  <h2>How to read it</h2>
  <ul>
    <li><strong>Mean score</strong>, or mean confluence score, is the average number of checks passed by the stocks in the group.</li>
    <li><strong>5 and 20 sessions</strong> show how that average has changed over the last 5 and 20 published scans. A sector can rank high and be fading.</li>
    <li><strong>BUY</strong> counts stocks at {T} or more. A sector with a high mean and few BUYs is broadly firm without standouts.</li>
    <li><strong>Strongest</strong> is the best-scoring stock and its score.</li>
  </ul>

  <h2>Formula</h2>
  <div class="qm-formula">mean score = (sum of checks passed by scored stocks in the sector) / (stocks scored in the sector)</div>
  <p>Sectors are ranked by mean score, and ties are broken by the share at {T} or more. A sector needs at least {C.MIN_SECTOR_SIZE} scored stocks to appear.</p>

  <h2>The groups are ours</h2>
  <p>We keep our own sector list. It is close to the official GICS sectors but not the same. Solar and clean-energy names, which GICS splits across three sectors, are one group here because they trade together. Do not compare these figures with sector ETFs.</p>

  <h2>Limitations</h2>
  <ul>
    <li><strong>Some groups are small.</strong> {', '.join(f'{esc(s)} ({n})' for s, n in small)} have fewer than ten stocks, so one stock can move the average noticeably.</li>
    <li><strong>Strength is measured after the fact.</strong> Sectors that have already risen rank highest. That is how the checks work, and it is not a forecast.</li>
    <li><strong>Some past scans used the wrong day&rsquo;s prices.</strong> They are the same sessions listed in the <a href="/indices/signal-breadth.html#audit">Signal Breadth audit</a>, and the sector history has not been recomputed for them.</li>
  </ul>
'''


def datasets():
    f = lambda u: f'<a href="/data/{u}" download>{u}</a>'
    return f'''
  <p class="qm-lede">Everything the daily scan produces is published as a machine-readable file, along with a record of what was wrong with it. Free to use with attribution to QuantMedia and the market date.</p>
  <h2>Files</h2>
''' + table(['File', 'Contains', 'Updated'], [
        (f('breadth_history.csv'), 'Signal Breadth per session: published value, recomputed value, and which session&rsquo;s prices were used', 'Each session'),
        (f('latest_scan.csv'), f'Checks passed, decision and sector for every scored stock in the latest session', 'Each session'),
        (f('sector_confluence_history.csv'), 'Mean and median score, share of BUYs and rank, per sector and session', 'Each session'),
        (f('breadth_history.json'), 'The breadth series exactly as it was published, errors included', 'Each session'),
        (f('breadth_audit.json'), 'The audit behind the CSV, with definitions of each status', 'Each session'),
        (f('buy_history.json'), 'The BUY list of every published session', 'Each session'),
        (f('quantum_signals.json'), 'The latest full scan, as shown on the daily signals page', 'Each session'),
        (f('sector_confluence.json'), 'The latest sector reading', 'Each session'),
        (f('signal_config.json'), 'Universe size, number of checks, threshold and method version', 'When the method changes'),
        (f('status.json'), 'When the pipeline last ran, how far behind it is, and any errors', 'Each run'),
    ], num=False) + '''
  <h2>Columns in breadth_history.csv</h2>
''' + table(['Column', 'Meaning'], [
        ('market_date', 'The session the reading is for'),
        ('status', '<code>verified</code>, <code>partial</code>, <code>prior_bar</code>, <code>intraday</code> or <code>missing</code>. See below'),
        ('published_breadth_pct, published_buys', 'What the site showed at the time. Empty if nothing was published'),
        ('recomputed_breadth_pct, recomputed_buys', 'The same scorer run later on the right closing prices. Empty for later sessions, where the check happens before publication'),
        ('scored', 'Stocks scored that day'), ('bar_date', 'The session whose prices most stocks were scored on'), ('scanned_at', 'When the scan ran, in UTC')], num=False) + '''
  <h3>Which column should I use?</h3>
  <p>To study the market, use the recomputed value wherever <code>status</code> is not <code>verified</code>. To study what a reader could have known at the time, use the published value.</p>
''' + table(['Status', 'Meaning'], [
        ('verified', 'Scored on the closing prices of the stated session'), ('partial', 'Most stocks had the right prices, but more than 10% were a session behind'),
        ('prior_bar', 'Most stocks were scored on an earlier session&rsquo;s prices'), ('intraday', 'Scored while the market was open'), ('missing', 'The market traded but no reading was published')], num=False) + f'''
  <h2>What is not in the files</h2>
  <ul>
    <li><strong>No price history.</strong> Prices come from Yahoo Finance and are not ours to redistribute. The files hold values we calculated. The latest scan shows one closing price per stock for reference.</li>
    <li><strong>Nothing before 17 August 2026.</strong> The scan was not running, so there is nothing to publish.</li>
    <li><strong>No performance figures.</strong> None exist.</li>
  </ul>

  <h2>Research data</h2>
  <p>Inputs and outputs of each study are in its folder <a href="{K.GITHUB}">on GitHub</a>, including the <a href="/quantmedia-research/breadth-predictive-test/outputs/pairs.csv" download>pairs behind the breadth study</a> and the <a href="/quantmedia-research/signal-anatomy/outputs/check_rates.csv" download>pass rate of each check</a>.</p>

  <h2>How to cite</h2>
  <div class="qm-formula" id="cite">QuantMedia, Signal Breadth Index, methodology version {C.METHODOLOGY_VERSION}, https://quantmedia.io/datasets.html (accessed [date])</div>
  <div class="q-btns"><button class="q-btn alt" type="button" data-copy="cite">Copy citation</button></div>
'''


# ---- methodology -------------------------------------------------------------
def methodology():
    U, NS, T = E['universe_count'], E['n_signals'], E['confluence_min']
    return f'''
  <p class="qm-lede">How the daily scan is produced, where the prices come from, how research is checked, and what this site does not do. The parameters below are read from the same configuration file the scan uses.</p>

  <h2 id="data">Data</h2>
  <p>The scan uses one source: end-of-day prices and volumes from Yahoo Finance, collected with the open-source <a href="https://github.com/ranaroussi/yfinance">yfinance</a> library. They are adjusted for splits and dividends. This is free data, not a professional feed. It has gaps, late corrections and occasional errors, and one of those gaps caused <a href="/indices/signal-breadth.html#audit">wrong readings in 2026</a>.</p>
  <p>Nothing here is real time. The site shows no live prices, news, currencies or cryptocurrencies. An earlier version did, and those features were removed in September 2026.</p>

  <h2 id="engine">The daily scan</h2>
''' + table(['Setting', 'Value', 'Detail'], [
        ('Stocks', f'{U}', 'A fixed list of liquid US-listed stocks. Not an index'), ('Checks', f'{NS}', '<a href="/quantum-signals.html#decision-logic">All listed here</a>, each answered yes or no'),
        ('BUY threshold', f'{T} of {NS}', 'Everything below is WATCH'), ('Minimum history', f'{E["min_sessions"]} sessions', 'Within the past year'),
        ('Latest price', 'Must be from the session being scored', 'Otherwise the stock is left out that day'), ('Minimum coverage', f'{C.MIN_BAR_COVERAGE:.0%} of the list', 'Otherwise nothing is published and the previous scan stays'),
        ('Reference bands', f'{E["stop_atr"]:g} and {E["target_atr"]:g} &times; ATR(14)', 'Below and above the close. A volatility measure, not advice'),
        ('Schedule', '23:17 UTC, then 02:43 and 08:23', 'On trading days. Later attempts stop if the session is already published'), ('Method version', C.METHODOLOGY_VERSION, f'In effect since {nice(C.METHODOLOGY_EFFECTIVE)}')], num=False) + f'''
  <p>The scan is one script, <a href="https://github.com/certurk23/certurk23.github.io/blob/main/scripts/daily_update.py"><code>daily_update.py</code></a>. The session is taken from the exchange calendar, never from the clock or from the newest row in the download. Files are replaced only when a scan passes its checks, so a failure leaves the previous reading in place under its own date. The current state is at <a href="/data/status.json">/data/status.json</a>.</p>

  <h3>What it does not do</h3>
  <ul>
    <li>It has no verified trading record, and we publish no return, win rate or Sharpe ratio for it.</li>
    <li>It uses no company fundamentals, news, machine learning or human judgement.</li>
    <li>Its threshold was not optimised, and its {NS} checks <a href="/learn/signal-anatomy-30-checks.html">overlap heavily</a>.</li>
  </ul>

  <h2 id="indices">The two indices</h2>
  <p><a href="/indices/signal-breadth.html">Signal Breadth</a> is the share of scored stocks at {T} or more. <a href="/indices/sector-confluence.html">Sector Confluence</a> is the average score by sector. Both come from the same scan, and both keep the values that were published at the time. When a past value turns out to be wrong it is marked and recomputed next to the original, never replaced silently.</p>

  <h2 id="research">How research is checked</h2>
  <ul>
    <li><strong>Known answers first.</strong> An implementation is run on input whose correct result is known before it is used on anything else. The <a href="/learn/how-to-verify-a-quant-implementation.html">method is described here</a>, and the results are in the <a href="/reports/">verification reports</a>.</li>
    <li><strong>Simulations use fixed seeds,</strong> so anyone can reproduce the exact numbers.</li>
    <li><strong>Tests on real data are registered in advance</strong> when the question allows it, and reported whatever they show.</li>
    <li><strong>Exploratory results are labelled</strong> as exploratory.</li>
    <li><strong>Code and output are public,</strong> and automated tests fail if the published numbers stop matching the code.</li>
  </ul>
  <p>The site covers three methods in depth: <a href="/learn/what-is-vpin.html">VPIN</a>, <a href="/learn/hrp-vs-mean-variance.html">Hierarchical Risk Parity</a> and the <a href="/learn/what-is-probabilistic-sharpe-ratio.html">Probabilistic Sharpe Ratio</a> with its <a href="/learn/deflated-sharpe-ratio.html">deflated</a> version. VPIN is not computed for real stocks here, because it needs trade-by-trade data that we do not have.</p>

  <h2 id="editorial">Who decides what is published</h2>
  <p>Research, explainers and calculators are reviewed by Cemil Ertürk before publication, and are produced with the help of AI tools. Only the daily readings are generated automatically, from the rules above. The <a href="/editorial-policy.html">editorial policy</a> explains how those tools are used, and covers corrections and funding.</p>

  <h2 id="disclaimer">Not investment advice</h2>
  <p>Everything on this site is for education and research. QuantMedia does not manage money, execute trades or give personal financial advice, and it is not affiliated with any exchange, broker or fund. Data is provided as it is, without a guarantee that it is complete or correct.</p>
'''


# ---- about, contact, privacy -------------------------------------------------
def about():
    wrong, published = audit_counts()
    return f'''
  <p class="qm-lede">QuantMedia is an independent site about quantitative finance, written and run by one person, <a href="/author/cemil-erturk.html">Cemil Ertürk</a>. It asks whether well-known methods do what they claim once somebody actually runs them.</p>
  <h2>What you will find here</h2>
  <ul>
    <li><strong><a href="/papers.html">Research</a>.</strong> {sum(K.count(k) for k in K.RESEARCH)} pieces, from short explainers to simulations and studies of our own data.</li>
    <li><strong><a href="/tools/">Calculators</a>.</strong> {K.words(K.count('tool')).capitalize()} free tools: a Monte Carlo trading simulator, a portfolio backtester, and calculators for position size, ruin, overfitting, Sharpe ratios, drawdowns and costs.</li>
    <li><strong><a href="/quantum-signals.html">A daily scan</a></strong> of {E['universe_count']} US stocks, with two indices built from it and <a href="/datasets.html">open data</a>.</li>
    <li><strong><a href="/reproducibility.html">Code</a>.</strong> {K.words(len(K.packages())).capitalize()} packages with {sum(K.packages().values())} tests, all public.</li>
  </ul>
  <h2>What makes it different</h2>
  <p>Methods are run against inputs with a known answer before anything is claimed about them. When we ask whether our data predicts anything, the test is announced before it is run. Mistakes, including our own, are published with their cause.</p>
  <h2>What it is not</h2>
  <p>It is not a university, a journal, a fund or an adviser. Nothing here is peer reviewed. The author claims no professional licence or institutional post, and nothing on the site is a recommendation to buy or sell.</p>

  <h2 id="timeline">What has happened so far</h2>
''' + table(['When', 'What'], [
        ('January 2027', f'Published the <a href="/learn/does-signal-breadth-predict-returns.html">pre-registered breadth study</a>. Found that {wrong} of {published} daily readings had used the wrong prices, repaired the pipeline and marked each one. Corrected the Sharpe ratio code in the <a href="/paper-probabilistic-sharpe-ratio.html">PSR note</a>. Added six calculators. Google AdSense approved the site. Added the <a href="/tools/monte-carlo-trading-simulator.html">trading simulator</a>, ten more calculators and three <a href="/learn/technical-analysis-vs-random-entry.html">studies of trading rules</a> and a <a href="/learn/monte-carlo-trading-drawdown-position-sizing.html">simulation study of drawdown and position size</a>'),
        ('September 2026', 'Narrowed the site to methods that can be checked. Removed the news, currency and cryptocurrency pages and retired six papers. Published the <a href="/reports/">verification reports</a> and seven notes'),
        ('August 2026', 'Released the VPIN and Hierarchical Risk Parity code with tests. Started publishing Signal Breadth and Sector Confluence on 17 August'),
        ('April to August 2026', 'The daily job failed unnoticed from 14 April because of a configuration error, and was repaired in August. The site now shows how old its data is'),
        ('April 2026', 'The current scan took effect: 30 checks, threshold 22'), ('Early 2026', 'First research papers and first version of the site')], num=False) + '''
  <h2>Funding</h2>
  <p>Google AdSense approved the site in January 2027, and some pages can show ads served by Google. That is the only way the site earns money. There are no sponsors, affiliate links or paid posts, and advertisers have no say in what is published. Details are in the <a href="/editorial-policy.html#funding">editorial policy</a>.</p>
  <h2>Contact</h2>
  <p>Questions and error reports are welcome at <a href="mailto:contact@quantmedia.io">contact@quantmedia.io</a>. The <a href="/contact.html">contact page</a> says what helps us act on them.</p>
'''


CONTACT = '''
  <p class="qm-lede">Write to <a href="mailto:contact@quantmedia.io">contact@quantmedia.io</a>. QuantMedia is run by one person, <a href="/author/cemil-erturk.html">Cemil Ertürk</a>, so a reply can take a while and is not guaranteed. Error reports come first.</p>
  <h2>Reporting an error</h2>
  <p>Please include:</p>
  <ul>
    <li>the address of the page,</li>
    <li>the number or sentence you think is wrong,</li>
    <li>the calculation or source that shows why, if you have one.</li>
  </ul>
  <p>If the report is right, the page is corrected and the correction is described on it. The <a href="/editorial-policy.html#corrections">corrections policy</a> explains how.</p>
  <h2>Other reasons to write</h2>
  <ul>
    <li>Questions about a method, a dataset or a calculator.</li>
    <li>Results of running the code on your own data, especially if they disagree with ours.</li>
    <li>Citation, press or collaboration requests.</li>
  </ul>
  <h2>What we cannot help with</h2>
  <p>We do not give personal investment advice, comment on individual holdings or manage money. We do not accept sponsored posts or paid links.</p>
  <p>Code issues can also be raised <a href="https://github.com/certurk23/certurk23.github.io/issues">on GitHub</a>.</p>
'''

PRIVACY = '''
  <p class="qm-lede">What this site records when you visit, which outside services are involved, and how to say no. Last updated 2 January 2027.</p>
  <h2>In short</h2>
  <ul>
    <li>There are no accounts, and we keep no database of visitors.</li>
    <li>Calculator inputs stay in your browser.</li>
    <li>Google Analytics counts visits. In the EEA, the UK, Switzerland and Türkiye its cookies are off unless you agree.</li>
    <li>Some pages can show ads from Google AdSense. In the same regions, advertising cookies are off unless you agree.</li>
  </ul>
  <h2>Who is responsible</h2>
  <p>Cemil Ertürk operates quantmedia.io and is responsible for the data described here. Contact: <a href="mailto:contact@quantmedia.io">contact@quantmedia.io</a>.</p>
  <h2>Analytics</h2>
  <p>The site uses Google Analytics 4 to see which pages are read. It processes your approximate location, browser, device type, the pages you open, the page you came from, and a few events: that a calculator was used, that a simulation was started, finished or cancelled and with which method, that a trade file was opened, that the signal table was filtered, that the site search was used, or that a file, chart, report, citation, code example or link was downloaded or copied. What you type is never included: no calculator inputs, no trades, no file names and no search words. Google Analytics 4 does not store IP addresses.</p>
  <p>If you are in the European Economic Area, the United Kingdom, Switzerland or Türkiye, analytics and advertising storage is switched off by default through Google&rsquo;s Consent Mode. Google then receives signals without cookies, which it uses for aggregate estimates. Elsewhere, analytics cookies are used. Anyone can block them in the browser or with <a href="https://tools.google.com/dlpage/gaoptout" rel="noopener">Google&rsquo;s opt-out add-on</a>. Google describes its processing in its <a href="https://policies.google.com/privacy" rel="noopener">privacy policy</a>.</p>
  <h2>Advertising</h2>
  <p>Google AdSense approved this site in January 2027. The AdSense script loads on some pages, and those pages can show ads served by Google and its partners. Ads are labelled, and nobody pays for a place in our research or data.</p>
  <ul>
    <li>Third-party vendors, including Google, use cookies to serve ads based on your earlier visits to this website or other websites.</li>
    <li>Google&rsquo;s use of advertising cookies enables it and its partners to serve ads to you based on your visits to this site and other sites on the internet.</li>
    <li>Those parties may also place and read cookies, use web beacons, or collect IP addresses as a result of ads being served here.</li>
    <li>You can turn off personalised ads in <a href="https://adssettings.google.com" rel="noopener">Google Ads Settings</a>, and those of other vendors at <a href="https://www.aboutads.info/choices/" rel="noopener">aboutads.info</a>.</li>
    <li>In the EEA, the UK, Switzerland and Türkiye, advertising storage stays off unless you have agreed through a consent message. Google may still show ads that are not based on your earlier visits.</li>
    <li>Google AdSense is the only ad network this site works with. Google <a href="https://support.google.com/adsense/answer/9012903" rel="noopener">lists the ad technology providers</a> it may use, with links to their policies.</li>
  </ul>
  <p>Google explains how it uses data from sites like this one <a href="https://policies.google.com/technologies/partner-sites" rel="noopener">here</a>.</p>
  <h2>Calculators and files you open</h2>
  <p>Calculators and the trading simulator run in your browser. A file you open or a list you paste is read there, kept in memory and gone when you close the page. It is not uploaded, stored or added to shared links. The calculators that other sites can embed load no analytics and no ads.</p>
  <h2>Email</h2>
  <p>If you write to us, we receive your address and your message, and use them to reply. If you ask for research updates, we keep your address to send them. To be removed, write to us and we will delete it. There are no forms on this site that collect personal data.</p>
  <h2>Other services</h2>
  <ul>
    <li><strong>GitHub Pages</strong> hosts the site and, like any host, logs requests including IP addresses. See <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener">GitHub&rsquo;s privacy statement</a>.</li>
    <li><strong>Google Fonts</strong> supplies the typefaces, so your browser requests them from Google.</li>
  </ul>
  <p>Market data is collected by our own scheduled job and served from this site. Your browser does not contact the data provider.</p>
  <h2>Stored in your browser</h2>
  <p>Your choice of dark or light theme is kept in your browser&rsquo;s local storage. It is not sent to us.</p>
  <h2>Your rights</h2>
  <p>Depending on where you live, you can ask for access to your data, its correction or deletion, or object to its use. The only personal data we hold ourselves is email you have sent us. For analytics data, use the controls above. You can also complain to your data protection authority.</p>
  <h2>Children</h2>
  <p>The site is meant for adults and is not directed at children under 16.</p>
  <h2>Changes</h2>
  <p>When this policy changes, the date at the top changes with it. 2 January 2027: Google AdSense approved the site, so the advertising section now describes ads that can appear; listed the new usage events, and recorded a fault: if you opened a shared calculator link and then edited a field, the numbers in that link could reach Google Analytics as part of an automatic form event. Links no longer stay in the address bar, and balances and pasted data are no longer part of them. 1 January 2027: added consent defaults by region, GitHub Pages and Google Fonts; removed the newsletter form and the data providers that are no longer used.</p>
'''

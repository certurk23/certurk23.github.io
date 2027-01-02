# QuantMedia — verified quantitative finance code

**quantmedia.io** publishes implementations of quantitative finance methods
together with the evidence that they are correct: a synthetic input whose
right answer is known in advance, the unedited output the code produced, the
defects found along the way, and the tests that now guard them.

Language models generate a plausible implementation of almost any finance
paper in seconds. They cannot tell you whether it is right. This repository is
built around the part that keeps its value as generation becomes free:
**verification**.

Everything here is free to read, run and cite. There is no paywall and no
registration.

## What is here

| Area | Where | Tests |
|---|---|---|
| VPIN, order-flow toxicity | `quantmedia-research/vpin-order-flow-toxicity/` | 15 |
| Hierarchical Risk Parity | `quantmedia-research/hierarchical-risk-parity/` | 13 |
| Quoted, effective and realized spreads, Roll's estimator | `quantmedia-research/spread-decomposition/` | 5 |
| Probabilistic Sharpe Ratio under moment uncertainty | `quantmedia-research/psr-moment-uncertainty/` | 6 |
| VPIN classifier noise floors | `quantmedia-research/vpin-classifier-sensitivity/` | 6 |
| HRP drift anatomy | `quantmedia-research/hrp-drift-anatomy/` | 6 |
| Deflated Sharpe Ratio, false positives and power | `quantmedia-research/dsr-trials/` | 5 |
| Degenerate inputs | `quantmedia-research/degenerate-inputs/` | 5 |
| Pre-registered test of Signal Breadth | `quantmedia-research/breadth-predictive-test/` | 7 |
| The pre-registration itself | `quantmedia-research/breadth-history-note/` | 4 |
| Trading rules on 49 US industries: RSI, crossovers, random entry | `quantmedia-research/trading-rules/` | 11, and a second calculation |
| Monte Carlo trading study: drawdown, size, clustered losses | `quantmedia-research/monte-carlo-trading/` | 9, against exact answers |
| The 30 checks, one by one | `quantmedia-research/signal-anatomy/` | checks itself on every stock-day |
| Monte Carlo trading simulator | `assets/mc-engine.js`, `mc-text.js`, `mc-ui.js` | 23 + 12, against full enumeration, and in a browser |
| Seventeen calculators | `assets/qm-math.js`, `assets/qm-series.js`, `assets/tools.js`, `assets/tools-more.js` | 17 + 20 + 12, and in a browser |

Everything that went wrong is listed in the
[corrections](https://quantmedia.io/editorial-policy.html#corrections).

## Reproduce every published number in one command

```bash
pip install -r quantmedia-research/requirements-verified.txt
python quantmedia-research/verify_examples.py
```

This re-runs both packages in a clean temporary directory and asserts that
every shipped output file matches the committed one to nine decimal places.
Then:

```bash
cd quantmedia-research
python tests/test_vpin.py     # expected: 15 passed
python tests/test_hrp.py      # expected: 13 passed
```

Example data is **synthetic, from fixed seeds**, and says so in the README,
the module docstring and the console output. Synthetic data proves the
mechanism behaves as specified; it proves nothing about live markets, and no
trading result is implied anywhere.

## Daily scan

A GitHub Actions job (`.github/workflows/daily-update.yml`) scores 180 liquid US
stocks on 30 technical checks after each close, with two retries. It takes the
session from the exchange calendar, scores a stock only if its latest bar belongs
to that session, and publishes nothing when coverage is below 95%.
`data/breadth_audit.json` records which readings were ever wrong, and why.

## Repository layout

```
scripts/catalog.py         everything the site publishes, listed once
scripts/build_pages.py     builds every page, the sitemap, feed and search index
scripts/page_content_*.py  page text       scripts/tool_pages.py   calculators
scripts/site_chrome.py     navigation, footer, consent defaults, ad rules
scripts/daily_update.py    the daily scan  scripts/render_data.py  puts it in the pages
scripts/qm_config.py       engine parameters and the exchange calendar
scripts/validate_site.py   the gate that runs before every commit
scripts/charts.py          every chart, drawn from published data
scripts/make_art.py        editorial illustrations, drawn from equations (needs numpy and Pillow)
scripts/sim_page.py, tool_pages2.py   the simulator and the calculators added in 2027
scripts/page_content_rules.py, _topics.py  trading-rule studies and topic guides
scripts/records.py         study record and citation under every research page
scripts/weekly.py          weekly report: facts, drafts, approval rules, pages
scripts/make_cards.js      social preview images (run by hand)
scripts/brand.py, icons.py the logo and the symbols as vector outlines
assets/base.css, site.css  the design system: tokens, type, components
assets/                    JavaScript, illustrations, search index
data/                      published datasets
content/weekly/            weekly reports as JSON; drafts are not shown until approved
embed/                     calculators for other sites: no menus, no analytics (built)
quantmedia-research/       implementations, studies, tests
```

Edit the sources, then run `python scripts/build_pages.py`. CI fails if the
committed pages are not what the sources build.

## Checks

```bash
python scripts/validate_site.py        # pages, links, counts, data
python scripts/test_pipeline.py        # pipeline rules, standard library only
python scripts/test_scan.py            # scan stage on synthetic prices
node scripts/test_tools.js             # calculators against reference values
node scripts/test_psr.js
node scripts/test_mc.js                 # simulator against every possible outcome of small cases
node scripts/test_mc_reference.js       # the published reference case, and what the page says about results
node scripts/test_series.js             # ruin, Kelly, correlation, overfitting, portfolios
python scripts/check_py311.py           # GitHub runs 3.11: finds what a newer local Python hides
python scripts/weekly.py --check        # weekly reports match the data and were approved
python scripts/check_page_code.py      # runs every code example on the site
node scripts/browser_checks.js         # needs Chrome and playwright-core
for t in quantmedia-research/tests/test_*.py; do python "$t"; done
```

## Verification for your own code

If you have written or generated an implementation of one of these methods,
point it at the synthetic inputs described in the matching report and compare.
If you would like a report written against your implementation — same ground
truth, same discipline, a dated document you can cite — contact
contact@quantmedia.io.

## Author and policy

Written and operated by [Cemil Ertürk](https://quantmedia.io/author/cemil-erturk.html).
Independent; not peer reviewed; no affiliation with any fund, broker or
exchange. How research is produced, corrected and funded is set out in the
[editorial policy](https://quantmedia.io/editorial-policy.html). Corrections
are recorded, not silently absorbed.

Educational and informational only. Nothing here is investment advice.

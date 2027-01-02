# Protocol: eight studies of trading rules on US industry portfolios

Written and committed on 2 January 2027, before any of the calculations below had
been run. The git history shows the order: this file first, results later. It was
not registered with a third party.

Whatever a study shows is published, including nothing. Changes made after the
first results are listed at the end with their reason.

## Data

- **Source.** Kenneth R. French Data Library, files
  `49_Industry_Portfolios_daily_CSV.zip` (average value weighted returns) and
  `F-F_Research_Data_Factors_daily_CSV.zip` (one-month bill rate). Built from
  CRSP. The library allows use for statistics, charts and figures, and does not
  allow redistribution. So the files are downloaded by `data.py` and only
  calculated results are kept here.
- **Why these and not single stocks.** The portfolios contain every US common
  stock in CRSP at the time, including those later delisted. A test on today's
  list of large stocks would contain only survivors. The price of this choice:
  the results are about 49 industry portfolios, not about single stocks, and a
  rule could behave differently on one stock.
- **Sample.** 2 January 1970 to 30 October 2026, daily. All 49 industries have
  data throughout. Development period: 1970 to 1999. Test period: 2000 to the
  end. Conclusions come from the test period only.
- **Price level.** Returns include dividends. Indicators are computed on the
  compounded total return index, from closes only. No highs, lows or volumes
  exist for these portfolios, so rules that need them are not studied.

## Trading conventions, the same in every study

- Long or in cash. One unit per industry, 49 industries equally weighted.
- **Delay.** A signal from the close of day t is traded at the close of day t+1
  and earns its first return on day t+2. This skips one day on purpose: reported
  portfolio returns are autocorrelated because some stocks trade late, and an
  immediate fill would turn that artefact into profit. Results with an
  immediate fill (first return on day t+1) are reported as a sensitivity check.
- **Cost.** 5 basis points for each purchase and each sale. Studies 2 and 6
  also report other levels.
- **Timing gain**, the main measure. For each industry, the rule's daily excess
  return minus its average exposure times the industry's excess return, averaged
  over the 49 industries, minus costs, times 252. Random timing with the same
  exposure has an expected timing gain of zero before costs. A rule that is only
  "in the market most of the time" earns nothing on this measure.
- **Uncertainty.** Moving-block bootstrap over days, blocks of 21 days, all
  industries resampled together so that their correlation is kept. 2,000
  resamples, seed 20270102, percentile 95% intervals. Two-sided p-values from
  the same bootstrap, centred on zero.
- **Several tests.** Holm's correction at 5% within each study.

## The twelve rules

Standard textbook settings, fixed here. None was chosen by looking at this data.

| # | Rule | In the market when |
|---|---|---|
| 1 | RSI(14) reversal | from a close with RSI(14) below 30 until RSI(14) is above 50 |
| 2 | RSI(2) reversal | from RSI(2) below 10 until RSI(2) is above 50 |
| 3 | Bollinger reversal | from a close below the 20-day mean minus 2 standard deviations until it is above the mean |
| 4 | SMA 10/50 | 10-day average above 50-day average |
| 5 | SMA 20/100 | 20-day average above 100-day average |
| 6 | SMA 50/200 | 50-day average above 200-day average |
| 7 | Price over SMA 200 | close above its 200-day average |
| 8 | Price over EMA 20 | close above its 20-day exponential average |
| 9 | MACD(12,26,9) | MACD line above its signal line |
| 10 | Donchian 20/10 | from a 20-day closing high until a 10-day closing low |
| 11 | Momentum 21 | 21-day return above zero |
| 12 | Momentum 252 | 252-day return above zero |

RSI uses Wilder's smoothing.

## Studies

**1. Does RSI still work in US stocks?**
H1: rule 1 has a positive net timing gain in the test period. H2: the same for
rule 2. Also reported: gross gain, the 10-day return after a signal against all
days, decade by decade, and the immediate-fill version.

**2. How often do moving average crossovers fail?**
Rules 4, 5, 6 and 7. A trade runs from entry to exit; it fails if it loses money
after 10 basis points of round-trip cost. Reported: share of failed trades in the
test period, with a bootstrap interval over calendar years; average win and loss;
trades of ten days or fewer. H1 to H4: each rule has a positive net timing gain.

**3. Does technical analysis beat random entry?**
All twelve rules. Each rule's positions are shifted in time by the same random
number of days in all industries, wrapping around, 1,000 times. This keeps the
number of trades, their lengths and the exposure, and destroys the timing. A rule
beats random entry if its gross timing gain exceeds 95% of its shifted versions
(one-sided, Holm-corrected over twelve). Also reported: the rule that was best in
the development period, measured in the test period.

**4. How many backtests are too many?**
A grid of crossover, RSI, momentum and breakout variants. For random subsets of
1 to all variants: the Sharpe ratio of the best one in the development period,
and of the same variant in the test period. Probability of overfitting by
combinatorially symmetric cross-validation.

**5. Does combining more indicators improve returns?**
Majority votes of 1, 3, 5, 7, 9 and 11 of rules 2 to 12, averaged over random
draws. Measures: net timing gain, Sharpe ratio, and the average correlation of the
rules' positions. Hypothesis: eleven votes beat one.

**6. How much does slippage destroy trading performance?**
All twelve rules at 0, 1, 2, 5, 10, 20 and 50 basis points per side. Reported:
net timing gain, the break-even cost of each rule, and turnover.

**7. Can machine learning beat simple trading rules?** Not run yet. Walk-forward
training on the twelve rule states and lagged returns with a penalised logistic
regression and gradient boosting, refitted each year on past data only, compared
with the equal vote of the twelve rules at the same cost. Needs scikit-learn
pinned in the environment.

**8. How reliable are AI-generated trading strategies?** Not run yet. Ask several
language models for strategies with fixed prompts, record the full text and the
model version, translate each into code by a written procedure, and test all of
them, none discarded, with the conventions above. Needs paid API access and a
second person to check the translation.

## What these studies cannot show

Returns of single stocks; rules that use intraday prices, volume or short sales;
taxes; market impact; whether an industry portfolio could have been traded at all
before sector funds existed (the earliest US sector ETFs date from 1998).

## Changes after this file was first committed

Before any result existed:

- **2 January 2027.** "All 49 industries have data throughout" was wrong by one
  day: Software has no return for 11 March 1971. The index keeps its level on that
  day. In the warm-up before 1970 some industries start late (July 1969), so the
  252-day rules are not fully informed until mid 1970. Both are in the development
  period. The test period has no gaps.

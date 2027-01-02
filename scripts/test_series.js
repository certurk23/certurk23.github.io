// assets/qm-series.js against pandas, scipy and numpy (scripts/series_references.py),
// known identities and bad input. No dependencies:  node scripts/test_series.js
const assert = require('node:assert/strict');
const path = require('node:path');
const Q = require(path.join(__dirname, '../assets/qm-series.js'));
const S = require(path.join(__dirname, '../assets/mc-engine.js'));
const M = require(path.join(__dirname, '../assets/qm-math.js'));
const R = require('./series_references.json');

let passed = 0;
const test = (name, fn) => { fn(); passed++; console.log('PASS ' + name); };
const near = (a, b, tol = 1e-9, msg = '') => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${msg} got ${a}, want ${b}`);
const r = R.returns.map(v => v / 100), cols = m => m[0].map((_, j) => m.map(x => x[j] / 100));

test('CAGR, volatility, Sharpe, Sortino and drawdown match pandas', () => {
  for (const [k, ppy, t] of [['monthly5', 12, 0.05], ['daily0', 252, 0]]) { const s = Q.stats(r, ppy, t); for (const f of Object.keys(R.series[k])) near(s[f], R.series[k][f], 1e-10, k + ' ' + f); }
});
test('downside deviation counts every period, not only the losing ones', () => {
  const s = Q.stats([0.02, -0.02, 0.02, 0.02], 12, 0); near(s.downside, 0.01, 1e-12); near(s.downsideWrong, 0.02, 1e-12);
  assert.ok(Number.isNaN(Q.stats([0.01, 0.02, 0.03], 12, 0).sortino), 'no losses: undefined, not infinite');
});
test('CAGR: doubling in ten years, and the textbook 10,000 to 16,105.10', () => { near(Q.cagr(1, 2, 10), 2 ** 0.1 - 1, 1e-14); near(Q.cagr(10000, 16105.1, 5), 0.1, 1e-12); near(Q.cagr(100, 50, 1), -0.5, 1e-14); });
test('rolling windows match pandas', () => { const w = Q.rolling(r, 12, 12); assert.equal(w.length, 79); w.forEach((x, i) => { near(x.total, R.rolling.total[i], 1e-10); near(x.vol, R.rolling.vol[i], 1e-10); near(x.annual, x.total, 1e-10); }); });
test('correlation matches numpy, ranks match scipy, interval matches scipy', () => {
  const c = cols(R.table), p = Q.correlation('abcd'.split(''), c, 'pearson'), s = Q.correlation('abcd'.split(''), c, 'spearman');
  R.pearson.forEach((row, i) => row.forEach((v, j) => near(p.matrix[i][j], v, 1e-10))); R.spearman.forEach((row, i) => row.forEach((v, j) => near(s.matrix[i][j], v, 1e-10)));
  const ab = p.pairs.find(x => x.a === 'a' && x.b === 'b'); near(ab.low, R.fisher[0], 1e-9); near(ab.high, R.fisher[1], 1e-9);
  M.checkCorrelation(p.matrix);
});
test('effective bets: independent series count in full, identical ones as one', () => {
  const a = [1, -1, 1, -1, 1, -1, 1, -1], b = [1, 1, -1, -1, 1, 1, -1, -1]; near(Q.correlation(['a', 'b'], [a, b]).bets, 2, 1e-12); near(Q.correlation(['a', 'b'], [a, a]).bets, 1, 1e-12);
});
test('probability of overfitting matches a recomputation from the full series', () => {
  const v = cols(R.versions); for (const k of [4, 8, 10]) { const a = Q.pbo(v, k), b = R['pbo' + k]; near(a.pbo, b.pbo, 1e-12, k + ' blocks'); near(a.loss, b.loss, 1e-12); assert.equal(a.splits.length, b.splits); }
});
test('overfitting: a version that is always best scores 0, pure noise scores near one half', () => {
  const u = S.stream(3, 1), noise = (n, m) => Array.from({ length: m }, () => Array.from({ length: n }, () => (u() + u() + u() + u() - 2) * 0.02));
  const v = noise(160, 6); v[2] = v[2].map(x => x + 0.05); assert.equal(Q.pbo(v, 8).pbo, 0);
  let sum = 0; for (let i = 0; i < 60; i++) sum += Q.pbo(noise(96, 8), 6).pbo; assert.ok(Math.abs(sum / 60 - 0.5) < 0.09, 'mean PBO of noise ' + sum / 60);
});
test('portfolio matches a unit-based ledger, with and without rebalancing', () => {
  const c = cols(R.table), a = Q.backtest(c, R.portfolio.weights, 3, 0.002, 12), b = Q.backtest(c, [0.25, 0.25, 0.25, 0.25], 0, 0, 12);
  a.equity.forEach((v, i) => near(v, R.portfolio.quarterly[i], 1e-10, 'quarterly ' + i)); b.equity.forEach((v, i) => near(v, R.portfolio.never[i], 1e-10, 'never ' + i));
  assert.equal(a.rebalances, 19); near(M.sum(a.weights) + a.cash, 1, 1e-12);
});
test('portfolio identities: one asset is that asset, costs only hurt, cash stays flat', () => {
  const c = cols(R.table), one = Q.backtest([c[0]], [1], 1, 0.01, 12); near(one.equity[60], 0.99 * M.equityFromReturns(c[0])[60], 1e-10); assert.equal(one.rebalances, 59); near(one.turnover, 1 / 5, 1e-12);
  const free = Q.backtest(c, [0.25, 0.25, 0.25, 0.25], 1, 0, 12), dear = Q.backtest(c, [0.25, 0.25, 0.25, 0.25], 1, 0.005, 12); assert.ok(dear.equity[60] < free.equity[60]); near(free.turnover, dear.turnover, 0.01);
  near(Q.backtest([[0.1, 0.1]], [0.5], 0, 0, 1).equity[2], 0.5 + 0.5 * 1.21, 1e-12);
  // Rebalancing every period earns the weighted average return each time.
  near(free.returns[7], M.mean(c.map(x => x[7])), 1e-12);
});
test('expectancy from a list matches scipy', () => {
  const e = Q.expectancy(0, 0, 1, 0.1, 0, R.trades), w = R.expectancy; near(e.mean, w.mean, 1e-10); near(e.sd, w.sd, 1e-10); near(e.t, w.t, 1e-10); near(e.profitFactor, w.pf, 1e-10); near(e.rate, w.rate, 1e-12);
});
test('expectancy from averages: break-even win rate gives zero, costs count once on both sides', () => {
  const e = Q.edge(0.5, 2, 1, 0.1); near(e.mean, 0.5 * 1.9 - 0.5 * 1.1, 1e-12); near(Q.edge(e.breakEven, 2, 1, 0.1).mean, 0, 1e-12); near(Q.edge(e.breakEven, 2, 1, 0.1).profitFactor, 1, 1e-12);
  const x = Q.expectancy(0.4, 2, 1, 0, 100), list = Array(40).fill(2).concat(Array(60).fill(-1)), y = Q.expectancy(0, 0, 1, 0, 0, list); for (const k of ['mean', 'sd', 't', 'profitFactor', 'r', 'needed']) near(x[k], y[k], 1e-10, k);
});
test('ruin exponent matches scipy, and the even-money case has its closed form', () => {
  R.exponent.forEach(([p, u, d, w]) => near(Q.ruinExponent(p, u, d), w, 1e-8)); near(Q.ruinExponent(0.6, Math.E ** 0.1, Math.E ** -0.1), Math.log(0.6 / 0.4) / 0.1, 1e-8);
  assert.equal(Q.ruinExponent(0.4, 1.1, 0.9), 0); assert.equal(Q.ruinExponent(1, 1.1, 0.9), Infinity);
});
test('ruin within n trades never exceeds the lifetime bound and approaches it', () => {
  const f = n => Q.ruin(0.5, 1.3, 1, 0, 0.05, n, 0.7), a = f(50), b = f(500), c = f(2000); assert.ok(a.ruin < b.ruin && b.ruin <= c.ruin && c.ruin <= c.ever + 1e-12); near(c.ruin, c.ever, 0.06);
  assert.equal(Q.ruin(0.4, 1, 1, 0, 0.1, 100, 0.5).ever, 1); near(Q.ruin(0.5, 1, 1, 0, 1, 3, 0.5).ruin, 0.875, 1e-12);
});
test('largest risk for a limit sits exactly on the limit', () => { const a = [0.5, 1.3, 1, 0, 200, 0.5], x = Q.riskFor(0.05, ...a), f = k => Q.ruin(...a.slice(0, 4), k, ...a.slice(4)).ruin; assert.ok(f(x) <= 0.05 && f(x + 0.0001) > 0.05, x + ': ' + f(x)); });
test('Kelly maximises growth (numerical optimum) and has the one-half rule', () => {
  const k = Q.kelly(...R.kelly.args); near(k.full, R.kelly.full, 1e-6); near(k.growth(k.full), R.kelly.growth, 1e-10); near(k.exponent(k.full), 1, 1e-8);      // at full Kelly the chance of ever halving is one half
  near(Q.kelly(0.55, 1, 1, 0).full, 0.1, 1e-12); near(Q.kelly(0.6, 2, 1, 0).full, M.kelly(0.6, 2), 1e-12); assert.ok(Q.kelly(0.4, 1, 1, 0).full < 0); assert.ok(k.growth(2.2 * k.full) < 0);
});
test('block bootstrap keeps the mean and is reproducible', () => {
  const f = x => M.mean(x), a = Q.bootstrap(r, 1, 3000, 5, f); near(S.quantile(a, 0.5), M.mean(r), 0.003); near(M.sd(a), M.sd(r) / Math.sqrt(r.length), 0.0004); assert.deepEqual(a, Q.bootstrap(r, 1, 3000, 5, f)); near(Q.quickSharpe(r, 0, 12), Q.stats(r, 12, 0).sharpe, 1e-10);
});
test('robustness: a steady gain passes everything, one lucky month does not', () => {
  const u = S.stream(9, 9), good = Array.from({ length: 120 }, () => 0.01 + (u() - 0.5) * 0.01), a = Q.robustness(good, 12, 5, 0.0005, 12, 1); assert.equal(a.passed, 5); near(a.costs[1].cagr < a.costs[0].cagr ? 1 : 0, 1);
  const lucky = Array.from({ length: 120 }, (_, i) => i === 30 ? 0.6 : (u() - 0.52) * 0.02), b = Q.robustness(lucky, 12, 5, 0.0005, 12, 1); assert.ok(b.passed <= 1, 'passed ' + b.passed); assert.ok(b.drop[0].cagr < 0);
  assert.equal(a.segments.reduce((s, x) => s + x.to - x.from + 1, 0), 120);
});
test('tables: dates, headers, separators; nothing is skipped', () => {
  const t = Q.parseTable('date,A,B\n2026-01,1.5,-2\n2026-02,3%,4'); assert.deepEqual(t.names, ['A', 'B']); assert.deepEqual(t.rows, [[1.5, -2], [3, 4]]); assert.deepEqual(t.dates, ['2026-01', '2026-02']);
  assert.deepEqual(Q.parseTable('1,5;2\n-0,5;3').rows, [[1.5, 2], [-0.5, 3]]); assert.deepEqual(Q.parseTable('1 2\n3 4').names, ['Series 1', 'Series 2']); assert.equal(Q.parseTable('1999 2001\n2010 2020').dates, null, 'four-digit numbers are prices');
  near(Q.toReturns(Q.parseTable('100 50\n110 45'), 'prices').cols[1][0], -0.1, 1e-12);
  const no = (x, re, f) => assert.throws(f || (() => Q.parseTable(x, 2)), e => e instanceof RangeError && re.test(e.message), x);
  no('a,b\n1,2\n3', /Line 3 has 1/); no('a,b\n1,x', /Line 2, column 2/); no('a,b\n1,', /empty/); no('a,b', /no rows/); no('', /empty/); no('5\n6', /At least 2 columns/); no('2,3\n1,1e999', /not a number/); no('5,x\n2,3', /Line 1, column 2/); no('', /zero or less/, () => Q.toReturns(Q.parseTable('1 0\n2 3'), 'prices')); no('', /If these are prices/, () => Q.toReturns(Q.parseTable('-100 1\n2 3'), 'returns'));
});
test('bad input is refused with a message', () => {
  const c = cols(R.table);
  [() => Q.stats([0.1], 12, 0), () => Q.stats([0.1, -1], 12, 0), () => Q.cagr(0, 1, 1), () => Q.cagr(1, 1, 0), () => Q.rolling(r, 1, 12), () => Q.rolling(r, 91, 12), () => Q.correlation(['a', 'b'], [[1, 1, 1, 1], [1, 2, 3, 4]]), () => Q.pbo(c, 3), () => Q.pbo(c.map(x => x.slice(0, 10)), 8), () => Q.pbo([c[0]], 4),
    () => Q.backtest(c, [1, 1, 0, 0], 0, 0, 12), () => Q.backtest(c, [0.5, -0.1, 0.3, 0.3], 0, 0, 12), () => Q.backtest(c, [1], 0, 0, 12), () => Q.edge(1.1, 1, 1, 0), () => Q.edge(0.5, 1, 0, 0), () => Q.ruin(0.5, 1, 1, 0, 0, 10, 0.5), () => Q.ruin(0.5, 1, 1, 0, 0.1, 5000, 0.5),
    () => Q.expectancy(0, 0, 1, 0, 0, [1, 2, 3, 4, 5]), () => Q.robustness(r.slice(0, 10), 12, 5, 0, 12, 1)].forEach((f, i) => assert.throws(f, e => e instanceof RangeError && e.message.length > 12, 'case ' + i));
});
console.log(`${passed} series checks passed`);

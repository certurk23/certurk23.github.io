// Calculator maths against independent references (scripts/tool_references.py),
// known identities, and bad input. No dependencies:  node scripts/test_tools.js
const assert = require('node:assert/strict');
const path = require('node:path');
const M = require(path.join(__dirname, '../assets/qm-math.js'));
const R = require('./tool_references.json');

let passed = 0;
function test(name, fn) { fn(); passed++; console.log('PASS ' + name); }
function near(a, b, tol = 1e-9, msg = '') {
  assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${msg} got ${a}, want ${b}`);
}

test('normal CDF and its inverse', () => {
  R.normCdf.forEach(([x, want]) => near(M.normCdf(x), want, 1e-13, `cdf(${x})`));
  R.normInv.forEach(([p, want]) => near(M.normInv(p), want, 1e-9, `inv(${p})`));
  for (let p = 0.0005; p < 1; p += 0.0137) near(M.normCdf(M.normInv(p)), p, 1e-13);
});
test('Probabilistic Sharpe Ratio', () => R.psr.forEach(([a, want]) => near(M.psr(...a).psr, want, 1e-12, a)));
test('expected best Sharpe and Deflated Sharpe Ratio', () => {
  R.expectedMax.forEach(([a, want]) => near(M.expectedMaxSharpe(...a), want, 1e-9, a));
  R.dsr.forEach(([a, want]) => near(M.dsr(...a).dsr, want, 1e-9, a));
});
test('the explainer table for DSR (0.9997, 0.8736, 0.2671)', () => {
  const f = n => M.dsr(1.5, 120, -0.8, 6, n, 0.5).dsr.toFixed(4);
  assert.deepEqual([10, 100, 1000].map(f), ['0.9997', '0.8736', '0.2671']);
});
test('one trial makes DSR equal PSR against zero', () => {
  const r = M.dsr(0.2, 200, -0.5, 4, 1, 0.3);
  assert.equal(r.benchmark, 0); near(r.dsr, r.psrZero, 1e-15);
});
test('minimum track record agrees with a direct search on PSR', () => {
  R.minTrackRecord.forEach(([a, want]) => near(M.minTrackRecord(...a), want, 1e-7, a));
  const n = Math.ceil(M.minTrackRecord(0.2, 0, -0.5, 5, 0.95));
  assert.ok(M.psr(0.2, 0, n, -0.5, 5).psr >= 0.95 && M.psr(0.2, 0, n - 1, -0.5, 5).psr < 0.95);
  assert.equal(M.minTrackRecord(0.1, 0.1, 0, 3, 0.95), Infinity);
});
test('Sharpe interval is centred and matches PSR at its edge', () => {
  const ci = M.sharpeInterval(0.15, 400, -0.3, 4.5, 0.90);
  near((ci.low + ci.high) / 2, 0.15, 1e-12);
  near(M.psr(0.15, ci.low, 400, -0.3, 4.5).psr, 0.95, 1e-10);
});
test('annualisation with autocorrelation matches the full covariance sum', () => {
  R.annualise.forEach(([a, want]) => near(M.annualisationFactor(...a), want, 1e-10, a));
  near(M.annualisationFactor(252, 0), Math.sqrt(252), 1e-14);
});
const w = [0.5, 0.3, 0.2], v = [0.16, 0.06, 0.20], C = [[1, -0.2, 0.6], [-0.2, 1, 0.1], [0.6, 0.1, 1]];
test('portfolio volatility and risk shares match numpy', () => {
  const p = M.portfolioRisk(w, v, C);
  near(p.vol, R.portfolio.vol, 1e-12); near(p.diversificationRatio, R.portfolio.dr, 1e-12);
  near(p.effectiveAssets, R.portfolio.effective, 1e-12);
  p.share.forEach((s, i) => near(s, R.portfolio.share[i], 1e-12));
  near(M.sum(p.share), 1, 1e-12);
});
test('perfect correlation gives no diversification', () => {
  near(M.portfolioRisk([0.6, 0.4], [0.2, 0.1], [[1, 1], [1, 1]]).diversificationRatio, 1, 1e-12);
  near(M.portfolioRisk([1 / 3, 2 / 3], [0.2, 0.1], [[1, -1], [-1, 1]]).vol, 0, 1e-8);
});
test('equal-risk weights equalise risk and sum to one', () => {
  const x = M.equalRiskWeights(v, C), p = M.portfolioRisk(x, v, C);
  near(M.sum(x), 1, 1e-12); p.share.forEach(s => near(s, 1 / 3, 1e-9));
});
test('normal loss and expected shortfall', () => {
  near(M.normalLoss(0.18, 10, 0.99).var, R.normalLoss.var99_10d, 1e-10);
  near(M.normalLoss(0.18, 1, 0.95).es, R.normalLoss.es95_1d, 1e-4);
});
test('position size: long, short, rounding, break-even, gap', () => {
  const p = M.positionSize({ equity: 50000, riskPct: 0.01, entry: 100, stop: 96, target: 110, cost: 0.02, lot: 1, gap: 0.05 });
  assert.equal(p.units, 124); near(p.loss, 124 * 4.02, 1e-12); assert.ok(p.loss <= p.budget);
  near(p.breakEvenWinRate, 4.02 / (4.02 + 9.98), 1e-12); near(p.gapLoss, 124 * (100 - 91.2 + 0.02), 1e-12);
  const s = M.positionSize({ equity: 50000, riskPct: 0.01, entry: 100, stop: 104, target: 90, cost: 0, lot: 0.01, gap: 0 });
  assert.equal(s.long, false); near(s.units, 125, 1e-12); near(s.gapLoss, s.loss, 1e-12);
  // At exactly the break-even win rate the expected value is zero.
  near(p.breakEvenWinRate * p.gain - (1 - p.breakEvenWinRate) * p.loss, 0, 1e-9);
});
test('Kelly fraction and losing streaks', () => {
  near(M.kelly(0.55, 1), 0.10, 1e-12); near(M.kelly(M.positionSize({ equity: 1, riskPct: 0.5, entry: 2, stop: 1, target: 4, cost: 0, lot: 0.001 }).breakEvenWinRate, 2), 0, 1e-12);
  R.streak.forEach(([a, want]) => near(M.losingStreak(...a), want, 1e-10, a));
});
test('drawdown path, ulcer index, recovery', () => {
  const d = M.drawdowns(M.equityFromReturns(R.drawdown.returns));
  near(d.maxDrawdown, R.drawdown.max, 1e-12); assert.equal(d.trough, R.drawdown.trough);
  near(d.ulcer, R.drawdown.ulcer, 1e-12); near(d.totalReturn, R.drawdown.total, 1e-12);
  assert.deepEqual([d.peak, d.recovery, d.longest], [1, 7, 5]);
  R.recovery.forEach(([x, want]) => near(M.recoveryPeriods(x, 0.01), want, 1e-10));
  near(M.recoveryGain(0.5), 1, 1e-15); near(M.recoveryGain(0.2), 0.25, 1e-15);
  assert.equal(M.recoveryPeriods(0.2, 0), Infinity);
  assert.equal(M.drawdowns([1, 2, 3]).maxDrawdown, 0);
  assert.equal(M.drawdowns([3, 2, 1]).recovery, null);
});
test('transaction costs match the explainer example and its break-evens hold', () => {
  const base = { halfSpread: 2, commission: 0, participation: 0.01, dailyVol: 0.02, impact: 0.7, delay: 0.25, grossReturn: 0.12, vol: 0.15, turnover: 12 };
  near(M.costPerSide(base).total, R.cost.perSide, 1e-12); assert.equal(M.costPerSide(base).total.toFixed(1), '16.7');
  const r = M.netOfCosts(base);
  near(M.netOfCosts({ ...base, turnover: r.breakEvenTurnover }).net, 0, 1e-12);
  near(M.netOfCosts({ ...base, participation: r.breakEvenParticipation }).net, 0, 1e-12);
  assert.equal(M.netOfCosts({ ...base, turnover: 0 }).drag, 0);
});
test('bad input is refused with a message, never NaN or Infinity', () => {
  const bad = [
    () => M.psr(NaN, 0, 24, 0, 3), () => M.psr(1, 0, 1, 0, 3), () => M.psr(1, 0, 24.5, 0, 3), () => M.psr(1, Infinity, 24, 0, 3),
    () => M.psr(1, 0, 24, -1.2, 2), () => M.psr(1e308, 0, 24, 0, 3), () => M.expectedMaxSharpe(0, 1), () => M.expectedMaxSharpe(5, -1),
    () => M.normInv(0), () => M.normInv(1), () => M.minTrackRecord(0.1, 0, 0, 3, 1), () => M.annualisationFactor(12, 1),
    () => M.portfolioRisk([1], [0.1], [[1, 0]]), () => M.portfolioRisk([0.5, 0.5], [0.1, 0.1], [[1, 0.5], [0.4, 1]]),
    () => M.portfolioRisk([1, 1, 1], [1, 1, 1], [[1, 0.9, 0.9], [0.9, 1, -0.9], [0.9, -0.9, 1]]), () => M.portfolioRisk([1], [-0.1], [[1]]),
    () => M.inverseVolWeights([0, 0.1]), () => M.positionSize({ equity: 0, riskPct: 0.01, entry: 1, stop: 2, cost: 0, lot: 1 }),
    () => M.positionSize({ equity: 1, riskPct: 0.01, entry: 5, stop: 5, cost: 0, lot: 1 }),
    () => M.positionSize({ equity: 1000, riskPct: 0.01, entry: 5, stop: 4, target: 3, cost: 0, lot: 1 }),
    () => M.kelly(1.2, 1), () => M.recoveryGain(1), () => M.drawdowns([1]), () => M.drawdowns([1, 0]), () => M.equityFromReturns([-1]),
    () => M.costPerSide({ halfSpread: -1, commission: 0, participation: 0, dailyVol: 0, impact: 0, delay: 0 }),
    () => M.netOfCosts({ halfSpread: 1, commission: 0, participation: 0, dailyVol: 0, impact: 0, delay: 0, grossReturn: 0.1, vol: 0, turnover: 1 })];
  bad.forEach((f, i) => assert.throws(f, e => e instanceof RangeError && e.message.length > 12, `case ${i}`));
});
console.log(`${passed} tool checks passed`);

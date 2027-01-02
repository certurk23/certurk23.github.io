// Monte Carlo simulator against exact enumerations (scripts/mc_references.py),
// known answers and malformed input. No dependencies:  node scripts/test_mc.js
const assert = require('node:assert/strict');
const path = require('node:path');
const S = require(path.join(__dirname, '../assets/mc-engine.js'));
const M = require(path.join(__dirname, '../assets/qm-math.js'));
const R = require('./mc_references.json');

let passed = 0;
const test = (name, fn) => { fn(); passed++; console.log('PASS ' + name); };
const near = (a, b, tol = 1e-9, msg = '') => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${msg} got ${a}, want ${b}`);
const base = { mode: 'parametric', winRate: 0.45, win: 1.8, loss: 1, cost: 0.05, risk: 0.01, n: 100, sims: 2000, seed: 7, ruin: 0.5, sizes: [1], unit: 'pct' };
const at = r => r.levels[r.base];

test('+10%, -10% from 100 ends at 99 with a 10% drawdown', () => {
  const w = S.walk([0.1, -0.1], 100);
  near(w.final, 99, 1e-12); near(w.maxDrawdown, 0.1, 1e-12);
  const r = at(S.simulate({ ...base, mode: 'shuffle', trades: [10, -10], cost: 0 }));
  r.final.forEach(v => near(v, 0.99, 1e-12)); near(r.drawdown[4], 0.1, 1e-12);
});
test('drawdown counts from the starting capital', () => { near(S.walk([-0.2, 0.1], 100).maxDrawdown, 0.2, 1e-12); });
test('compounding: ten wins of 2% give 1.02^10, not 20%', () => {
  const r = at(S.simulate({ ...base, winRate: 1, win: 2, cost: 0, n: 10 }));
  r.final.forEach(v => near(v, 1.02 ** 10, 1e-12)); assert.equal(r.below, 0); assert.equal(r.drawdown[4], 0);
});
test('zero returns: equity never moves, nothing is a loss, nothing is ruin', () => {
  const r = S.simulate({ ...base, mode: 'bootstrap', trades: [0, 0, 0], cost: 0 }), l = at(r);
  l.final.forEach(v => assert.equal(v, 1)); assert.equal(l.below, 0); assert.equal(l.ruin, 0); assert.equal(l.drawdown[4], 0);
  assert.equal(r.streak.median, 0);
});
test('all losses: the exact decay, certain loss, a losing streak as long as the run', () => {
  const r = S.simulate({ ...base, winRate: 0, risk: 0.1, cost: 0, n: 20 }), l = at(r);
  l.final.forEach(v => near(v, 0.9 ** 20, 1e-12)); assert.equal(l.below, 1); assert.equal(l.ruin, 1); assert.equal(l.bankrupt, 0);
  assert.equal(r.streak.median, 20); near(l.drawdown[2], 1 - 0.9 ** 20, 1e-12);
});
test('bankruptcy stops the path at zero', () => {
  const w = S.walk([0.5, -1, 3, 3], 100); assert.equal(w.final, 0); assert.equal(w.trades, 2); assert.equal(w.maxDrawdown, 1);
  assert.equal(S.walk([-1.5, 9], 100).final, 0, 'a loss beyond the account is zero, never negative');
  const l = at(S.simulate({ ...base, winRate: 0.5, risk: 1, cost: 0, n: 10, sims: 20000, ruin: 0 }));
  near(l.bankrupt, 1 - 0.5 ** 10, 0.003); assert.equal(l.bankrupt, l.ruin);
});
test('ruin means ever touching the floor, even if the path recovers', () => {
  const r = at(S.simulate({ ...base, mode: 'shuffle', trades: [-50, 300], cost: 0, ruin: 0.5, sims: 4000 }));
  near(r.final[2], 2, 1e-12); assert.equal(r.below, 0); near(r.ruin, 0.5, 0.05);      // -50% first touches the floor exactly
});
test('identical seeds give identical results, different seeds do not', () => {
  for (const mode of S.MODES) {
    const o = { ...base, mode, trades: R.trades.map(t => 100 * t), block: 2, n: 30 };
    assert.deepEqual(S.simulate(o), S.simulate(o), mode);
    assert.notDeepEqual(S.simulate(o).bands, S.simulate({ ...o, seed: 8 }).bands, mode);
  }
});
test('a path depends on its seed and number only: more simulations keep the earlier ones', () => {
  assert.deepEqual(S.simulate({ ...base, sims: 500 }).paths, S.simulate({ ...base, sims: 5000 }).paths);
});
test('random stream: uniform, and neighbouring paths are unrelated', () => {
  const n = 200000, bins = new Array(20).fill(0); let sum = 0, cross = 0;
  for (let i = 0; i < n; i++) { const a = S.stream(1, i), b = S.stream(1, i + 1), x = a(), y = b(); bins[Math.floor(x * 20)]++; sum += x; cross += (x - 0.5) * (y - 0.5); }
  near(sum / n, 0.5, 0.004); assert.ok(Math.abs(cross / n * 12) < 0.01, 'correlation ' + cross / n * 12);
  const chi = bins.reduce((s, v) => s + (v - n / 20) ** 2 / (n / 20), 0); assert.ok(chi < 43.8, 'chi-square ' + chi);      // 99.9% point, 19 df
});
const SIMS = 100000;
function agrees(r, want, label) {
  const l = at(r), se = p => 4.5 * Math.sqrt(Math.max(p * (1 - p), 1e-5) / SIMS);
  for (const k of ['below', 'ruin']) assert.ok(Math.abs(l[k] - want[k]) <= se(want[k]), `${label} ${k}: ${l[k]} vs exact ${want[k]}`);
  near(l.mean, want.mean, 0.012, label + ' mean');
  const dd = l.drawdowns; near(dd.reduce((a, b) => a + b, 0) / SIMS, want.drawdown_mean, 0.004, label + ' mean drawdown');
  assert.ok(Math.abs(dd.filter(v => v >= 0.2 - 1e-12).length / SIMS - want.dd20) <= se(want.dd20), `${label} drawdown of 20%: ${dd.filter(v => v >= 0.2 - 1e-12).length / SIMS} vs ${want.dd20}`);
  const s3 = (r.streak.table.find(t => t[0] === 3) || [3, 0])[1]; assert.ok(Math.abs(s3 - want.streak3) <= se(want.streak3), `${label} three losses in a row: ${s3} vs ${want.streak3}`);
}
test('win/loss simulation agrees with every possible sequence counted exactly', () => R.parametric.forEach((c, i) => {
  agrees(S.simulate({ ...base, ...c, sims: SIMS }), c.want, 'case ' + i);
  const b = S.prepare({ ...base, ...c }).base, e = S.exact(c.n, c.winRate, 1 + b[1], 1 + b[0], c.ruin);
  near(e.ruin, c.want.ruin, 1e-12); near(e.below, c.want.below, 1e-12);
}));
const pctTrades = R.trades.map(t => 100 * t);
test('bootstrap agrees with all samples enumerated', () => agrees(S.simulate({ ...base, mode: 'bootstrap', trades: pctTrades, cost: 0, sims: SIMS, n: R.bootstrap.n, ruin: R.bootstrap.ruin }), R.bootstrap.want, 'bootstrap'));
test('moving blocks agree with all block choices enumerated', () => agrees(S.simulate({ ...base, mode: 'block', trades: pctTrades, cost: 0, sims: SIMS, n: R.block.n, block: R.block.block, ruin: R.block.ruin }), R.block.want, 'block'));
test('reordering agrees with all orderings enumerated, and every path ends in the same place', () => {
  const r = S.simulate({ ...base, mode: 'shuffle', trades: pctTrades, cost: 0, sims: SIMS, ruin: R.shuffle.ruin });
  agrees(r, R.shuffle.want, 'shuffle'); assert.equal(at(r).final[0], at(r).final[4]);
});
test('block length 1 is the plain bootstrap in distribution; full length replays history', () => {
  const o = { ...base, trades: pctTrades, cost: 0, sims: 50000, n: 20 }, a = at(S.simulate({ ...o, mode: 'block', block: 1 })), b = at(S.simulate({ ...o, mode: 'bootstrap' }));
  near(a.final[2], b.final[2], 0.02); near(a.drawdown[2], b.drawdown[2], 0.02);
  const h = at(S.simulate({ ...o, mode: 'block', block: 6, n: 6 })); near(h.final[0], S.walk(R.trades, 1).final, 1e-12); near(h.drawdown[4], S.walk(R.trades, 1).maxDrawdown, 1e-12);
});
test('size and cost are counted once', () => {
  const b = o => S.prepare({ ...base, ...o }).base;
  near(b({ risk: 0.02, win: 300, loss: 200, cost: 10 })[1], 0.02 * 290 / 200, 1e-12); near(b({ risk: 0.02, win: 300, loss: 200, cost: 10 })[0], -0.02 * 210 / 200, 1e-12);
  assert.deepEqual(b({ win: 1.5, loss: 1, cost: 0.1 }).map(x => x.toFixed(12)), b({ win: 300, loss: 200, cost: 20 }).map(x => x.toFixed(12)), 'the unit cancels out');
  near(b({ mode: 'bootstrap', trades: [3, -2], unit: 'pct', cost: 0.5, risk: 0.5 })[0], 0.025, 1e-12, 'account returns ignore risk per trade');
  near(b({ mode: 'bootstrap', trades: [3, -2], unit: 'r', cost: 0.5, risk: 0.01 })[1], -0.025, 1e-12);
  near(b({ mode: 'bootstrap', trades: [300, -100, -300], unit: 'money', cost: 0, risk: 0.01 })[0], 0.015, 1e-12, 'money is sized by the average loss');
});
test('position sizes share the same random trades, and doubling the size is not doubling the result', () => {
  const r = S.simulate({ ...base, sims: 5000, sizes: [0.5, 2, 1] });
  assert.deepEqual(r.levels.map(l => l.size), [0.5, 1, 2]); near(r.levels[1].final[2], at(S.simulate({ ...base, sims: 5000 })).final[2], 1e-12);
  assert.ok(r.levels[0].drawdown[2] < r.levels[1].drawdown[2] && r.levels[1].drawdown[2] < r.levels[2].drawdown[2]);
  near(r.levels[2].risk, 0.02, 1e-12);
});
test('exact losing-run formula agrees with the simulation', () => {
  const r = S.simulate({ ...base, sims: 50000 }); [4, 7, 10].forEach(k => { const want = M.losingStreak(0.55, k, 100), got = r.streak.table[k - 1][1]; assert.ok(Math.abs(got - want) < 0.011, `${k}: ${got} vs ${want}`); });
});
test('quantiles match numpy, Wilson interval matches its definition', () => {
  near(S.quantile([1, 2, 3, 4], 0.05), 1.15, 1e-12); near(S.quantile([1, 2, 3, 4], 0.5), 2.5, 1e-12); near(S.quantile([5], 0.9), 5, 1e-12);
  const [a, b] = S.wilson(0.1, 100); near(a, 0.05522913, 1e-6); near(b, 0.17436566, 1e-6); near(S.wilson(0, 1000)[0], 0, 1e-15); assert.ok(S.wilson(0, 1000)[1] < 0.004);
});
test('reads lists, CSV files, spreadsheets and European numbers', () => {
  const v = (t, c) => S.parseTrades(t, c).values;
  assert.deepEqual(v('1.5 -2 3%'), [1.5, -2, 3]); assert.deepEqual(v('1.5, -2, 3'), [1.5, -2, 3]); assert.deepEqual(v('1.5\n-2\n\n3\n'), [1.5, -2, 3]);
  assert.deepEqual(v('Return\n1\n-2'), [1, -2]); assert.deepEqual(v('\ufeffdate,pnl,note\r\n2026-01-02,"1,250.50",ok\r\n2026-01-03,(300),"a, b"\r\n'), [1250.5, -300]);
  assert.deepEqual(v('date;return\n2026-01-02;1,5\n2026-01-03;-0,25'), [1.5, -0.25]); assert.deepEqual(v('a\tProfit\nx\t$10\ny\t\u22124'), [10, -4]); assert.deepEqual(v('2R\n-1R'), [2, -1]);
  assert.deepEqual(v('2026-01-02,5,ok\n2026-01-03,-2,ok'), [5, -2], 'no header: the first row is a trade');
  const many = S.parseTrades('entry,exit\n10,11\n12,10'); assert.equal(many.values, null); assert.deepEqual(many.columns.map(c => c.name), ['entry', 'exit']); assert.deepEqual(v('entry,exit\n10,11\n12,10', 1), [11, 10]);
});
test('malformed CSV is refused with the line number, never skipped', () => {
  const no = (t, re) => assert.throws(() => S.parseTrades(t), e => e instanceof RangeError && re.test(e.message), t);
  no('', /nothing to read/); no('   \n\n', /nothing to read/); no('return\n1\nabc\n3', /line 3 \("abc"\)/); no('date,return\n2026-01-01,1\n2026-01-02,\n2026-01-03,2', /line 3/);
  no('1', /two trades/); no('date,return\n2026-01-01,"1\n', /never closed/); no('name,note\na,b\nc,d', /No column holds numbers/); no('return', /not a number|two trades/); no('1\n1e999\n2', /not a number|finite/);
});
test('bad settings are refused with a message', () => {
  [{ sims: 50 }, { sims: 1e6 }, { sims: 1000.5 }, { seed: -1 }, { seed: 1.5 }, { ruin: 1 }, { ruin: -0.1 }, { cost: -1 }, { risk: 0 }, { risk: 1.2 }, { winRate: 1.1 }, { winRate: NaN }, { loss: 0 }, { win: -1 }, { n: 0 }, { n: 20000 }, { n: 10000, sims: 50000 },
    { mode: 'x' }, { sizes: [0] }, { sizes: [1, 2, 3, 4, 5, 6, 7, 8, 9] }, { mode: 'bootstrap', trades: [1] }, { mode: 'bootstrap', trades: [1, NaN] }, { mode: 'block', trades: [1, 2], block: 3 }, { mode: 'bootstrap', trades: [1, 2], unit: 'money' }]
    .forEach((o, i) => assert.throws(() => S.simulate({ ...base, ...o }), e => e instanceof RangeError && e.message.length > 12, 'case ' + i));
});
test('the default run finishes quickly', () => {
  const t = process.hrtime.bigint(); S.simulate({ ...base, sims: 10000, sizes: [0.5, 1, 2, 3, 5] });
  const ms = Number(process.hrtime.bigint() - t) / 1e6; assert.ok(ms < 4000, ms + ' ms'); console.log('     10,000 paths of 100 trades at five sizes: ' + ms.toFixed(0) + ' ms');
});
console.log(`${passed} simulator checks passed`);

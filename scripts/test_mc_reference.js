// The simulator's published reference case against full enumeration, and what the
// page says about a result. No dependencies:  node scripts/test_mc_reference.js
const assert = require('node:assert/strict');
const path = require('node:path');
const A = path.join(path.dirname(__dirname), 'assets');
const S = require(path.join(A, 'mc-engine.js')), M = require(path.join(A, 'qm-math.js')), T = require(path.join(A, 'mc-text.js'));
const R = require(path.join(__dirname, 'mc_references.json'));

let passed = 0;
const test = (name, fn) => { fn(); passed++; console.log('PASS ' + name); };
const near = (a, b, tol = 1e-9, msg = '') => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${msg} got ${a}, want ${b}`);
const at = r => r.levels[r.base], key = x => '.' + String(x).slice(2), SIMS = 100000;
const base = { mode: 'parametric', winRate: 0.45, win: 1.8, loss: 1, cost: 0.05, risk: 0.01, n: 100, sims: 2000, seed: 7, ruin: 0.5, sizes: [1], unit: 'pct' };

// --- 10,000 at +10% or -10%, ten trades, floor at 75%
const ref = { mode: 'parametric', winRate: 0.5, win: 1, loss: 1, cost: 0, risk: 0.1, n: 10, sims: SIMS, seed: 42, ruin: 0.75, sizes: [1], unit: 'pct' };
// A share simulated n times is off by more than 4.5 standard errors about once in 150,000 comparisons.
const within = (got, want, label, n = SIMS) => assert.ok(Math.abs(got - want) <= 4.5 * Math.sqrt(Math.max(want * (1 - want), 1 / n) / n), `${label}: ${got} vs exact ${want}`);
test('reference case: enumeration gives the stated values', () => {
  const e = R.reference; near(e.mean, 1, 1e-12); near(e.median, 0.9509900499, 1e-12); near(e.below, 0.623046875, 1e-15); near(e.ruin, 0.34375, 1e-15); near(e.at_floor, 0.171875, 1e-15); near(e.median_drawdown, 0.271, 1e-12);
  near(1e4 * e.best, 25937.424601, 1e-10); near(1e4 * e.worst, 3486.784401, 1e-10);
  const x = S.exact(10, 0.5, 1.1, 0.9, 0.75); near(x.mean, 1, 1e-12); near(x.below, e.below, 1e-12); near(x.ruin, e.ruin, 1e-12); near(x.atFloor, e.at_floor, 1e-12);
});
test('reference case: the simulation agrees for three seeds', () => {
  for (const seed of [42, 1, 20270102]) {
    const r = S.simulate({ ...ref, seed }), l = at(r), e = R.reference;
    within(l.below, e.below, 'below'); within(l.profit, e.above, 'profit'); within(l.ruin, e.ruin, 'ruin'); within(l.atFloor, e.at_floor, 'at the floor'); near(l.final[2], e.median, 1e-12); near(l.drawdown[2], e.median_drawdown, 1e-12);
    assert.ok(Math.abs(l.mean - 1) < 4.5 * Math.sqrt(1.01 ** 10 - 1) / Math.sqrt(SIMS), 'mean ' + l.mean); near(l.shortfall, e.shortfall, 0.012, 'shortfall');
    r.lost.forEach(([x, p, ex]) => { within(p, e.lost[key(x)], 'lost ' + x); near(ex, e.lost[key(x)], 1e-12); });
    l.deeper.forEach(([x, p]) => within(p, e.deeper[key(x)], 'deeper ' + x));
    for (let k = 1; k <= 10; k++) within((r.streak.table[k - 1] || [k, 0])[1], e.streak[k], 'streak ' + k);
  }
});
test('reference case: all wins and all losses', () => {
  near(1e4 * at(S.simulate({ ...ref, winRate: 1, sims: 100 })).final[0], 25937.424601, 1e-10);
  near(1e4 * at(S.simulate({ ...ref, winRate: 0, sims: 100 })).final[4], 3486.784401, 1e-10);
});
test('five +10% and five -10% in random order: one ending, 17.857% touch the floor', () => {
  const r = S.simulate({ ...ref, mode: 'shuffle', trades: [10, 10, 10, 10, 10, -10, -10, -10, -10, -10] }), l = at(r), e = R.reference_shuffle;
  near(e.ruin, 45 / 252, 1e-15); within(l.ruin, e.ruin, 'floor'); near(l.min, 0.9509900499, 1e-12); near(l.max, l.min, 1e-15); near(l.drawdown[2], e.median_drawdown, 1e-12);
  r.lost.forEach(([x, p]) => within(p, e.lost[key(x)], 'lost ' + x));
});

// --- probabilities as text
test('a chance that is not zero is never shown as 0%, nor one short of certain as 100%', () => {
  const P = M.prob;
  assert.deepEqual([0, 1, 0.5, 0.0018, 0.00003, 2.99572e-5, 1e-9, 0.9982, 0.99997, 0.9995, 0.00996, 0.146].map(P), ['0%', '100%', '50.0%', '0.18%', '0.003%', '0.003%', '<0.000001%', '99.82%', '99.997%', '99.95%', '1%', '14.6%']);
  for (let e = -0.01; e > -12; e -= 0.01) { const p = 10 ** e; assert.ok(!/^0(\.0*)?%$/.test(P(p)), p + ' ' + P(p)); assert.ok(!/^100/.test(P(1 - p)) || 1 - p === 1, p + ' ' + P(1 - p)); }
  assert.throws(() => P(1.1), RangeError); assert.throws(() => P(NaN), RangeError);
});
test('upper limit for an event never seen: 0.003% after 100,000 paths', () => {
  near(M.zeroBound(100000), 2.995687e-5, 1e-9); near(1 - Math.pow(1 - M.zeroBound(500), 500), 0.95, 1e-12); assert.equal(M.prob(M.zeroBound(100000)), '0.003%');
});

// --- sentences
const words = o => { const r = S.simulate({ ...base, sims: 2000, ...o }); return { r, t: T.read(r, 10000).join(' '), k: T.tiles(r, 10000, S.wilson) }; };
test('reordering is mentioned only when trades are reordered', () => {
  for (const o of [{}, { winRate: 1 }, { winRate: 0 }, { win: 0, cost: 0, loss: 1 }, { mode: 'bootstrap', trades: [1, -1, 2] }, { mode: 'bootstrap', trades: [1, 1, 1], cost: 0 }, { mode: 'block', trades: [1, -1, 2], block: 2 }, { winRate: 0.9999, n: 5, sims: 100 }]) {
    const w = words(o); assert.doesNotMatch(w.t + w.k.flat().join(' '), /order|Reorder/i, JSON.stringify(o) + w.t);
  }
  const w = words({ mode: 'shuffle', trades: [5, -3, 2], cost: 0 }); assert.match(w.t, /order cannot change the product/); assert.match(w.k[0][2], /every order/);
});
test('certain and merely unseen outcomes are told apart', () => {
  let w = words({ winRate: 1, cost: 0 }); assert.match(w.t, /Every trade wins, so nothing here is random/); assert.match(w.k[1].join(' '), /0% impossible with these inputs/); assert.match(w.t, /cannot be reached/); assert.match(w.t, /never falls below/);
  w = words({ winRate: 0 }); assert.match(w.t, /Every trade loses after costs/); assert.match(w.k[1].join(' '), /100% certain/);
  w = words({ winRate: 0.99999, n: 1, sims: 100, seed: 1, cost: 0 }); assert.match(w.t, /All 100 paths ended at .* not a certainty/); assert.match(w.k[1].join(' '), /0 of 100 calculated chance: 0\.001%/); assert.doesNotMatch(w.t, /nothing here is random/);
  w = words({ mode: 'bootstrap', trades: [1, -1, 2, 1], cost: 0, n: 20, ruin: 0.5, sims: 100000 }); assert.match(w.k[2].join(' '), /0 of 100,000 true chance likely below 0\.003%/); assert.match(w.t, /up to about 0\.003% could go unseen/); assert.doesNotMatch(w.t, /0\.00%|(^|\s)0%/);
});
test('cards and sentences show the same figures', () => {
  for (const o of [{}, { winRate: 0.9, n: 30 }, { risk: 0.1, ruin: 0.75 }, { ...ref, sims: 20000 }]) {
    const w = words(o); for (const i of [1, 2]) if (/^[\d.]+%$/.test(w.k[i][1])) assert.ok(w.t.includes(w.k[i][1]), w.k[i][1] + ' missing in: ' + w.t); assert.ok(w.t.includes(w.k[0][1]));
  }
});
test('ties at the median are reported, not hidden behind "half"', () => {
  const w = words({ ...ref, sims: 20000 }), l = at(w.r); assert.match(w.t, /exactly there/); assert.doesNotMatch(w.t, /half of paths/);
  near(l.ties.above + l.ties.below + l.ties.equal, 1, 1e-12); within(l.ties.equal, 252 / 1024, 'ties', 20000);
});
test('bankruptcy, singular and plural, losing strategies', () => {
  assert.match(words({ winRate: 0.5, risk: 1, cost: 0, ruin: 0, n: 3 }).t, /lose the whole account and stop trading/); assert.match(words({ winRate: 1, n: 1 }).t, /after 1 trade\./);
  assert.match(words({ mode: 'shuffle', trades: [5, -100, 2], cost: 0 }).t, /every order of these trades ends at zero/); assert.match(words({ winRate: 0.3 }).t, /average trade loses money/); assert.match(words({ ...ref, sims: 2000 }).t, /breaks even, and compounding/);
  for (const o of [{}, { n: 1 }, { sims: 100 }]) assert.match(words(o).t, /not a forecast\.$/);
});
test('assumptions can be copied and contain no trades', () => {
  const o = { ...base, mode: 'bootstrap', trades: [1.2345, -6.789], capital: 5000, sims: 100 }, t = T.assumptions(S.simulate(o), o).join('\n');
  assert.match(t, /seed 7/); assert.match(t, /Trades in the list: 2/); assert.doesNotMatch(t, /1\.2345|6\.789/);
});
console.log(`${passed} reference and wording checks passed`);

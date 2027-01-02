/* What the simulator says about a result, in words. No DOM: scripts/test_mc.js
   reads these sentences for every method and every edge case. The wording follows
   the method and what was observed, and never turns a sample into a certainty. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./qm-math.js'));
  else root.QMText = factory(root.QMath);
})(typeof self !== 'undefined' ? self : this, function (M) {
  'use strict';
  var P = M.prob;
  function num(v, d) { return v.toLocaleString('en-US', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }).replace('-', '\u2212'); }
  function money(v) { var a = Math.abs(v); return num(v, a >= 1000 ? 0 : a >= 0.01 || a === 0 ? 2 : Math.min(12, 2 - Math.floor(Math.log10(a)))); }
  function pct(v) { return P(Math.min(1, Math.max(0, v))); }
  function many(n, one, more) { return num(n) + ' ' + (n === 1 ? one : more || one + 's'); }
  function times(x) { return num(x, x % 1 ? (x * 10 % 1 ? 2 : 1) : 0) + ' times'; }

  /* One chance: how to show it, and how sure it is. exact: the calculated value, if there is one. */
  function chance(p, n, kind, exact, wilson) {
    if (kind === 'constant') return { value: P(p), note: p === 0 ? 'impossible with these inputs' : 'certain with these inputs' };
    if (p === 0) {
      if (exact === 0) return { value: '0%', note: 'impossible with these inputs' };
      return { value: '0 of ' + num(n), note: exact ? 'calculated chance: ' + P(exact) : 'true chance likely below ' + P(M.zeroBound(n)) };
    }
    if (p === 1) return exact === 1 ? { value: '100%', note: 'certain with these inputs' } : { value: num(n) + ' of ' + num(n), note: 'true chance likely above ' + P(1 - M.zeroBound(n)) };
    var w = wilson(p, n);
    return { value: P(p), note: P(w[0]) + ' to ' + P(w[1]) + ' sampling range' };
  }

  function same(l) { return l.max - l.min <= 1e-9 * Math.max(1, l.max); }

  function tiles(r, capital, wilson) {
    var l = r.levels[r.base], c = r.config, k = c.kind, x = l.exact, end = k === 'order' ? 'constant' : k;
    var b = chance(l.below, c.sims, end, x ? x.below : null, wilson), z = chance(c.ruin > 0 ? l.ruin : l.bankrupt, c.sims, k, x ? x.ruin : null, wilson);
    if (k === 'order') b.note = 'the order cannot change this';
    return [
      ['Median final value', money(l.final[2] * capital), k === 'constant' ? 'every path is the same: nothing here is random' : k === 'order' ? 'the same for every order of these trades' :
        same(l) ? 'all ' + many(c.sims, 'path') + ' ended here, others are possible' : l.final[4] - l.final[0] <= 1e-9 * l.final[4] ? pct(l.ties.equal) + ' of paths end exactly here' : 'middle 90%: ' + money(l.final[0] * capital) + ' to ' + money(l.final[4] * capital)],
      ['Finish below the start', b.value, b.note],
      [c.ruin > 0 ? 'Touch the ruin level' : 'Lose everything', z.value, z.note],
      ['Worst fall, typical path', pct(l.drawdown[2]), k === 'constant' ? 'the same on every path' : 'one path in twenty: ' + pct(l.drawdown[4])]];
  }

  function read(r, capital) {
    var l = r.levels[r.base], c = r.config, k = c.kind, t = [], f = l.final, N = many(c.sims, 'path'), x = l.exact, floor = money(c.ruin * capital), trades = many(c.n, 'trade');
    /* where the paths end */
    if (k === 'constant') t.push((c.mode === 'parametric' && c.lossRate === 1 ? 'Every trade loses after costs' : c.mode === 'parametric' && c.lossRate === 0 ? 'Every trade wins' : 'Every trade has the same result') + ', so nothing here is random: each path is identical and ends at ' + money(f[2] * capital) + ' after ' + trades + '.');
    else if (k === 'order') t.push(l.bankrupt === 1 ? 'The list contains a loss of the whole account, so every order of these trades ends at zero.' :
      'Each path uses the same ' + trades + ' in a different order. With a fixed share at risk, the order cannot change the product, so every path ends at ' + money(f[2] * capital) + '. What changes is the ride.');
    else if (same(l)) t.push('All ' + N + ' ended at ' + money(f[2] * capital) + '. That is what came up in this sample, not a certainty: a different result is possible and was not drawn.');
    else {
      t.push(l.ties.equal > 0.005 ? 'The median path ends at ' + money(f[2] * capital) + '. ' + (l.ties.above === 0 ? 'None end' : pct(l.ties.above) + ' of paths end') + ' higher, ' + (l.ties.below === 0 ? 'none' : pct(l.ties.below)) + ' lower and ' + pct(l.ties.equal) + ' exactly there, because ' + trades + ' of fixed size allow only a limited number of results.' :
        'The median path ends at ' + money(f[2] * capital) + ': about half of paths end higher and about half lower.');
      if (f[4] - f[0] > 1e-9 * f[4]) t.push('The middle 90% end between ' + money(f[0] * capital) + ' and ' + money(f[4] * capital) + ', from a start of ' + money(capital) + '.');
    }
    /* three risks that are easily confused */
    if (k === 'random' && !same(l)) {
      var b = l.below === 0 ? 'No path in this sample finishes below the start' : pct(l.below) + ' of paths finish below the start';
      t.push(c.ev > 1e-12 ? b + (l.below ? ', although the average trade makes money after costs.' : '.') : c.ev < -1e-12 ? b + '. The average trade loses money after costs, so trading longer makes this worse.' : b + '. The average trade breaks even, and compounding pulls the typical path below the average one.');
    }
    if (l.drawdown[4] === 0) t.push(k === 'constant' ? 'The account never falls below an earlier high.' : 'In at least 95% of paths the account never falls below an earlier high.');
    else if (k === 'constant') t.push('The account falls ' + pct(l.drawdown[2]) + ' from its high.');
    else t.push('On the way, the typical path falls ' + pct(l.drawdown[2]) + ' from a high, and one in twenty falls ' + pct(l.drawdown[4]) + ' or more. That can happen to a path that ends with a profit.');
    if (c.ruin > 0) {
      if (l.ruin === 0) t.push(k === 'constant' || x && x.ruin === 0 ? 'The ruin level of ' + floor + ' cannot be reached with these inputs.' :
        'No path in ' + num(c.sims) + ' touched your ruin level of ' + floor + '. That does not make it impossible: ' + (x ? 'the calculated chance is ' + P(x.ruin) + '.' : 'with this many paths, a chance of up to about ' + P(M.zeroBound(c.sims)) + ' could go unseen (95% confidence).'));
      else t.push((l.ruin === 1 ? (k === 'constant' || x && x.ruin === 1 ? 'Every path reaches' : 'Every path in this sample touches') : pct(l.ruin) + ' of paths touch') + ' your ruin level of ' + floor + ' at some point' + (l.ruin < 1 || l.atFloor < 1 ? ', whether or not they recover. ' + (l.atFloor === 0 ? 'None' : pct(l.atFloor)) + ' end at or below it.' : '.'));
    }
    if (l.bankrupt > 0 && k !== 'constant' && !(k === 'order' && l.bankrupt === 1)) t.push((l.bankrupt === 1 ? 'Every path loses' : pct(l.bankrupt) + ' of paths lose') + ' the whole account and stop trading.');
    var big = r.levels.filter(function (y) { return y.size > l.size; })[0];
    if (big && k === 'random' && !same(l)) t.push(big.final[2] < l.final[2] ? 'In this model, trading ' + times(big.size) + ' as large lowers the median result and deepens the falls.' : 'In this model, trading ' + times(big.size) + ' as large moves the median to ' + money(big.final[2] * capital) + ' and the one-in-twenty fall from ' + pct(l.drawdown[4]) + ' to ' + pct(big.drawdown[4]) + '.');
    t.push('These are results of a model with the inputs you gave it, not a forecast.');
    return t;
  }

  var METHOD = { parametric: 'win rate with fixed average win and loss', bootstrap: 'bootstrap: trades drawn at random, with replacement', block: 'moving-block bootstrap', shuffle: 'permutation: every trade once, in random order' };
  /* Everything needed to repeat the run, as plain text. No trades and no file names. */
  function assumptions(r, o) {
    var c = r.config, L = ['Monte Carlo trading simulation, hypothetical', 'Method: ' + METHOD[c.mode] + (c.mode === 'block' ? ', blocks of ' + many(c.block, 'trade') : '')];
    if (c.mode === 'parametric') L.push('Win rate: ' + pct(o.winRate), 'Average win / average loss: ' + o.win + ' / ' + o.loss + ' (same unit)');
    else L.push('Trades in the list: ' + num(o.trades.length) + ', read as ' + { pct: 'returns on the account in %', r: 'multiples of risk', money: 'money, sized by the average losing trade' }[o.unit]);
    if (c.risk !== null) L.push('Risk per trade: ' + pct(c.risk) + ' of the account on an average loss, before costs');
    L.push('Cost per trade: ' + o.cost + (c.mode !== 'parametric' && o.unit === 'pct' ? ' % of the account' : ' (same unit as the trades)'), 'Trades per path: ' + num(c.n), 'Paths: ' + num(c.sims) + ', random seed ' + c.seed,
      'Starting capital: ' + money(o.capital), 'Ruin level: ' + pct(c.ruin) + ' of the start; paths continue after touching it and stop only at zero', 'Equity compounds. Drawdown is measured from the highest value so far, including the start.',
      'Trades are ' + (c.mode === 'block' ? 'dependent within a block and independent between blocks' : c.mode === 'shuffle' ? 'exchangeable: every order is equally likely' : 'independent of each other') + '.', 'Made with https://quantmedia.io/tools/monte-carlo-trading-simulator.html');
    return L;
  }
  return { tiles: tiles, read: read, chance: chance, assumptions: assumptions, money: money, pct: pct, num: num, many: many, METHOD: METHOD };
});

/* Calculator maths, part 2: trade statistics, return series, correlation,
   overfitting and portfolio simulation. No DOM. Uses qm-math.js and mc-engine.js.
   Tested by scripts/test_series.js against scripts/series_references.py. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./qm-math.js'), require('./mc-engine.js'));
  else root.QSeries = factory(root.QMath, root.QMSim);
})(typeof self !== 'undefined' ? self : this, function (M, S) {
  'use strict';
  function need(ok, msg) { if (!ok) throw new RangeError(msg); }
  function returns(a, min) {
    need(a.length >= (min || 2), 'At least ' + (min || 2) + ' returns are needed; this list has ' + a.length + '.');
    a.forEach(function (r, i) { need(isFinite(r) && r > -1, 'Return ' + (i + 1) + ' is -100% or worse. Enter returns in %, such as 1.5 or -0.8.'); });
  }

  /* ---- trades ---- */
  /* Net win and loss per trade for a bet that loses `risk` of the account on an average loss before cost. */
  function edge(p, win, loss, cost) {
    need(p >= 0 && p <= 1, 'Win rate must be between 0% and 100%.');
    need(win >= 0 && isFinite(win), 'The average win cannot be negative.');
    need(loss > 0 && isFinite(loss), 'The average loss must be above zero. Enter it as a positive number.');
    need(cost >= 0 && isFinite(cost), 'Costs cannot be negative.');
    var w = win - cost, l = loss + cost, mean = p * w - (1 - p) * l;
    return { win: w, loss: l, mean: mean, r: mean / loss, payoff: w / l, breakEven: w > 0 ? l / (w + l) : 1, profitFactor: p < 1 ? (w > 0 ? p * w / ((1 - p) * l) : 0) : Infinity,
      sd: Math.sqrt(p * w * w + (1 - p) * l * l - mean * mean) };
  }
  function expectancy(p, win, loss, cost, n, list) {
    var e;
    if (list && list.length) {
      need(list.length >= 5, 'Paste at least five trades.');
      var x = list.map(function (v) { return v - cost; }), W = x.filter(function (v) { return v > 0; }), L = x.filter(function (v) { return v < 0; });
      need(L.length && W.length, 'The list needs at least one winning and one losing trade after costs.');
      var aw = M.mean(W), al = -M.mean(L), raw = -M.mean(list.filter(function (v) { return v < 0; }).concat(list.some(function (v) { return v < 0; }) ? [] : [-al]));
      e = { win: aw, loss: al, mean: M.mean(x), r: M.mean(x) / raw, payoff: aw / al, breakEven: al / (aw + al), profitFactor: M.sum(W) / -M.sum(L), sd: M.sd(x), rate: W.length / x.length };
      n = x.length;
    } else {
      need(Math.floor(n) === n && n >= 2, 'Number of trades must be a whole number of at least 2.');
      e = edge(p, win, loss, cost); e.sd *= Math.sqrt(n / (n - 1)); e.rate = p;
    }
    e.n = n; e.se = e.sd / Math.sqrt(n); e.t = e.se > 0 ? e.mean / e.se : Infinity;
    e.low = e.mean - 1.959963984540054 * e.se; e.high = e.mean + 1.959963984540054 * e.se;
    e.needed = e.mean > 0 ? Math.max(2, Math.ceil(Math.pow(1.6448536269514722 * e.sd / e.mean, 2))) : Infinity;      // one-sided 95%
    return e;
  }

  /* R > 0 with p*up^-R + q*down^-R = 1. Then equity^-R is a martingale, so the chance of
     EVER falling to a share x of the start is at most x^R. Zero when there is no growth. */
  function ruinExponent(p, up, down) {
    if (down <= 0) return 0;
    var g = p * Math.log(up) + (1 - p) * Math.log(down);
    if (up <= 1 || g <= 0) return 0;
    if (p === 1) return Infinity;
    function f(R) { return p * Math.exp(-R * Math.log(up)) + (1 - p) * Math.exp(-R * Math.log(down)) - 1; }
    var hi = 1; while (f(hi) < 0 && hi < 1e6) hi *= 2;
    var lo = hi / 2; if (f(lo) > 0) { lo = 0; var k = hi; while (f(k) >= 0 && k > 1e-9) k /= 2; lo = k; }
    for (var i = 0; i < 200; i++) { var m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; }
    return (lo + hi) / 2;
  }
  function ruin(p, win, loss, cost, risk, n, floor) {
    need(risk > 0 && risk <= 1, 'Risk per trade must be above 0% and at most 100%.');
    need(Math.floor(n) === n && n >= 1 && n <= 2000, 'Number of trades must be a whole number from 1 to 2,000.');
    need(floor > 0 && floor < 1, 'The ruin level must be between 0% and 100% of the start.');
    var e = edge(p, win, loss, cost), up = 1 + risk * e.win / loss, down = 1 - risk * e.loss / loss;
    var x = S.exact(n, p, up, down, floor), R = ruinExponent(p, Math.max(up, 0), down);
    return { edge: e, up: up, down: down, ruin: x.ruin, below: x.below, exponent: R, ever: R === 0 ? 1 : Math.pow(floor, R), growth: down > 0 && up > 0 ? p * Math.log(up) + (1 - p) * Math.log(down) : -Infinity };
  }
  /* Largest risk, on a grid of 0.01%, that keeps the exact chance of ruin within `limit`. */
  function riskFor(limit, p, win, loss, cost, n, floor) {
    var a = 0, b = 10000;
    while (b - a > 1) { var m = (a + b) >> 1; if (ruin(p, win, loss, cost, m / 10000, n, floor).ruin <= limit) a = m; else b = m; }
    return a / 10000;
  }

  /* f: share of the account lost on a losing trade, costs included. */
  function kelly(p, win, loss, cost) {
    var e = edge(p, win, loss, cost), b = e.payoff, f = b > 0 ? p - (1 - p) / b : -Infinity;
    function growth(x) { return x >= 1 ? (p === 1 ? Math.log(1 + x * b) : -Infinity) : p * Math.log(1 + x * b) + (1 - p) * Math.log(1 - x); }
    return { edge: e, full: f, growth: growth, doubling: f > 0 ? Math.LN2 / growth(f) : Infinity, exponent: function (x) { return ruinExponent(p, 1 + x * b, 1 - x); } };
  }

  function cagr(start, end, years) {
    need(start > 0 && end > 0, 'Both values must be above zero.'); need(years > 0 && isFinite(years), 'Years must be above zero.');
    return Math.pow(end / start, 1 / years) - 1;
  }

  /* ---- one return series, as fractions ---- */
  function stats(r, ppy, target) {
    returns(r, 2);
    var n = r.length, t = Math.pow(1 + (target || 0), 1 / ppy) - 1, m = M.mean(r), sd = M.sd(r), ex = m - t;
    var down = Math.sqrt(M.sum(r.map(function (v) { var d = Math.min(0, v - t); return d * d; })) / n), losers = r.filter(function (v) { return v < t; });
    var eq = M.equityFromReturns(r), dd = M.drawdowns(eq), g = Math.pow(eq[n], ppy / n) - 1;
    return { n: n, mean: m, sd: sd, target: t, downside: down, downsideWrong: losers.length ? Math.sqrt(M.sum(losers.map(function (v) { return (v - t) * (v - t); })) / losers.length) : 0, losers: losers.length,
      vol: sd * Math.sqrt(ppy), sharpe: sd > 1e-12 ? ex / sd * Math.sqrt(ppy) : NaN, sortino: down > 1e-12 ? ex / down * Math.sqrt(ppy) : NaN, cagr: g, total: eq[n] - 1, maxDrawdown: dd.maxDrawdown, equity: eq };
  }
  /* Moving-block bootstrap of f(series). Sorted values. */
  function bootstrap(r, block, reps, seed, f) {
    var n = r.length, out = [];
    need(Math.floor(block) === block && block >= 1 && block <= n, 'Block length must be a whole number from 1 to the number of returns.');
    for (var i = 0; i < reps; i++) {
      var u = S.stream(seed, i), x = new Array(n);
      for (var t = 0; t < n;) { var j = Math.floor(u() * (n - block + 1)); for (var k = 0; k < block && t < n; k++) x[t++] = r[j + k]; }
      var v = f(x); if (isFinite(v)) out.push(v);
    }
    return out.sort(function (a, b) { return a - b; });
  }
  function quickSharpe(x, t, ppy) { var n = x.length, s = 0, q = 0; for (var i = 0; i < n; i++) { s += x[i]; q += x[i] * x[i]; } var m = s / n, v = (q - n * m * m) / (n - 1); return v > 1e-24 ? (m - t) / Math.sqrt(v) * Math.sqrt(ppy) : NaN; }

  function rolling(r, w, ppy) {
    returns(r, 3); need(Math.floor(w) === w && w >= 2 && w <= r.length, 'The window must be a whole number from 2 to the number of returns (' + r.length + ').');
    var out = [];
    for (var i = w; i <= r.length; i++) {
      var x = r.slice(i - w, i), g = x.reduce(function (a, v) { return a * (1 + v); }, 1), s = M.sd(x);
      out.push({ end: i, total: g - 1, annual: Math.pow(g, ppy / w) - 1, vol: s * Math.sqrt(ppy), sharpe: s > 1e-12 ? M.mean(x) / s * Math.sqrt(ppy) : NaN });
    }
    return out;
  }

  function robustness(r, ppy, parts, cost, trades, seed) {
    returns(r, 24); need(Math.floor(parts) === parts && parts >= 2 && parts <= 12 && r.length / parts >= 5, 'Use 2 to 12 parts with at least five returns in each.');
    var n = r.length, all = stats(r, ppy, 0), block = Math.max(1, Math.round(Math.cbrt(n))), seg = [];
    for (var k = 0; k < parts; k++) { var a = Math.round(k * n / parts), b = Math.round((k + 1) * n / parts), s = stats(r.slice(a, b), ppy, 0); seg.push({ from: a + 1, to: b, total: s.total, sharpe: s.sharpe, maxDrawdown: s.maxDrawdown }); }
    var order = r.map(function (v, i) { return [v, i]; }).sort(function (x, y) { return y[0] - x[0]; });
    function without(m) { var gone = {}; order.slice(0, m).forEach(function (o) { gone[o[1]] = 1; }); return stats(r.map(function (v, i) { return gone[i] ? 0 : v; }), ppy, 0); }
    var drop = [1, Math.max(1, Math.round(n * .01)), Math.max(2, Math.round(n * .05))].filter(function (v, i, a) { return a.indexOf(v) === i; }).map(function (m) { var s = without(m); return { removed: m, cagr: s.cagr, sharpe: s.sharpe }; });
    var per = trades / ppy * cost, costs = [0, 1, 2, 4].map(function (m) { var s = stats(r.map(function (v) { return Math.max(-.999999, v - per * m); }), ppy, 0); return { times: m, cagr: s.cagr, sharpe: s.sharpe }; });
    var sh = bootstrap(r, block, 2000, seed, function (x) { return quickSharpe(x, 0, ppy); });
    var dd = bootstrap(r, block, 1000, seed + 1, function (x) { var e = 1, p = 1, d = 0; for (var i = 0; i < x.length; i++) { e *= 1 + x[i]; if (e > p) p = e; else if (1 - e / p > d) d = 1 - e / p; } return d; });
    var half = Math.floor(n / 2), first = stats(r.slice(0, half), ppy, 0), last = stats(r.slice(half), ppy, 0), q = S.quantile, up = seg.filter(function (s) { return s.total > 0; }).length;
    var checks = [['The Sharpe range stays above zero', q(sh, .05) > 0], ['Positive in at least 80% of the parts', up >= Math.ceil(parts * .8 - 1e-9)], ['Still positive without the best 5% of periods', drop[drop.length - 1].cagr > 0],
      ['Still positive at twice the cost', costs[2].cagr > 0], ['Second half keeps at least half of the first half\'s Sharpe', first.sharpe > 0 && last.sharpe >= first.sharpe / 2]];
    return { all: all, block: block, segments: seg, positive: up, drop: drop, costs: costs, perPeriod: per, sharpe: [q(sh, .05), q(sh, .5), q(sh, .95)], drawdown: [q(dd, .5), q(dd, .95)], first: first.sharpe, last: last.sharpe, checks: checks, passed: checks.filter(function (c) { return c[1]; }).length };
  }

  /* ---- tables of several series ---- */
  /* First column may hold dates. Returns {names, rows (numbers), dates|null}. Nothing is dropped silently. */
  function parseTable(text, minCols) {
    var lines = String(text).replace(/^\ufeff/, '').split(/\r\n|\n|\r/).map(function (l, i) { return [i + 1, l]; }).filter(function (l) { return l[1].trim(); });
    need(lines.length, 'This box is empty.');
    var all = lines.map(function (l) { return l[1]; }).join('\n'), sep = all.indexOf('\t') > -1 ? /\t/ : all.indexOf(';') > -1 ? /;/ : all.indexOf(',') > -1 ? /,/ : /\s+/;
    var dec = String(sep) === '/;/' || String(sep) === '/\\t/';
    var val = function (t) { t = t.trim().replace(/^"|"$/g, '').replace(/[%\s]/g, '').replace(/\u2212/g, '-'); if (dec && /^-?\d+,\d+$/.test(t)) t = t.replace(',', '.'); return /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(t) && isFinite(Number(t)) ? Number(t) : NaN; };
    var cells = lines.map(function (l) { return l[1].trim().split(sep).map(function (t) { return t.trim().replace(/^"|"$/g, ''); }); });
    var isDate = function (t) { return /^\d{4}[-\/]?\d{2}([-\/]?\d{2})?$/.test(t) || /^\d{1,2}[.\/-]\d{1,2}[.\/-]\d{2,4}$/.test(t) || /^[A-Za-z]{3,9}[ -]\d{2,4}$/.test(t); };
    // A first row with a number in it is data. Taking it for a header would lose it without a word.
    var head = cells[0].some(function (t) { return isNaN(val(t)) && !isDate(t); }) && !cells[0].some(function (t, j) { return !isNaN(val(t)); }) ? cells.shift() : null; if (head) lines.shift();
    need(cells.length, 'There is a header and no rows.');
    var dated = cells.every(function (c) { return isDate(c[0]); }) && (cells.some(function (c) { return isNaN(val(c[0])); }) || !!(head && /date|month|day|time|period/i.test(head[0]))), w = cells[0].length;
    cells.forEach(function (c, i) { need(c.length === w, 'Line ' + lines[i][0] + ' has ' + c.length + ' columns and the first row has ' + w + '.'); });
    if (head) need(head.length === w, 'The header has ' + head.length + ' names and the rows have ' + w + ' columns.');
    var k = dated ? 1 : 0; need(w - k >= (minCols || 1), 'At least ' + (minCols || 1) + ' columns of numbers are needed.');
    need(w - k <= 60, 'The limit is 60 columns.'); need(cells.length <= 20000, 'The limit is 20,000 rows.');
    var rows = cells.map(function (c, i) { return c.slice(k).map(function (t, j) { var v = val(t); need(!isNaN(v), 'Line ' + lines[i][0] + ', column ' + (j + k + 1) + ' is ' + (t ? 'not a number: "' + t.slice(0, 18) + '".' : 'empty.')); return v; }); });
    return { names: rows[0].map(function (_, j) { return head && head[j + k] ? head[j + k] : 'Series ' + (j + 1); }), rows: rows, dates: dated ? cells.map(function (c) { return c[0]; }) : null };
  }
  /* Columns of per-period returns, from returns in % or from prices. */
  function toReturns(t, kind) {
    var cols = t.names.map(function (_, j) { return t.rows.map(function (r) { return r[j]; }); });
    if (kind === 'prices') {
      cols.forEach(function (c, j) { c.forEach(function (v, i) { need(v > 0, t.names[j] + ' has a price of zero or less in row ' + (i + 1) + '.'); }); });
      return { names: t.names, cols: cols.map(function (c) { return c.slice(1).map(function (v, i) { return v / c[i] - 1; }); }), dates: t.dates ? t.dates.slice(1) : null };
    }
    cols = cols.map(function (c) { return c.map(function (v) { return v / 100; }); });
    cols.forEach(function (c, j) { c.forEach(function (v, i) { need(v > -1, t.names[j] + ' has a return of -100% or worse in row ' + (i + 1) + '. If these are prices, say so above.'); }); });
    return { names: t.names, cols: cols, dates: t.dates };
  }

  function ranks(a) {
    var o = a.map(function (v, i) { return [v, i]; }).sort(function (x, y) { return x[0] - y[0]; }), r = new Array(a.length);
    for (var i = 0; i < o.length;) { var j = i; while (j + 1 < o.length && o[j + 1][0] === o[i][0]) j++; for (var k = i; k <= j; k++) r[o[k][1]] = (i + j) / 2 + 1; i = j + 1; }
    return r;
  }
  function pearson(a, b) {
    var ma = M.mean(a), mb = M.mean(b), sab = 0, sa = 0, sb = 0;
    for (var i = 0; i < a.length; i++) { var x = a[i] - ma, y = b[i] - mb; sab += x * y; sa += x * x; sb += y * y; }
    return sab / Math.sqrt(sa * sb);
  }
  function correlation(names, cols, method) {
    var n = cols[0].length, k = cols.length;
    need(k >= 2, 'At least two series are needed.'); need(n >= 4, 'At least four observations are needed.');
    cols.forEach(function (c, j) { need(M.sd(c) > 1e-14, names[j] + ' never changes, so its correlation with anything is undefined.'); });
    var x = method === 'spearman' ? cols.map(ranks) : cols, C = x.map(function (a, i) { return x.map(function (b, j) { return i === j ? 1 : Math.max(-1, Math.min(1, pearson(a, b))); }); });
    var pairs = [], sq = 0, half = 1.959963984540054 * (method === 'spearman' ? 1.03 : 1) / Math.sqrt(n - 3);           // Fieller's factor for ranks
    for (var i = 0; i < k; i++) for (var j = 0; j < k; j++) { sq += C[i][j] * C[i][j]; if (j > i) { var z = Math.atanh(Math.max(-.9999999, Math.min(.9999999, C[i][j]))); pairs.push({ a: names[i], b: names[j], r: C[i][j], low: Math.tanh(z - half), high: Math.tanh(z + half) }); } }
    pairs.sort(function (a, b) { return b.r - a.r; });
    return { n: n, matrix: C, pairs: pairs, average: M.mean(pairs.map(function (p) { return p.r; })), bets: k * k / sq, sds: cols.map(M.sd) };
  }

  /* Probability of backtest overfitting by combinatorially symmetric cross-validation
     (Bailey, Borwein, Lopez de Prado, Zhu 2017). cols: one return series per version. */
  function pbo(cols, blocks) {
    var N = cols.length, T = cols[0].length;
    need(N >= 2, 'At least two strategy versions are needed.'); need(blocks >= 2 && blocks <= 16 && blocks % 2 === 0, 'The number of blocks must be even, from 2 to 16.');
    var len = Math.floor(T / blocks); need(len >= 2, 'Too few rows: ' + blocks + ' blocks need at least ' + 2 * blocks + ' rows.');
    var sum = [], sq = [], used = len * blocks, half = blocks / 2, out = [], sel = [], lost = 0, picks = new Array(N).fill(0);
    for (var b = 0; b < blocks; b++) { sum.push(new Float64Array(N)); sq.push(new Float64Array(N)); for (var t = b * len; t < (b + 1) * len; t++) for (var j = 0; j < N; j++) { var v = cols[j][t]; sum[b][j] += v; sq[b][j] += v * v; } }
    var n = half * len;
    function sharpe(s, q) { var m = s / n, x = (q - n * m * m) / (n - 1); return x > 1e-24 ? m / Math.sqrt(x) : 0; }
    (function walk(from) {
      if (sel.length < half) { for (var b = from; b <= blocks - (half - sel.length); b++) { sel.push(b); walk(b + 1); sel.pop(); } return; }
      var inn = new Float64Array(N), io = new Float64Array(N), best = 0, j, bb;
      for (j = 0; j < N; j++) { var s1 = 0, q1 = 0, s2 = 0, q2 = 0; for (bb = 0; bb < blocks; bb++) if (sel.indexOf(bb) > -1) { s1 += sum[bb][j]; q1 += sq[bb][j]; } else { s2 += sum[bb][j]; q2 += sq[bb][j]; } inn[j] = sharpe(s1, q1); io[j] = sharpe(s2, q2); if (inn[j] > inn[best]) best = j; }
      var less = 0, same = 0; for (j = 0; j < N; j++) { if (io[j] < io[best]) less++; else if (io[j] === io[best]) same++; }
      var w = (less + (same + 1) / 2) / (N + 1);                                // relative rank out of sample, 1/(N+1) worst
      picks[best]++; if (io[best] < 0) lost++; out.push({ logit: Math.log(w / (1 - w)), rank: w, inside: inn[best], outside: io[best] });
    })(0);
    return { pbo: out.filter(function (o) { return o.logit <= 1e-12; }).length / out.length, loss: lost / out.length, splits: out, used: used, dropped: T - used, perBlock: len, inside: M.mean(out.map(function (o) { return o.inside; })), outside: M.mean(out.map(function (o) { return o.outside; })), picks: picks };
  }

  /* Portfolio over time. w: target weights, every: periods between rebalances (0 = never), cost: share of value traded. */
  function backtest(cols, w, every, cost, ppy) {
    var k = cols.length, n = cols[0].length, total = M.sum(w);
    need(w.length === k, 'You entered ' + w.length + ' weights for ' + k + ' assets.');
    w.forEach(function (x, i) { need(isFinite(x) && x >= 0, 'Weight ' + (i + 1) + ' is negative. This simulator holds long positions only.'); });
    need(total > 0 && total <= 1.0005, 'The weights add to ' + (100 * total).toFixed(1) + '%. They must be above 0% and at most 100%; anything below 100% stays in cash.');
    need(every >= 0 && Math.floor(every) === every, 'The rebalancing interval must be a whole number.'); need(cost >= 0 && cost < .5, 'Trading cost is out of range.');
    var V = 1 - total * cost, h = w.map(function (x) { return x * V; }), cash = V - M.sum(h), paid = total * cost, traded = total, eq = [1], r = [], times = 0;
    for (var t = 0; t < n; t++) {
      for (var i = 0; i < k; i++) h[i] *= 1 + cols[i][t];
      V = M.sum(h) + cash;
      if (every && (t + 1) % every === 0 && t < n - 1) {
        var move = 0; for (i = 0; i < k; i++) move += Math.abs(h[i] - w[i] * V);
        var c = move * cost; paid += c; traded += move / V; times++; V -= c;
        for (i = 0; i < k; i++) h[i] = w[i] * V; cash = V - M.sum(h);
      }
      r.push(V / eq[t] - 1); eq.push(V);
    }
    return { equity: eq, returns: r, paid: paid, turnover: traded / (n / ppy), rebalances: times, weights: h.map(function (x) { return x / V; }), cash: cash / V };
  }

  return { edge: edge, expectancy: expectancy, ruinExponent: ruinExponent, ruin: ruin, riskFor: riskFor, kelly: kelly, cagr: cagr, stats: stats, bootstrap: bootstrap, quickSharpe: quickSharpe, rolling: rolling,
    robustness: robustness, parseTable: parseTable, toReturns: toReturns, ranks: ranks, correlation: correlation, pbo: pbo, backtest: backtest };
});

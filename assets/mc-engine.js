/* Monte Carlo trading simulator: the calculations. No DOM, no network.
   The same file runs in the page (parsing), in a Web Worker (simulation) and in
   Node (scripts/test_mc.js). Errors meant for the reader are RangeErrors.

   One convention everywhere: a path starts at 1, each trade multiplies it, and
   costs and position size are folded into that multiplier once, in prepare(). */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.QMSim = api;
  if (typeof WorkerGlobalScope !== 'undefined' && root instanceof WorkerGlobalScope) {
    root.onmessage = function (e) {
      try { root.postMessage({ done: api.simulate(e.data, function (f) { root.postMessage({ progress: f }); }) }); }
      catch (x) { if (!(x instanceof RangeError)) throw x; root.postMessage({ error: x.message }); }
    };
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var EPS = 1e-12, MAX_STEPS = 1e8, MODES = ['parametric', 'bootstrap', 'block', 'shuffle'];
  function need(ok, msg) { if (!ok) throw new RangeError(msg); }

  /* ---- random numbers: sfc32, one independent stream per path, so the answer
     depends on the seed alone and not on how the work was split. ---- */
  function mix(h) {                                 // splitmix32 finaliser
    h = Math.imul(h ^ h >>> 16, 0x21f0aaad); h = Math.imul(h ^ h >>> 15, 0x735a2d97);
    return (h ^ h >>> 15) >>> 0;
  }
  function stream(seed, path) {
    var s = mix((seed >>> 0) + 0x9e3779b9 | 0), a = mix(s ^ path), b = mix(a + 0x9e3779b9 | 0), c = mix(b + path | 0), d = 1;
    function next() {
      var t = (a + b | 0) + d | 0; d = d + 1 | 0;
      a = b ^ b >>> 9; b = c + (c << 3) | 0; c = c << 21 | c >>> 11; c = c + t | 0;
      return (t >>> 0) / 4294967296;
    }
    for (var i = 0; i < 12; i++) next();
    return next;
  }

  /* ---- one path, used by the tests and by anyone checking a sequence by hand ---- */
  function walk(returns, start) {
    var e = start, peak = start, dd = 0, low = start, curve = [e];
    for (var i = 0; i < returns.length; i++) {
      e = e * (1 + returns[i]);
      if (e <= 0) e = 0;
      if (e > peak) peak = e;
      dd = Math.max(dd, 1 - e / peak); low = Math.min(low, e); curve.push(e);
      if (e === 0) break;                           // bankrupt: no further trades
    }
    return { final: e, maxDrawdown: dd, lowest: low, curve: curve, trades: curve.length - 1 };
  }

  /* ---- inputs to multipliers ----
     o.mode          parametric | bootstrap | block | shuffle
     o.winRate       0..1        o.win, o.loss, o.cost   average win, loss, cost: any one unit
     o.risk          share of equity lost on an average losing trade, before cost
     o.trades        list of results, for the three historical modes
     o.unit          'pct' (return on the account) | 'r' (multiples of risk) | 'money'
     o.n, o.sims, o.seed, o.ruin (share of start), o.block, o.sizes (multiples of the size) */
  function prepare(o) {
    need(MODES.indexOf(o.mode) > -1, 'Choose a simulation method.');
    need(isFinite(o.sims) && Math.floor(o.sims) === o.sims && o.sims >= 100 && o.sims <= 100000, 'Simulations must be a whole number from 100 to 100,000.');
    need(isFinite(o.seed) && Math.floor(o.seed) === o.seed && o.seed >= 0 && o.seed <= 4294967295, 'The seed must be a whole number from 0 to 4294967295.');
    need(isFinite(o.ruin) && o.ruin >= 0 && o.ruin < 1, 'The ruin level must be at least 0% and below 100% of the starting capital.');
    need(isFinite(o.cost) && o.cost >= 0, 'Costs cannot be negative.');
    var sizes = o.sizes && o.sizes.length ? o.sizes.slice() : [1], base;
    sizes.forEach(function (m) { need(isFinite(m) && m > 0 && m <= 100, 'Position sizes to compare must be above 0 and at most 100.'); });
    if (sizes.indexOf(1) < 0) sizes.push(1);
    sizes = sizes.filter(function (m, i) { return sizes.indexOf(m) === i; }).sort(function (a, b) { return a - b; });
    need(sizes.length <= 8, 'Compare at most eight position sizes.');
    var usesRisk = o.mode === 'parametric' || o.unit !== 'pct';
    if (usesRisk) need(isFinite(o.risk) && o.risk > 0 && o.risk <= 1, 'Risk per trade must be above 0% and at most 100%.');
    var n = o.n, hist = o.mode !== 'parametric', avgLoss = null;
    if (!hist) {
      need(isFinite(o.winRate) && o.winRate >= 0 && o.winRate <= 1, 'Win rate must be between 0% and 100%.');
      need(isFinite(o.win) && o.win >= 0, 'The average win cannot be negative.');
      need(isFinite(o.loss) && o.loss > 0, 'The average loss must be above zero. Enter it as a positive number.');
      base = [-o.risk * (o.loss + o.cost) / o.loss, o.risk * (o.win - o.cost) / o.loss];     // [loss, win]
    } else {
      var x = o.trades || [];
      need(x.length >= 2, 'Paste or open at least two trades.');
      need(x.every(function (v) { return typeof v === 'number' && isFinite(v); }), 'Every trade must be a finite number.');
      if (o.unit === 'money') {
        var L = x.filter(function (v) { return v < 0; });
        need(L.length, 'Money results are sized by the average losing trade, and this list has no losing trade. Use "return on the account" instead.');
        avgLoss = -L.reduce(function (s, v) { return s + v; }, 0) / L.length;
      }
      base = x.map(function (v) {
        return o.unit === 'pct' ? (v - o.cost) / 100 : o.unit === 'r' ? o.risk * (v - o.cost) : o.risk * (v - o.cost) / avgLoss;
      });
      if (o.mode === 'shuffle') n = x.length;
      if (o.mode === 'block') need(Math.floor(o.block) === o.block && o.block >= 1 && o.block <= x.length, 'Block length must be a whole number from 1 to the number of trades in your list (' + x.length + ').');
    }
    need(isFinite(n) && Math.floor(n) === n && n >= 1 && n <= 10000, 'Number of trades must be a whole number from 1 to 10,000.');
    need(n * o.sims <= MAX_STEPS, 'That is ' + (n * o.sims / 1e6).toFixed(0) + ' million simulated trades. Keep trades times simulations at or below 100 million.');
    return { mode: o.mode, n: n, sims: o.sims, seed: o.seed, ruin: o.ruin, block: o.block, winRate: o.winRate, base: base, sizes: sizes, risk: usesRisk ? o.risk : null, avgLoss: avgLoss,
      /* What chance can change. 'constant': nothing at all. 'order': the way there, not the end. */
      kind: (hist ? base.every(function (r) { return r === base[0]; }) : o.winRate === 0 || o.winRate === 1 || base[0] === base[1]) ? 'constant' : o.mode === 'shuffle' ? 'order' : 'random',
      ev: hist ? base.reduce(function (s, r) { return s + r; }, 0) / base.length : o.winRate * base[1] + (1 - o.winRate) * base[0] };
  }

  /* Linear interpolation between order statistics: numpy's default. */
  function quantile(sorted, q) {
    var k = (sorted.length - 1) * q, i = Math.floor(k), v = sorted[i];
    return i + 1 < sorted.length ? v + (sorted[i + 1] - v) * (k - i) : v;
  }
  var QS = [0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99], LOSSES = [0.1, 0.2, 0.3, 0.5];
  function five(sorted) { return [0.05, 0.25, 0.5, 0.75, 0.95].map(function (q) { return quantile(sorted, q); }); }

  function simulate(o, progress) {
    var c = prepare(o), n = c.n, S = c.sims, K = c.sizes.length, one = c.sizes.indexOf(1);
    var F = c.sizes.map(function (m) { return Float64Array.from(c.base, function (r) { return 1 + m * r; }); });
    var lose = Uint8Array.from(c.base, function (r) { return r < 0 ? 1 : 0; });
    var steps = Math.min(n, 120), at = []; for (var i = 0; i <= steps; i++) at.push(Math.round(i * n / steps));
    var grid = new Float32Array((steps + 1) * S);              // base size, one row per checkpoint
    var fin = F.map(function () { return new Float64Array(S); }), dd = F.map(function () { return new Float64Array(S); });
    var ruined = new Float64Array(K), broke = new Float64Array(K), run = new Uint16Array(S), lost = LOSSES.map(function () { return 0; });
    var idx = new Int32Array(n), m = c.base.length, tick = Math.max(1, Math.floor(S / 50));
    // Reordering cannot change a product, so every shuffled path must end on one value, not on rounding noise around it.
    var fixed = c.mode === 'shuffle' ? F.map(function (f) { return f.reduce(function (p, v) { return v <= 0 ? 0 : p * v; }, 1); }) : null;
    for (var s = 0; s < S; s++) {
      var u = stream(c.seed, s), j, k, t;
      if (c.mode === 'parametric') for (t = 0; t < n; t++) idx[t] = u() < c.winRate ? 1 : 0;
      else if (c.mode === 'bootstrap') for (t = 0; t < n; t++) idx[t] = Math.floor(u() * m);
      else if (c.mode === 'block') for (t = 0; t < n;) { j = Math.floor(u() * (m - c.block + 1)); for (k = 0; k < c.block && t < n; k++) idx[t++] = j + k; }
      else { for (t = 0; t < n; t++) idx[t] = t; for (t = n - 1; t > 0; t--) { j = Math.floor(u() * (t + 1)); k = idx[t]; idx[t] = idx[j]; idx[j] = k; } }
      for (k = 0; k < K; k++) {
        var f = F[k], e = 1, peak = 1, worst = 0, low = 1, g = 1, r = 0, best = 0, own = k === one;
        if (own) grid[s] = 1;
        for (t = 0; t < n; t++) {
          e *= f[idx[t]];
          if (e <= 0) e = 0;
          if (e > peak) peak = e;
          else { var d = 1 - e / peak; if (d > worst) worst = d; if (e < low) low = e; }
          if (own) {
            if (lose[idx[t]]) { if (++r > best) best = r; } else r = 0;
            if (t + 1 === at[g]) { grid[g * S + s] = e; g++; }
          }
          if (e === 0) { broke[k]++; break; }                  // the rest of the grid row is already zero
        }
        fin[k][s] = fixed && e > 0 ? fixed[k] : e; dd[k][s] = worst;
        if (low <= c.ruin * (1 + EPS)) ruined[k]++;
        if (own) { run[s] = best; for (j = 0; j < LOSSES.length; j++) if (low <= (1 - LOSSES[j]) * (1 + EPS)) lost[j]++; }
      }
      if (progress && s % tick === tick - 1) progress((s + 1) / S * 0.9);
    }
    var bands = at.map(function (_, g) { return five(grid.slice(g * S, g * S + S).sort()); });
    var paths = []; for (i = 0; i < Math.min(40, S); i++) paths.push(at.map(function (_, g) { return grid[g * S + i]; }));
    var levels = F.map(function (f, k) {
      var a = fin[k].slice().sort(), b = dd[k].slice().sort(), below = 0, above = 0, atFloor = 0, sum = 0, tail = 0, worst = Math.max(1, Math.ceil(0.05 * S - 1e-9)), med = quantile(a, 0.5), over = 0, under = 0;
      for (var i = 0; i < S; i++) {
        if (a[i] < 1 - 1e-9) below++; else if (a[i] > 1 + 1e-9) above++;
        if (a[i] <= c.ruin * (1 + 1e-9)) atFloor++;
        if (a[i] > med * (1 + 1e-9)) over++; else if (a[i] < med * (1 - 1e-9)) under++;
        sum += a[i]; if (i < worst) tail += a[i];
      }
      var ex = c.mode === 'parametric' ? exact(n, c.winRate, f[1], f[0], c.ruin) : null;
      return { size: c.sizes[k], risk: c.risk === null ? null : c.risk * c.sizes[k], final: five(a), mean: sum / S, drawdown: five(b),
        percentiles: QS.map(function (q) { return [q, quantile(a, q), quantile(b, q)]; }), min: a[0], max: a[S - 1], profit: above / S, atFloor: atFloor / S, shortfall: tail / worst - 1,
        ties: { above: over / S, below: under / S, equal: 1 - (over + under) / S }, deeper: LOSSES.map(function (x) { var i = 0, z = S; while (i < z) { var mid = (i + z) >> 1; if (b[mid] >= x - 1e-12) z = mid; else i = mid + 1; } return [x, (S - i) / S]; }),
        below: below / S, ruin: ruined[k] / S, bankrupt: broke[k] / S, exact: ex, finals: k === one ? a : null, drawdowns: k === one ? b : null };
    });
    var longest = Array.from(run).sort(function (a, b) { return a - b; });
    var q = [0.5, 0.95].map(function (p) { return longest[Math.min(S - 1, Math.ceil(p * S) - 1)]; }), table = [];
    for (i = 1; i <= Math.min(longest[S - 1], 60); i++) table.push([i, longest.filter(function (v) { return v >= i; }).length / S]);
    if (progress) progress(1);
    var e1 = c.mode === 'parametric' && n <= 3000 ? LOSSES.map(function (x) { return exact(n, c.winRate, F[one][1], F[one][0], 1 - x).ruin; }) : null;
    return { lost: LOSSES.map(function (x, i) { return [x, lost[i] / S, e1 ? e1[i] : null]; }), config: { kind: c.kind, ev: c.ev, mode: c.mode, n: n, sims: S, seed: c.seed, ruin: c.ruin, block: c.block, risk: c.risk, avgLoss: c.avgLoss, lossRate: c.mode === 'parametric' ? (c.base[1] < 0 ? 1 : 1 - c.winRate) : lose.reduce(function (s, v) { return s + v; }, 0) / m },
      at: at, bands: bands, paths: paths, levels: levels, base: one, streak: { median: q[0], p95: q[1], table: table } };
  }

  /* Win/loss paths recombine, because only the number of wins matters. So the two
     headline probabilities have exact answers, which check the simulation. */
  function exact(n, p, up, down, ruin) {
    var q = 1 - p;
    var mean = Math.pow(p * Math.max(0, up) + q * Math.max(0, down), n);
    if (down <= 0) {                                             // one loss ends everything
      var alive = Math.pow(p, n);
      return { mean: mean, atFloor: up >= 1 || Math.pow(up, n) > ruin ? 1 - alive : 1, below: up >= 1 - EPS ? 1 - alive : 1, ruin: up >= 1 || Math.pow(up, n) > ruin ? 1 - alive : 1 };
    }
    if (up <= 0) return { mean: mean, atFloor: 1, below: 1, ruin: 1 };
    var lu = Math.log(up), ld = Math.log(down), floor = ruin > 0 ? Math.log(ruin) + 1e-12 : -Infinity;
    var live = new Float64Array(n + 2), all = new Float64Array(n + 2), hit = 0, below = 0, atFloor = 0; live[0] = all[0] = 1;
    for (var t = 1; t <= n; t++) {
      for (var w = t; w >= 0; w--) {
        all[w] = all[w] * q + (w ? all[w - 1] * p : 0);
        live[w] = live[w] * q + (w ? live[w - 1] * p : 0);
        if (live[w] && w * lu + (t - w) * ld <= floor) { hit += live[w]; live[w] = 0; }
      }
    }
    for (w = 0; w <= n; w++) { var z = w * lu + (n - w) * ld; if (z < -1e-9) below += all[w]; if (z <= floor) atFloor += all[w]; }
    return { mean: mean, atFloor: Math.min(1, atFloor), below: Math.min(1, below), ruin: Math.min(1, hit) };
  }
  /* 95% Wilson interval for a simulated share. */
  function wilson(p, n) {
    var z = 1.959963984540054, a = 1 + z * z / n, mid = (p + z * z / (2 * n)) / a, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / a;
    return [Math.max(0, mid - h), Math.min(1, mid + h)];
  }

  /* ---- a scenario from a link. Only the settings below are accepted, each within
     its range. Balances, trades and anything unknown are dropped, never shown. ---- */
  var SHARED = ['mode', 'win', 'avgwin', 'avgloss', 'unit', 'example', 'block', 'risk', 'cost', 'ruin', 'n', 'sims', 'seed', 'sizes'];
  var RANGE = { win: [0, 100], avgwin: [0, 1e9], avgloss: [1e-9, 1e9], block: [1, 1e5, 1], risk: [0.0001, 100], cost: [0, 1e9], ruin: [0, 99.99], n: [1, 10000, 1], sims: [100, 100000, 1], seed: [0, 4294967295, 1] };
  var WORDS = { mode: MODES, unit: ['pct', 'r', 'money'], example: ['forty', 'alternating', 'clustered'] };
  function scenario(text) {
    var got = {}, dropped = 0, p = new URLSearchParams(String(text || '').slice(0, 600));
    p.forEach(function (v, k) {
      v = v.trim(); var r = RANGE[k], ok = false;
      if (r) { ok = /^\d+(\.\d+)?$/.test(v) && v.length < 20 && +v >= r[0] && +v <= r[1] && (!r[2] || +v % 1 === 0); }
      else if (WORDS[k]) ok = WORDS[k].indexOf(v) > -1;
      else if (k === 'sizes') { var s = v.split(/[\s,;]+/); ok = s.length <= 8 && s.every(function (x) { return /^\d+(\.\d+)?$/.test(x) && +x > 0 && +x <= 100; }); v = s.join(' '); }
      if (ok) got[k] = v; else dropped++;
    });
    if (got.mode && got.mode !== 'parametric' && !got.example) got.example = 'forty';
    var q = new URLSearchParams(); SHARED.forEach(function (k) { if (got[k] !== undefined) q.set(k, got[k]); });
    return { values: got, dropped: dropped, text: q.toString() };
  }

  /* ---- reading pasted text or a CSV file. Rows are never dropped silently. ---- */
  function cell(t, sep) {
    t = t.trim().replace(/^"(.*)"$/, '$1').trim();
    var neg = /^\(.*\)$/.test(t); if (neg) t = t.slice(1, -1);
    t = t.replace(/[$\u20ac\u00a3\u20ba%\s\u00a0]/g, '').replace(/\u2212/g, '-').replace(/[rR]$/, '');
    if (sep !== ',' && /^[+-]?\d+,\d+$/.test(t)) t = t.replace(',', '.');                      // decimal comma
    else if (/^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$/.test(t)) t = t.replace(/,/g, '');                 // thousands
    var v = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(t) ? Number(t) : NaN;
    if (!isFinite(v)) return NaN;                                                                // 1e999 is not a result
    return neg ? -v : v;
  }
  function split(line, sep) {
    if (sep === ' ') return line.trim().split(/\s+/);
    var out = [], cur = '', q = false;
    for (var i = 0; i < line.length; i++) {
      var ch = line[i];
      if (ch === '"') { q = !q; cur += ch; } else if (ch === sep && !q) { out.push(cur); cur = ''; } else cur += ch;
    }
    need(!q, 'A quotation mark is opened and never closed: "' + line.slice(0, 30) + '".');
    out.push(cur);
    return out;
  }
  function parseTrades(text, column) {
    var lines = String(text).replace(/^\ufeff/, '').split(/\r\n|\n|\r/), rows = [];
    lines.forEach(function (l, i) { if (l.trim()) rows.push([i + 1, l]); });
    need(rows.length, 'There is nothing to read. Paste one result per trade, or open a CSV file.');
    var body = rows.map(function (r) { return r[1]; }).join('\n');
    var sep = body.indexOf('\t') > -1 ? '\t' : body.indexOf(';') > -1 ? ';' : body.replace(/"[^"]*"/g, '').indexOf(',') > -1 ? ',' : /^[\s\d.+\-%()eErR\u2212]+$/.test(body) ? ' ' : ',';
    var cells = rows.map(function (r) { return split(r[1], sep); });
    var width = Math.max.apply(null, cells.map(function (c) { return c.length; })), values, name = null, columns = null;
    var listLike = sep === ' ' || cells.length === 1 || cells.every(function (c) { return c.filter(function (t) { return t.trim(); }).length <= 1; });
    if (listLike && !(cells.length > 1 && sep === ' ' && width > 1 && cells.every(function (c) { return c.length === width; }) && column != null)) {
      var flat = [];
      cells.forEach(function (c, i) { c.forEach(function (t) { if (t.trim()) flat.push([rows[i][0], t]); }); });
      if (flat.length > 1 && isNaN(cell(flat[0][1], sep)) && !isNaN(cell(flat[1][1], sep)) && /[a-z]/i.test(flat[0][1])) name = flat.shift()[1].trim();
      values = flat;
    } else {
      // A first row with a number in it is a trade. Taking it for a header would lose it without a word.
      var head = cells[0].every(function (t) { return isNaN(cell(t, sep)); }) ? cells.shift().map(function (t) { return t.trim().replace(/^"|"$/g, ''); }) : null;
      if (head) rows.shift();
      need(cells.length, 'The file has a header and no rows.');
      columns = [];
      for (var j = 0; j < width; j++) {
        var ok = cells.filter(function (c) { return c[j] !== undefined && !isNaN(cell(c[j], sep)); }).length;
        if (ok >= cells.length * 0.5) columns.push({ index: j, name: head && head[j] ? head[j] : 'Column ' + (j + 1) });
      }
      need(columns.length, 'No column holds numbers. Each row should contain the result of one trade.');
      var pick = column != null ? columns.filter(function (c) { return c.index === +column; })[0]
        : columns.filter(function (c) { return /return|\bret\b|p\s*&?\s*l\b|pnl|profit|result|multiple/i.test(c.name); })[0] || (columns.length === 1 ? columns[0] : null);
      if (!pick) return { values: null, columns: columns };
      name = pick.name; column = pick.index;
      values = cells.map(function (c, i) { return [rows[i][0], c[pick.index] === undefined ? '' : c[pick.index]]; });
    }
    var bad = [], out = values.map(function (v) { var x = cell(v[1], sep); if (isNaN(x)) bad.push(v); return x; });
    need(!bad.length, bad.length + (bad.length === 1 ? ' value is' : ' values are') + ' not a number: ' + bad.slice(0, 3).map(function (b) { return 'line ' + b[0] + ' ("' + b[1].trim().slice(0, 18) + '")'; }).join(', ') +
      (bad.length > 3 ? ' and more' : '') + '. Correct or remove them; nothing is skipped for you.');
    need(out.length >= 2, 'At least two trades are needed.');
    need(out.length <= 100000, 'The limit is 100,000 trades.');
    return { values: out, name: name, column: column, columns: columns };
  }

  return { simulate: simulate, prepare: prepare, walk: walk, exact: exact, quantile: quantile, wilson: wilson, stream: stream, parseTrades: parseTrades, scenario: scenario, SHARED: SHARED, MODES: MODES };
});

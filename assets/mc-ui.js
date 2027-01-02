/* The Monte Carlo simulator page: form, worker, drawing, downloads.
   Calculations are in mc-engine.js. Trades stay in this page's memory. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var K = window.QMKit, S = window.QMSim, M = window.QMath, d = document, form = d.querySelector('form[data-sim]');
  if (!form) return;
  var $ = function (s) { return d.querySelector(s); }, out = $('#out-sim'), more = $('#mc-more'), go = $('#mcRun'), stop = $('#mcStop'), bar = $('#mcBar'), say = $('#mcSay'), err = out.querySelector('.q-err');
  var fields = Array.prototype.slice.call(form.querySelectorAll('[name]')), worker = null, res = null, got = null, opt = { log: false, paths: true }, runs = 0, pick = $('#mcColumn'), chosen = null;
  var esc = K.esc, num = K.num, pct = K.pct, money = K.money, NAMES = { parametric: 'win/loss model', bootstrap: 'bootstrap of your trades', block: 'block bootstrap of your trades', shuffle: 'your trades in random order' };

  function visible(el) { var g = el.closest('[data-for]'); return !g || g.getAttribute('data-for').split(' ').indexOf(form.elements.mode.value) > -1; }
  function layout() {
    form.querySelectorAll('[data-for]').forEach(function (g) { g.hidden = g.getAttribute('data-for').split(' ').indexOf(form.elements.mode.value) < 0; });
    var hist = form.elements.mode.value !== 'parametric', pctUnit = hist && form.elements.unit.value === 'pct';
    form.elements.n.closest('.q-f').hidden = form.elements.mode.value === 'shuffle';
    form.elements.risk.closest('.q-f').hidden = pctUnit;
    $('#f-cost-h').textContent = !hist ? 'Spread, fees and slippage of one round trip, in the same unit as the average win and loss. Enter 0 if your averages are already net.'
      : pctUnit ? 'In % of the account, taken off every trade. Enter 0 if your results are already net.' : 'In the unit of your list, taken off every trade. Enter 0 if your results are already net.';
  }

  function read() {
    var v = {}, bad = false;
    fields.forEach(function (el) {
      var slot = d.getElementById(el.id + '-err'); if (!slot) return;
      el.removeAttribute('aria-invalid'); slot.textContent = '';
      if (!visible(el) || el.closest('.q-f').hidden) return;
      try {
        if (el.name === 'trades') {
          var r = S.parseTrades(el.value, chosen);
          pick.closest('.q-f').hidden = !(r.columns && r.columns.length > 1);
          if (r.columns && r.columns.length > 1) pick.innerHTML = '<option value="">Choose a column</option>' + r.columns.map(function (c) { return '<option value="' + c.index + '"' + (c.index === r.column ? ' selected' : '') + '>' + esc(c.name) + '</option>'; }).join('');
          if (!r.values) throw new RangeError('This file has several columns of numbers. Choose the one that holds the result of each trade.');
          v.trades = r.values; $('#mcRead').textContent = num(r.values.length, 0) + ' trades read' + (r.name ? ' from "' + r.name + '"' : '') + ', average ' + num(M.mean(r.values), 2) + '.';
        } else v[el.name] = K.parse(el);
      } catch (e) { if (!(e instanceof RangeError)) throw e; bad = true; el.setAttribute('aria-invalid', 'true'); slot.textContent = e.message; if (el.name === 'trades') $('#mcRead').textContent = ''; }
    });
    if (bad) return null;
    return { mode: v.mode, winRate: v.win, win: v.avgwin, loss: v.avgloss, cost: v.cost, risk: v.risk, trades: v.trades, unit: v.unit || 'pct', n: v.n || (v.trades ? v.trades.length : 0), sims: v.sims, seed: v.seed, ruin: v.ruin, block: v.block, sizes: v.sizes, capital: v.capital };
  }

  function busy(on) {
    go.hidden = on; stop.hidden = !on; bar.hidden = !on; out.setAttribute('aria-busy', String(on));
    if (on) { bar.value = 0; say.textContent = 'Simulating.'; }
  }
  function fail(msg) { busy(false); out.setAttribute('data-state', 'invalid'); more.hidden = true; err.textContent = msg; say.textContent = ''; }
  function run(byUser) {
    if (worker) { worker.terminate(); worker = null; }
    layout();
    var o = read();
    if (!o) return fail('Fix the marked inputs to run the simulation.');
    try { S.prepare(o); } catch (e) { if (!(e instanceof RangeError)) throw e; return fail(e.message); }
    err.textContent = ''; busy(true);
    worker = new Worker(form.getAttribute('data-engine'));
    worker.onmessage = function (e) {
      if (e.data.progress) { bar.value = e.data.progress; return; }
      worker.terminate(); worker = null;
      if (e.data.error) return fail(e.data.error);
      res = e.data.done; got = o; busy(false); out.classList.remove('stale'); show();
      say.textContent = 'Done: ' + num(res.config.sims, 0) + ' paths of ' + num(res.config.n, 0) + ' trades.';
      if (byUser && out.getBoundingClientRect().top > window.innerHeight * .6) out.scrollIntoView({ block: 'start' });      // phones: the results are below the form
      if (byUser && window.QMSite) window.QMSite.track('simulation_completed', { method: o.mode });
    };
    worker.onerror = function (e) { e.preventDefault(); worker = null; fail('The simulation stopped with an error. Try fewer simulations or trades, or reload the page.'); };
    worker.postMessage(o);
  }
  stop.addEventListener('click', function () {
    if (worker) { worker.terminate(); worker = null; }
    busy(false); say.textContent = res ? 'Cancelled. The results below are from the previous run.' : 'Cancelled.'; if (res) out.classList.add('stale');
  });

  /* ---- drawing ---- */
  function fan() {
    var W = K.width(), H = W < 480 ? 300 : 340, L = 62, R = 14, T = 12, B = 44, c = got.capital, at = res.at, b = res.bands, shown = opt.paths ? res.paths : [];
    var vals = [c, c * got.ruin]; b.forEach(function (q) { vals.push(q[0] * c, q[4] * c); }); shown.slice(0, 12).forEach(function (p) { p.forEach(function (v) { vals.push(v * c); }); });
    var hi = Math.max.apply(null, vals) * 1.02, lo = opt.log ? Math.max(Math.min.apply(null, vals.filter(function (v) { return v > 0; })) * .95, hi / 1e5) : 0;
    var f = opt.log ? Math.log10 : function (v) { return v; };
    function X(t) { return L + t / at[at.length - 1] * (W - L - R); }
    function Y(v) { return T + (f(hi) - f(Math.min(hi, Math.max(lo, v)))) / (f(hi) - f(lo)) * (H - T - B); }
    function area(i, j) { return 'M' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[j] * c).toFixed(1); }).join('L') + 'L' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[i] * c).toFixed(1); }).reverse().join('L') + 'Z'; }
    var s = '', gr = opt.log ? [1, 2, 5].reduce(function (a, m) { for (var e = Math.floor(f(lo)); e <= f(hi); e++) { var v = m * Math.pow(10, e); if (v >= lo && v <= hi) a.push(v); } return a; }, []).sort(function (x, y) { return x - y; }) : K.ticks(lo, hi, 5);
    if (gr.length > 7) gr = gr.filter(function (v) { return /^1/.test(String(v.toPrecision(1))); });
    gr.forEach(function (v) { s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text x="' + (L - 8) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(v >= 1e6 ? num(v / 1e6, v < 1e7 ? 1 : 0) + 'm' : num(v, hi < 20 ? 1 : 0)) + '</text>'; });
    K.ticks(0, at[at.length - 1], W < 480 ? 4 : 6).forEach(function (t) { s += '<text x="' + X(t).toFixed(1) + '" y="' + (H - 20) + '" text-anchor="middle">' + num(t, 0) + '</text>'; });
    s += '<text x="' + (L + W - R) / 2 + '" y="' + (H - 3) + '" text-anchor="middle">Trades</text>';
    s += '<path class="bd1" d="' + area(0, 4) + '"/><path class="bd2" d="' + area(1, 3) + '"/>';
    shown.forEach(function (p) { s += '<path class="pth" d="M' + p.map(function (v, k) { return X(at[k]).toFixed(1) + ' ' + Y(v * c).toFixed(1); }).join('L') + '"/>'; });
    if (got.ruin > 0) s += '<line class="ref" style="stroke:var(--am)" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(got.ruin * c).toFixed(1) + '" y2="' + Y(got.ruin * c).toFixed(1) + '"/>';
    s += '<path class="l1" d="M' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[2] * c).toFixed(1); }).join('L') + '"/><line class="cross" y1="' + T + '" y2="' + (H - B) + '"/>';
    var pts = b.map(function (q, k) { return [+X(at[k]).toFixed(1), +Y(q[2] * c).toFixed(1), 'After ' + num(at[k], 0) + ' trades: median ' + money(q[2] * c) + ', half of paths between ' + money(q[1] * c) + ' and ' + money(q[3] * c) + ', 90% between ' + money(q[0] * c) + ' and ' + money(q[4] * c)]; });
    var leg = '<div class="q-legend"><span><i></i>Median</span><span><i class="bd2"></i>25th to 75th percentile</span><span><i class="bd1"></i>5th to 95th</span>' + (shown.length ? '<span><i class="thin"></i>' + shown.length + ' single paths</span>' : '') + (got.ruin > 0 ? '<span><i class="ruin"></i>Ruin level</span>' : '') + '</div>';
    return K.figure({ title: 'Simulated account value', sub: 'Hypothetical. ' + num(res.config.sims, 0) + ' paths, ' + NAMES[res.config.mode] + ', seed ' + res.config.seed + '.' }, leg, W, H, s, ' data-points="' + esc(JSON.stringify(pts)) + '"');
  }
  function shareOf(p) { var w = S.wilson(p, res.config.sims); return p === 0 ? 'none in ' + num(res.config.sims, 0) + ' paths' : pct(w[0], 1) + ' to ' + pct(w[1], 1) + ' sampling range'; }
  function small(p) { return p > 0 && p < 0.0005 ? '<0.1%' : pct(p, 1); }

  function read2(l, c) {
    var f = l.final, one = f[4] - f[0] < 1e-9, t = [];
    if (one) t.push('Reordering the same trades cannot change where they end: every path finishes at ' + money(f[2] * c) + '. What changes is the ride.');
    else t.push('Half of the paths finish above ' + money(f[2] * c) + ' and half below. Nine in ten finish between ' + money(f[0] * c) + ' and ' + money(f[4] * c) + ', from a start of ' + money(c) + '.');
    if (!one) t.push(l.below < 0.0005 ? 'Almost none finish below the starting capital.' : pct(l.below, 0) + ' of paths finish below the starting capital, with exactly the same edge. The difference is luck.');
    t.push('The typical path falls ' + pct(l.drawdown[2], 0) + ' from a high at some point, and one in twenty falls ' + pct(l.drawdown[4], 0) + ' or more.');
    if (got.ruin > 0) t.push(l.ruin === 0 ? 'No path reached your ruin level of ' + money(got.ruin * c) + '. That is not a promise: with ' + num(res.config.sims, 0) + ' paths, a chance of up to ' + pct(3 / res.config.sims, 2) + ' can go unseen.' : small(l.ruin) + ' of paths touch your ruin level of ' + money(got.ruin * c) + ' at least once.');
    if (l.bankrupt > 0) t.push(small(l.bankrupt) + ' lose everything and stop trading.');
    var big = res.levels.filter(function (x) { return x.size > l.size; })[0];
    if (big && !one) t.push(big.final[2] < l.final[2] ? 'Trading ' + num(big.size, big.size % 1 ? 2 : 0) + ' times as large lowers the median result as well as raising the risk: this size is already near or past the point where more risk stops paying.' : 'Trading ' + num(big.size, big.size % 1 ? 2 : 0) + ' times as large lifts the median to ' + money(big.final[2] * c) + ', and the one-in-twenty drawdown from ' + pct(l.drawdown[4], 0) + ' to ' + pct(big.drawdown[4], 0) + '.');
    return t.join(' ');
  }

  function show() {
    var l = res.levels[res.base], c = got.capital, one = l.final[4] - l.final[0] < 1e-9, cf = res.config;
    out.setAttribute('data-state', 'ok'); more.hidden = false;
    K.width(out.clientWidth - parseFloat(getComputedStyle(out).paddingLeft) * 2);
    out.querySelector('.q-tiles').innerHTML = [
      ['Median final value', money(l.final[2] * c), one ? 'the same for every order of these trades' : '90% of paths: ' + money(l.final[0] * c) + ' to ' + money(l.final[4] * c)],
      ['Finish below the start', small(l.below), one ? 'the order cannot change this' : shareOf(l.below)],
      ['Touch the ruin level', got.ruin > 0 ? small(l.ruin) : small(l.bankrupt), got.ruin > 0 ? shareOf(l.ruin) : 'bankrupt, since your level is zero'],
      ['Worst fall, typical path', pct(l.drawdown[2], 1), 'one path in twenty: ' + pct(l.drawdown[4], 1)]
    ].map(function (t) { return '<div class="q-tile"><div class="k">' + esc(t[0]) + '</div><div class="v">' + esc(t[1]) + '</div><div class="s">' + esc(t[2]) + '</div></div>'; }).join('');
    out.querySelector('.q-read').textContent = read2(l, c);
    $('#mcFan').innerHTML = fan();
    K.width((more.clientWidth - (more.clientWidth > 900 ? 48 : 0)) / (more.clientWidth > 900 ? 2 : 1) - 42);
    var a = l.finals, lo = S.quantile(a, .002), hi = S.quantile(a, .99), dq = l.drawdowns, dhi = Math.min(1, S.quantile(dq, .998));
    var cut = a.filter(function (v) { return v > hi; }).length, L = cf.lossRate;
    var hist = one ? '' : K.histogram({ title: 'Where the paths finish', sub: 'Hypothetical. Number of paths by final account value.' + (cut ? ' The top 1% lies beyond the right edge.' : ''), bins: lattice(a, lo, hi, 44).map(function (b) { return [b[0] * c, b[1] * c, b[2]]; }), fx: function (v) { return v >= 1e6 ? num(v / 1e6, 1) + 'm' : num(v, hi * c < 20 ? 1 : 0); }, xl: 'Final account value', cls: function (b) { return b[1] <= c ? 'b3' : 'b1'; }, marks: [[c, 'Start'], [l.final[2] * c, 'Median']] });
    var ddh = dhi > 0 ? K.histogram({ title: 'The worst fall on each path', sub: 'Hypothetical. Largest drop from an earlier high, starting capital included.', bins: K.binned(dq, 0, dhi, 40), fx: function (v) { return pct(v, 0); }, xl: 'Maximum drawdown', cls: function () { return 'b2'; }, marks: [[l.drawdown[2], 'Median ' + pct(l.drawdown[2], 0)], [l.drawdown[4], '95th percentile ' + pct(l.drawdown[4], 0)]] }) : '';
    var ex = res.levels[0].exact, rows = res.levels.map(function (x) {
      return [num(x.size, x.size % 1 ? 2 : 0) + 'x' + (x.size === 1 ? ' (yours)' : '')].concat(x.risk === null ? [] : [pct(x.risk, 2)], [money(x.final[2] * c), money(x.final[0] * c), small(x.below), small(x.ruin)], ex ? [small(x.exact.ruin)] : [], [pct(x.drawdown[2], 1), pct(x.drawdown[4], 1)]);
    });
    var head = ['Position size'].concat(cf.risk === null ? [] : ['Risk per trade'], ['Median final value', '5th percentile', 'Below the start', 'Ruin'], ex ? ['Ruin, exact'] : [], ['Median worst fall', '95th percentile']);
    var st = res.streak, ks = [3, 5, 7, 10, 12, 15, 20, 30].filter(function (k) { return k <= cf.n && (k <= 5 || (st.table[k - 1] || [0, 0])[1] >= .0005); });
    var exactRun = cf.mode === 'parametric' || cf.mode === 'bootstrap';
    more.innerHTML = '<div class="q-duo">' + hist + ddh + '</div><div class="q-riskt">' + K.table(head, rows, 'The same random trades at different position sizes. Hypothetical.' + (ex ? ' The exact column is calculated without simulation, as a check.' : '')) + '</div><div class="q-duo"><div>' +
      K.table(['Losing trades in a row', 'Simulated'].concat(exactRun ? ['Exact'] : []), ks.map(function (k) { return ['At least ' + k, small((st.table[k - 1] || [0, 0])[1])].concat(exactRun ? [small(M.losingStreak(L, k, cf.n))] : []); }), 'Chance of such a run somewhere in ' + num(cf.n, 0) + ' trades.') +
      '</div><div><p class="q-h3">Longest losing streak</p><p>On the typical path the longest run is <strong>' + st.median + (st.median === 1 ? ' loss' : ' losses') + '</strong>. One path in twenty has a run of <strong>' + st.p95 + '</strong> or more. A losing trade here is one that loses after costs.</p><p>At your position size, ' + st.p95 + ' average losses in a row would take the account down by about ' + pct(streakLoss(l, st.p95), 0) + '.</p></div></div>';
    if (window.QMSite) [out, more].forEach(function (w) { window.QMSite.figures(w); w.querySelectorAll('svg[data-points]').forEach(function (s) { window.QMSite.readout(s, JSON.parse(s.getAttribute('data-points'))); }); });
  }
  /* Fixed win and loss sizes give a small set of possible results. Equal bins would
     hold two of them, then one, then two: a comb that means nothing. Group them evenly. */
  function lattice(a, lo, hi, n) {
    var u = []; a.forEach(function (v) { if (v >= lo && v <= hi && (!u.length || v > u[u.length - 1] * (1 + 1e-9))) u.push(v); });
    if (u.length > 3 * n || u.length < 2) return K.binned(a, lo, hi, n);
    var g = Math.ceil(u.length / n), e = [u[0] - (u[1] - u[0]) / 2];
    for (var i = g; i < u.length; i += g) e.push((u[i - 1] + u[i]) / 2);
    e.push(u[u.length - 1] + (u[u.length - 1] - u[u.length - 2]) / 2);
    var b = e.slice(1).map(function (x, k) { return [e[k], x, 0]; }), k = 0;
    a.forEach(function (v) { if (v < e[0] || v > e[e.length - 1]) return; while (v > b[k][1]) k++; b[k][2]++; });
    if (u.length % g) b.pop();                                   // an incomplete last group would look like a drop
    return b;
  }
  function streakLoss(l, k) {
    var b = S.prepare(got).base.filter(function (r) { return r < 0; }), m = got.mode === 'parametric' ? Math.min.apply(null, b.concat(0)) : b.length ? M.mean(b) : 0;
    return 1 - Math.pow(Math.max(0, 1 + m), k);
  }

  /* ---- controls ---- */
  form.addEventListener('submit', function (e) { e.preventDefault(); run(true); });
  form.addEventListener('input', function (e) {
    if (e.target.name === 'trades') chosen = null;
    layout(); if (res) { out.classList.add('stale'); say.textContent = 'Inputs changed. Run again to update the results.'; }
  });
  pick.addEventListener('change', function (e) { e.stopPropagation(); chosen = pick.value === '' ? null : pick.value; if (chosen !== null) run(true); });
  form.addEventListener('reset', function () { chosen = null; setTimeout(function () { run(false); }, 0); });
  K.opener(form.elements.trades, function () { chosen = null; run(true); });
  [['mcLog', 'log'], ['mcPaths', 'paths']].forEach(function (b) { var el = d.getElementById(b[0]); el.addEventListener('click', function () { opt[b[1]] = !opt[b[1]]; el.setAttribute('aria-pressed', String(opt[b[1]])); if (res) show(); }); });
  $('#mcCsv').addEventListener('click', function () {
    if (!res) return;
    var c = got.capital, q = function (s) { return '"' + String(s).replace(/"/g, '""') + '"'; }, L = ['# Hypothetical simulation. quantmedia.io. Not a forecast and not investment advice.', 'section,name,value'];
    ['mode', 'n', 'sims', 'seed', 'block', 'winRate', 'win', 'loss', 'cost', 'risk', 'unit', 'capital', 'ruin'].forEach(function (k) { if (got[k] !== undefined && got[k] !== null) L.push('input,' + k + ',' + q(got[k])); });
    if (got.trades) L.push('input,trades_read,' + got.trades.length);
    res.levels.forEach(function (x) { [['median_final', x.final[2] * c], ['mean_final', x.mean * c], ['p05_final', x.final[0] * c], ['p25_final', x.final[1] * c], ['p75_final', x.final[3] * c], ['p95_final', x.final[4] * c], ['share_below_start', x.below], ['share_reaching_ruin', x.ruin], ['share_bankrupt', x.bankrupt], ['median_max_drawdown', x.drawdown[2]], ['p95_max_drawdown', x.drawdown[4]]].forEach(function (r) { L.push('size_' + x.size + 'x,' + r[0] + ',' + r[1]); }); });
    L.push('streak,median_longest,' + res.streak.median, 'streak,p95_longest,' + res.streak.p95, '', 'trade,p05,p25,median,p75,p95');
    res.bands.forEach(function (b, i) { L.push([res.at[i]].concat(b.map(function (v) { return v * c; })).join(',')); });
    L.push('', 'path,final_value,max_drawdown_sorted_separately'); var l = res.levels[res.base];
    for (var i = 0; i < l.finals.length; i += Math.max(1, Math.floor(l.finals.length / 10000))) L.push([i + 1, l.finals[i] * c, l.drawdowns[i]].join(','));
    K.download('quantmedia-monte-carlo.csv', 'text/csv', L.join('\n') + '\n');
  });
  $('#mcLink').addEventListener('click', function (e) {
    if (form.elements.mode.value !== 'parametric') { say.textContent = 'Links work for the win/loss method only. Your trades are never put in a link.'; return; }
    K.shareLink(form, fields, e.target);
  });
  var wide = out.clientWidth, timer;
  window.addEventListener('resize', function () { clearTimeout(timer); timer = setTimeout(function () { if (res && Math.abs(out.clientWidth - wide) > 24) { wide = out.clientWidth; show(); } }, 180); });
  K.readLink(form); run(false);
});

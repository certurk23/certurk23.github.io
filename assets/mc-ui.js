/* The Monte Carlo simulator page: form, scenario links, worker, drawing, downloads.
   Calculations are in mc-engine.js, sentences in mc-text.js. Trades and balances
   stay in this page's memory: they are in no link, no event and no history entry. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var K = window.QMKit, S = window.QMSim, M = window.QMath, T = window.QMText, d = document, form = d.querySelector('form[data-sim]');
  if (!form) return;
  var $ = function (s) { return d.querySelector(s); }, each = function (s, f, c) { Array.prototype.forEach.call((c || d).querySelectorAll(s), f); };
  var tool = $('.q-sim'), out = $('#out-sim'), more = $('#mc-more'), go = $('#mcRun'), stop = $('#mcStop'), bar = $('#mcBar'), say = $('#mcSay'), err = out.querySelector('.q-err'), dock = $('#mcDock'), pick = $('#mcColumn');
  var F = form.elements, fields = Array.prototype.slice.call(form.querySelectorAll('[name]')), worker = null, res = null, got = null, opt = { log: false, paths: true }, chosen = null, current = '', opened = {};
  var esc = K.esc, num = K.num, pct = K.pct, money = T.money, P = T.pct, NAMES = { parametric: 'win/loss model', bootstrap: 'bootstrap of the trade list', block: 'block bootstrap of the trade list', shuffle: 'trade list in random order' };
  var wideScreen = window.matchMedia('(min-width:1000px)'), EX = JSON.parse(form.getAttribute('data-examples'));
  function track(name, p) { if (window.QMSite) window.QMSite.track(name, p || {}); }

  /* ---- form ---- */
  function shown(el) { var g = el.closest('[data-for]'); return !g || g.getAttribute('data-for').split(' ').indexOf(F.mode.value) > -1; }
  function layout() {
    each('[data-for]', function (g) { g.hidden = g.getAttribute('data-for').split(' ').indexOf(F.mode.value) < 0; }, form);
    var hist = F.mode.value !== 'parametric', own = hist && F.unit.value === 'pct';
    F.n.closest('.q-f').hidden = F.mode.value === 'shuffle';
    F.risk.closest('.q-f').hidden = own;
    $('#f-cost-h').textContent = !hist ? 'Spread, fees and slippage of one round trip, in the unit of the average win and loss. 0 if they are already net.'
      : own ? 'In % of the account, taken off every trade. 0 if your results are already net.' : 'In the unit of your list, taken off every trade. 0 if your results are already net.';
  }
  function read() {
    var v = {}, bad = false;
    fields.forEach(function (el) {
      var slot = d.getElementById(el.id + '-err'); if (!slot) return;
      el.removeAttribute('aria-invalid'); slot.textContent = '';
      if (!shown(el) || el.closest('.q-f').hidden) return;
      try {
        if (el.name === 'trades') {
          var r = S.parseTrades(el.value, chosen);
          pick.closest('.q-f').hidden = !(r.columns && r.columns.length > 1);
          if (r.columns && r.columns.length > 1) pick.innerHTML = '<option value="">Choose a column</option>' + r.columns.map(function (c) { return '<option value="' + c.index + '"' + (c.index === r.column ? ' selected' : '') + '>' + esc(c.name) + '</option>'; }).join('');
          if (!r.values) throw new RangeError('This file has several columns of numbers. Choose the one that holds the result of each trade.');
          v.trades = r.values; $('#mcRead').textContent = T.many(r.values.length, 'trade') + ' read' + (r.name ? ' from "' + r.name + '"' : '') + ', average ' + num(M.mean(r.values), 2) + '.';
        } else v[el.name] = K.parse(el);
      } catch (e) {
        if (!(e instanceof RangeError)) throw e;
        bad = true; el.setAttribute('aria-invalid', 'true'); slot.textContent = e.message; if (el.name === 'trades') $('#mcRead').textContent = '';
        var fold = el.closest('details'); if (fold) fold.open = true;                       // never hide the reason
      }
    });
    if (bad) return null;
    return { mode: v.mode, winRate: v.win, win: v.avgwin, loss: v.avgloss, cost: v.cost, risk: v.risk, trades: v.trades, unit: v.unit || 'pct', n: v.n || (v.trades ? v.trades.length : 0), sims: v.sims, seed: v.seed, ruin: v.ruin, block: v.block, sizes: v.sizes, capital: v.capital };
  }

  /* ---- scenarios in links. The address is cleaned as soon as it is read; the
     scenario is kept with the history entry, so back, forward and reload work.
     Following a second link in the same tab raises hashchange, not a page load. ---- */
  function bare() { return location.pathname + location.search; }
  function setField(el, v) { el.value = v; if (el.tagName === 'SELECT' && el.value !== v) el.value = el.defaultValue || el.options[0].value; }
  function load(text, note) {
    var s = S.scenario(text);
    form.noReset = true; form.reset(); form.noReset = false; chosen = null;
    Object.keys(s.values).forEach(function (k) { if (F[k]) setField(F[k], s.values[k]); });
    if (F.example.value !== 'own' && EX[F.example.value]) F.trades.value = EX[F.example.value];
    current = s.text; layout(); run(false);
    if (note && s.dropped) $('#mcNote').textContent = 'Part of this link could not be used and was replaced by the standard settings.'; else $('#mcNote').textContent = '';
  }
  function fromHash() { var h = location.hash.slice(1); return h.indexOf('=') > 0 ? h : null; }
  window.addEventListener('hashchange', function () {
    var h = fromHash();
    if (h === null) { history.replaceState({ mc: current }, ''); return; }                 // an ordinary #section link
    var text = S.scenario(h).text; history.replaceState({ mc: text }, '', bare());
    load(h, true); tool.scrollIntoView({ block: 'start' });
  });
  window.addEventListener('popstate', function (e) { if (e.state && typeof e.state.mc === 'string' && e.state.mc !== current) load(e.state.mc, false); });
  function link() {
    var p = new URLSearchParams(), hist = F.mode.value !== 'parametric';
    if (hist && F.example.value === 'own') return null;
    S.SHARED.forEach(function (k) { var el = F[k]; if (el && shown(el) && !el.closest('.q-f').hidden && !(k === 'example' && !hist)) p.set(k, el.value.trim()); });
    var local = /^(localhost|127\.)/.test(location.hostname), c = $('link[rel=canonical]');
    return (c && !local ? c.href : location.origin + bare()) + '#' + S.scenario(p.toString()).text;
  }

  /* ---- running ---- */
  function busy(on) {
    [go, $('#mcRun2')].forEach(function (b) { b.hidden = on; }); [stop, $('#mcStop2')].forEach(function (b) { b.hidden = !on; }); each('.mc-bar', function (b) { b.hidden = !on; if (on) b.value = 0; });
    out.setAttribute('aria-busy', String(on)); if (on) say.textContent = 'Simulating.';
  }
  function fail(msg) { busy(false); res = null; out.setAttribute('data-state', 'invalid'); more.hidden = true; err.textContent = msg; say.textContent = msg; }
  function run(byUser) {
    if (worker) { worker.terminate(); worker = null; }
    layout();
    var o = read();
    if (!o) { fail('Fix the marked inputs to run the simulation.'); var f = form.querySelector('[aria-invalid]'); if (byUser && f) f.focus(); return; }
    try { S.prepare(o); } catch (e) { if (!(e instanceof RangeError)) throw e; return fail(e.message); }
    err.textContent = ''; busy(true); out.classList.add('stale');
    if (byUser) track('simulation_started', { method: o.mode });
    var mine = worker = new Worker(form.getAttribute('data-engine'));
    worker.onmessage = function (e) {
      if (mine !== worker) return;                                                            // a newer run has taken over
      if (e.data.progress) { each('.mc-bar', function (b) { b.value = e.data.progress; }); return; }
      worker.terminate(); worker = null;
      if (e.data.error) return fail(e.data.error);
      res = e.data.done; got = o; busy(false); show(); out.classList.remove('stale');
      say.textContent = 'Done: ' + T.many(res.config.sims, 'path') + ' of ' + T.many(res.config.n, 'trade') + '.';
      if (byUser && out.getBoundingClientRect().top > window.innerHeight * .6) out.scrollIntoView({ block: 'start' });      // phones: the results are below the form
      if (byUser) track('simulation_completed', { method: o.mode });
    };
    worker.onerror = function (e) { e.preventDefault(); if (mine !== worker) return; worker = null; fail('The simulation stopped with an error. Try fewer simulations or trades, or reload the page.'); };
    worker.postMessage(o);
  }
  function cancel() {
    if (!worker) return;
    worker.terminate(); worker = null; busy(false); track('simulation_cancelled', { method: F.mode.value });
    say.textContent = res ? 'Cancelled. The results shown are from the previous run.' : 'Cancelled. Run again to see results.'; out.classList.toggle('stale', !!res);
  }
  [stop, $('#mcStop2')].forEach(function (b) { b.addEventListener('click', cancel); });

  /* ---- drawing ---- */
  function fan() {
    var W = K.width(), H = W < 480 ? 290 : 340, L = 58, R = 12, t0 = 12, B = 44, c = got.capital, at = res.at, b = res.bands, lines = opt.paths ? res.paths.slice(0, W < 480 ? 20 : 40) : [];
    var vals = [c, c * got.ruin]; b.forEach(function (q) { vals.push(q[0] * c, q[4] * c); }); lines.slice(0, 12).forEach(function (p) { p.forEach(function (v) { vals.push(v * c); }); });
    var hi = Math.max.apply(null, vals) * 1.02, lo = opt.log ? Math.max(Math.min.apply(null, vals.filter(function (v) { return v > 0; })) * .95, hi / 1e5) : 0;
    var f = opt.log ? Math.log10 : function (v) { return v; };
    function X(t) { return L + t / at[at.length - 1] * (W - L - R); }
    function Y(v) { return t0 + (f(hi) - f(Math.min(hi, Math.max(lo, v)))) / (f(hi) - f(lo)) * (H - t0 - B); }
    function area(i, j) { return 'M' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[j] * c).toFixed(1); }).join('L') + 'L' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[i] * c).toFixed(1); }).reverse().join('L') + 'Z'; }
    var s = '', gr = opt.log ? [1, 2, 5].reduce(function (a, m) { for (var e = Math.floor(f(lo)); e <= f(hi); e++) { var v = m * Math.pow(10, e); if (v >= lo && v <= hi) a.push(v); } return a; }, []).sort(function (x, y) { return x - y; }) : K.ticks(lo, hi, 5);
    if (gr.length > 7) gr = gr.filter(function (v) { return /^1/.test(String(v.toPrecision(1))); });
    gr.forEach(function (v) { s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text x="' + (L - 8) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(big(v, hi)) + '</text>'; });
    K.ticks(0, at[at.length - 1], W < 480 ? 4 : 6).filter(function (t) { return t === Math.round(t); }).forEach(function (t) { s += '<text x="' + X(t).toFixed(1) + '" y="' + (H - 20) + '" text-anchor="middle">' + num(t, 0) + '</text>'; });
    s += '<text x="' + (L + W - R) / 2 + '" y="' + (H - 3) + '" text-anchor="middle">Trades</text><path class="bd1" d="' + area(0, 4) + '"/><path class="bd2" d="' + area(1, 3) + '"/>';
    lines.forEach(function (p) { s += '<path class="pth" d="M' + p.map(function (v, k) { return X(at[k]).toFixed(1) + ' ' + Y(v * c).toFixed(1); }).join('L') + '"/>'; });
    if (got.ruin > 0) s += '<line class="ref" style="stroke:var(--am)" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(got.ruin * c).toFixed(1) + '" y2="' + Y(got.ruin * c).toFixed(1) + '"/>';
    s += '<path class="l1" d="M' + b.map(function (q, k) { return X(at[k]).toFixed(1) + ' ' + Y(q[2] * c).toFixed(1); }).join('L') + '"/><line class="cross" y1="' + t0 + '" y2="' + (H - B) + '"/>';
    var pts = b.map(function (q, k) { return [+X(at[k]).toFixed(1), +Y(q[2] * c).toFixed(1), 'After ' + T.many(at[k], 'trade') + ': median ' + money(q[2] * c) + ', middle half ' + money(q[1] * c) + ' to ' + money(q[3] * c) + ', middle 90% ' + money(q[0] * c) + ' to ' + money(q[4] * c)]; });
    var leg = '<div class="q-legend"><span><i></i>Median</span><span><i class="bd2"></i>Middle half</span><span><i class="bd1"></i>Middle 90%</span>' + (lines.length ? '<span><i class="thin"></i>' + T.many(lines.length, 'single path') + '</span>' : '') + (got.ruin > 0 ? '<span><i class="ruin"></i>Ruin level</span>' : '') + '</div>';
    return K.figure({ title: 'Simulated account value', sub: 'Hypothetical. ' + T.many(res.config.sims, 'path') + ', ' + NAMES[res.config.mode] + ', seed ' + res.config.seed + '.' }, leg, W, H, s, ' data-points="' + esc(JSON.stringify(pts)) + '"');
  }
  function big(v, top) { return v >= 1e6 ? num(v / 1e6, v < 1e7 ? 1 : 0) + 'm' : num(v, top < 20 ? 1 : 0); }
  /* Rows become labelled pairs on a phone, so nothing has to be scrolled sideways. */
  function cards(head, rows, cap) {
    return '<table class="q-table q-cards"><caption>' + esc(cap) + '</caption><thead><tr>' + head.map(function (h, i) { return '<th' + (i ? ' class="n"' : '') + ' scope="col">' + esc(h) + '</th>'; }).join('') + '</tr></thead><tbody>' +
      rows.map(function (r) { return '<tr>' + r.map(function (c, i) { return i ? '<td class="n" data-h="' + esc(head[i]) + '">' + esc(c) + '</td>' : '<th scope="row">' + esc(c) + '</th>'; }).join('') + '</tr>'; }).join('') + '</tbody></table>';
  }
  function part(id, title, sub, body, wide) {
    var open = id in opened ? opened[id] : wide && wideScreen.matches;
    return '<details class="q-part" data-part="' + id + '"' + (open ? ' open' : '') + '><summary><b>' + esc(title) + '</b><span>' + esc(sub) + '</span></summary><div class="in">' + body + '</div></details>';
  }
  function chance(p, exact) { var c = T.chance(p, res.config.sims, res.config.kind, exact == null ? null : exact, S.wilson); return c.value; }

  function tables() {
    var l = res.levels[res.base], c = got.capital, cf = res.config, ex = l.exact, st = res.streak, L = cf.lossRate, size = function (x) { return num(x, x % 1 ? 2 : 0) + 'x'; };
    var sizes = cards(['Position size'].concat(cf.risk === null ? [] : ['Risk per trade'], ['Median final', '5th percentile', 'Below the start', 'Touch ruin'], ex ? ['Touch ruin, exact'] : [], ['Median worst fall', '95th percentile fall']), res.levels.map(function (x) {
      return [size(x.size) + (x.size === 1 ? ' (yours)' : '')].concat(x.risk === null ? [] : [P(Math.min(1, x.risk))], [money(x.final[2] * c), money(x.final[0] * c), chance(x.below, ex ? x.exact.below : null), chance(x.ruin, ex ? x.exact.ruin : null)], ex ? [P(x.exact.ruin)] : [], [P(x.drawdown[2]), P(x.drawdown[4])]);
    }), 'The same random trades at every size. Hypothetical.' + (ex ? ' The exact column is calculated without simulation, as a check.' : ''));
    var hasExact = res.lost[0][2] !== null, losses = cards(['Size of the loss', 'Of the starting capital, at some point'].concat(hasExact ? ['Exact'] : [], ['From any earlier high']), res.lost.map(function (r, i) { return [pct(r[0], 0) + ' or more', chance(r[1], r[2])].concat(hasExact ? [P(r[2])] : [], [chance(l.deeper[i][1])]); }),
      'Share of paths that ever lose this much. The last column is larger because a high above the start also counts.');
    var percentiles = cards(['Percentile', 'Final account value', 'Worst fall'], l.percentiles.map(function (r) { return [Math.round(r[0] * 100) + (r[0] === .01 ? 'st' : 'th'), money(r[1] * c), P(r[2])]; }), 'Each column is sorted on its own: the 5th percentile of one is not the same path as the 5th of the other.');
    var run = cf.mode === 'parametric' || cf.mode === 'bootstrap', ks = [2, 3, 5, 7, 10, 12, 15, 20, 30].filter(function (k) { return k <= cf.n && (k <= 10 || (st.table[k - 1] || [0, 0])[1] > 0); });
    var streaks = cards(['Losing trades in a row', 'Simulated'].concat(run ? ['Exact'] : []), ks.map(function (k) { var e = run ? M.losingStreak(L, k, cf.n) : null; return ['At least ' + k, chance((st.table[k - 1] || [0, 0])[1], e)].concat(run ? [P(Math.min(1, e))] : []); }), 'Chance of such a run somewhere in ' + T.many(cf.n, 'trade') + '. A losing trade is one that loses after costs.');
    var s95 = streakLoss(st.p95), facts = cards(['Measure', 'Value'], [['Average final value', money(l.mean * c)]].concat(ex ? [['Average final value, exact', money(ex.mean * c)]] : [], [['Median final value', money(l.final[2] * c)], ['Finish with a profit', chance(l.profit)], ['Finish at or below the ruin level', chance(l.atFloor, ex ? ex.atFloor : null)],
      ['Expected shortfall: average result of the worst 5% of paths', signed(l.shortfall)], ['Best path, worst path', money(l.max * c) + ', ' + money(l.min * c)], ['Average result of one trade, of the account', signed(cf.ev)], ['Longest losing run: typical path, one in twenty', st.median + ', ' + st.p95]].concat(st.p95 > 0 ? [[T.many(st.p95, 'average loss', 'average losses') + ' in a row would cost', P(s95)]] : [])), 'The average final value is pulled up by a few lucky paths. Plan with the median.');
    return { sizes: sizes, losses: losses, percentiles: percentiles, streaks: streaks, facts: facts };
  }
  function signed(v) { return (v > 0 ? '+' : v < 0 ? '\u2212' : '') + (Math.abs(v) <= 1 ? P(Math.abs(v)) : pct(Math.abs(v), 1)); }

  function charts(w) {
    var l = res.levels[res.base], c = got.capital, a = l.finals, one = l.max - l.min <= 1e-9 * Math.max(1, l.max), lo = S.quantile(a, .002), hi = S.quantile(a, .99), dq = l.drawdowns, dhi = Math.min(1, S.quantile(dq, .998)), cut = a[a.length - 1] > hi * (1 + 1e-9);
    K.width(w);
    return (one ? '' : K.histogram({ title: 'Where the paths finish', sub: 'Hypothetical. Number of paths by final account value.' + (cut ? ' The top 1% lies beyond the right edge.' : ''), bins: lattice(a, lo, hi, 44).map(function (b) { return [b[0] * c, b[1] * c, b[2]]; }), fx: function (v) { return big(v, hi * c); }, xl: 'Final account value', cls: function (b) { return b[1] <= c ? 'b3' : 'b1'; }, marks: [[c, 'Start'], [l.final[2] * c, 'Median']] })) +
      (dhi > 0 && dq[dq.length - 1] - dq[0] > 1e-9 ? K.histogram({ title: 'The worst fall on each path', sub: 'Hypothetical. Largest drop from an earlier high, starting capital included.', bins: lattice(dq, 0, dhi, 40), fx: function (v) { return pct(v, dhi < .05 ? 1 : 0); }, xl: 'Maximum drawdown', cls: function () { return 'b2'; }, marks: [[l.drawdown[2], 'Median ' + P(l.drawdown[2])], [l.drawdown[4], '95th percentile ' + P(l.drawdown[4])]] }) : '');
  }
  /* Fixed win and loss sizes give a small set of possible results. Equal bins would
     hold two of them, then one, then two: a comb that means nothing. Group them evenly. */
  function lattice(a, lo, hi, n) {
    var u = []; a.forEach(function (v) { if (v >= lo && v <= hi && (!u.length || v > u[u.length - 1] * (1 + 1e-9) + 1e-12)) u.push(v); });
    if (u.length > 3 * n || u.length < 2) return K.binned(a, lo, hi, n);
    var g = Math.ceil(u.length / n), e = [Math.max(0, u[0] - (u[1] - u[0]) / 2)];
    for (var i = g; i < u.length; i += g) e.push((u[i - 1] + u[i]) / 2);
    e.push(u[u.length - 1] + (u[u.length - 1] - u[u.length - 2]) / 2);
    var b = e.slice(1).map(function (x, k) { return [e[k], x, 0]; }), k = 0;
    a.forEach(function (v) { if (v < e[0] || v > e[e.length - 1]) return; while (v > b[k][1]) k++; b[k][2]++; });
    if (u.length % g && b.length > 2) b.pop();                   // an incomplete last group would look like a drop
    return b;
  }
  function streakLoss(k) {
    var b = S.prepare(got).base.filter(function (r) { return r < 0; }), m = got.mode === 'parametric' ? Math.min.apply(null, b.concat(0)) : b.length ? M.mean(b) : 0;
    return Math.min(1, 1 - Math.pow(Math.max(0, 1 + m), k));
  }

  function show() {
    var c = got.capital, lines = T.read(res, c), t = tables(), w = more.clientWidth || out.clientWidth, two = w > 900;
    out.setAttribute('data-state', 'ok'); more.hidden = false;
    K.width(out.clientWidth - parseFloat(getComputedStyle(out).paddingLeft) * 2);
    out.querySelector('.q-tiles').innerHTML = T.tiles(res, c, S.wilson).map(function (t) { return '<div class="q-tile"><div class="k">' + esc(t[0]) + '</div><div class="v">' + esc(t[1]) + '</div><div class="s">' + esc(t[2]) + '</div></div>'; }).join('');
    $('#mcJump b').textContent = T.tiles(res, c, S.wilson)[0][1];
    out.querySelector('.q-read').textContent = lines[0];
    $('#mcWhy').innerHTML = lines.slice(1).map(function (x) { return '<p>' + esc(x) + '</p>'; }).join('');
    $('#mcFan').innerHTML = fan();
    each('.q-part', function (p) { opened[p.getAttribute('data-part')] = p.open; }, more);
    more.innerHTML = part('charts', 'Distributions', 'Where paths finish and how far they fall', '<div class="q-duo">' + charts((w - (two ? 48 : 0)) / (two ? 2 : 1) - (two ? 42 : 30)) + '</div>', true) +
      part('sizes', 'Position sizes compared', 'The same trades with more or less at risk', t.sizes, true) +
      part('losses', 'Chance of losing 10%, 20%, 30% or 50%', 'Of the starting capital, and from a high', t.losses) + part('streaks', 'Losing streaks', 'How many losses in a row to expect', t.streaks) +
      part('percentiles', 'Percentiles', 'Final value and worst fall, 1st to 99th', t.percentiles) + part('facts', 'Average, shortfall and other measures', 'With exact values where they exist', t.facts) +
      part('assume', 'Assumptions', 'Everything needed to repeat this run', '<pre class="q-steps" id="mcAssume" tabindex="0">' + esc(T.assumptions(res, got).join('\n')) + '</pre><div class="q-btns"><button class="q-btn alt" type="button" id="mcCopy">Copy the assumptions</button></div>');
    $('#mcCopy').addEventListener('click', function (e) { var b = e.target; navigator.clipboard.writeText($('#mcAssume').textContent).then(function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy the assumptions'; }, 1800); }); });
    if (window.QMSite) [out, more].forEach(function (x) { window.QMSite.figures(x); each('svg[data-points]', function (s) { window.QMSite.readout(s, JSON.parse(s.getAttribute('data-points'))); }, x); });
  }

  /* ---- a report that opens in any browser and prints. One file, no links to load. ---- */
  function report() {
    var t = tables(), c = got.capital, css = 'body{font:16px/1.55 system-ui,Arial,sans-serif;color:#0f1513;max-width:820px;margin:32px auto;padding:0 20px;--em:#00824c;--am:#a86f00;--bl:#1f66c1;--tx:#0f1513;--tx3:#5b6862;--ln:#dbe2df;--ln2:#b4c0ba;--s1:#fff}h1{font-size:28px;line-height:1.2}h2{font-size:20px;margin:32px 0 8px}table{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0 20px}caption{text-align:left;color:#5b6862;padding-bottom:6px}th,td{text-align:left;padding:6px 10px 6px 0;border-bottom:1px solid #dbe2df}.n{text-align:right}.hyp{border-left:3px solid #a86f00;padding:8px 14px;background:#fbf6ec}figure{margin:20px 0;break-inside:avoid}figcaption{font-weight:600}.sub{display:block;font-weight:400;color:#5b6862;font-size:14px}svg{width:100%;height:auto}text{font:12.5px system-ui,Arial;fill:#5b6862}.lb{fill:#0f1513;font-weight:600}.grid{stroke:#dbe2df}.axis{stroke:#b4c0ba}.l1{fill:none;stroke:#00824c;stroke-width:2}.ref{stroke:#5b6862;stroke-dasharray:4 4}.bd1{fill:#00824c;opacity:.12}.bd2{fill:#00824c;opacity:.2}.pth{fill:none;stroke:#5b6862;opacity:.28}.b1{fill:#00824c}.b2{fill:#1f66c1}.b3{fill:#a86f00}.cross{display:none}.q-legend{font-size:13px;color:#38433e}.q-legend span{margin-right:16px}.q-legend i{display:none}pre{white-space:pre-wrap;background:#eff3f1;padding:14px;font-size:13px}@media print{body{margin:0}}';
    K.width(720); var f = fan(), g = charts(720), strip = function (x) { return x.replace(/ data-points="[^"]*"/g, ''); };
    return '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Monte Carlo simulation report</title><style>' + css + '</style></head><body><h1>Monte Carlo trading simulation</h1><p class="hyp"><strong>Hypothetical.</strong> Results of a model with the inputs below. Not a forecast, not a trading record and not investment advice.</p>' +
      cards(['Result', 'Value', 'Precision'], T.tiles(res, c, S.wilson), 'Main results, from a start of ' + money(c) + '.') + '<h2>What it means</h2>' + T.read(res, c).map(function (x) { return '<p>' + esc(x) + '</p>'; }).join('') + strip(f + g) + '<h2>Position sizes</h2>' + t.sizes + '<h2>Chance of losing 10% to 50%</h2>' + t.losses + '<h2>Losing streaks</h2>' + t.streaks + '<h2>Percentiles</h2>' + t.percentiles + '<h2>Other measures</h2>' + t.facts +
      '<h2>Assumptions</h2><pre>' + esc(T.assumptions(res, got).join('\n')) + '</pre><p>Made in the browser with quantmedia.io. Method, formulas and tests: https://quantmedia.io/tools/monte-carlo-trading-simulator.html</p></body></html>';
  }
  function csv() {
    var c = got.capital, q = function (s) { return '"' + String(s).replace(/"/g, '""') + '"'; }, L = ['# Hypothetical simulation. quantmedia.io. Not a forecast and not investment advice.', 'section,name,value'], l = res.levels[res.base];
    ['mode', 'n', 'sims', 'seed', 'block', 'winRate', 'win', 'loss', 'cost', 'risk', 'unit', 'capital', 'ruin'].forEach(function (k) { if (got[k] !== undefined && got[k] !== null) L.push('input,' + k + ',' + q(got[k])); });
    if (got.trades) L.push('input,trades_read,' + got.trades.length);
    res.levels.forEach(function (x) {
      var rows = [['median_final', x.final[2] * c], ['mean_final', x.mean * c], ['p05_final', x.final[0] * c], ['p25_final', x.final[1] * c], ['p75_final', x.final[3] * c], ['p95_final', x.final[4] * c], ['share_below_start', x.below], ['share_profit', x.profit], ['share_reaching_ruin', x.ruin], ['share_ending_at_or_below_ruin', x.atFloor], ['share_bankrupt', x.bankrupt], ['median_max_drawdown', x.drawdown[2]], ['p95_max_drawdown', x.drawdown[4]], ['mean_return_of_worst_5pct', x.shortfall]];
      if (x.exact) rows.push(['exact_mean_final', x.exact.mean * c], ['exact_share_below_start', x.exact.below], ['exact_share_reaching_ruin', x.exact.ruin], ['exact_share_ending_at_or_below_ruin', x.exact.atFloor]);
      if (x.ruin === 0) rows.push(['share_reaching_ruin_upper_95', M.zeroBound(res.config.sims)]);
      rows.forEach(function (r) { L.push('size_' + x.size + 'x,' + r[0] + ',' + r[1]); });
    });
    res.lost.forEach(function (r, i) { L.push('share_ever_losing_of_start,' + r[0] + ',' + r[1], 'share_with_drawdown_of_at_least,' + r[0] + ',' + l.deeper[i][1]); });
    res.streak.table.forEach(function (r) { L.push('share_with_losing_streak_of_at_least,' + r[0] + ',' + r[1]); });
    L.push('', 'percentile,final_value,max_drawdown'); l.percentiles.forEach(function (r) { L.push([r[0] * 100, r[1] * c, r[2]].join(',')); });
    L.push('', 'trade,p05,p25,median,p75,p95'); res.bands.forEach(function (b, i) { L.push([res.at[i]].concat(b.map(function (v) { return v * c; })).join(',')); });
    L.push('', 'rank,final_value,max_drawdown_sorted_separately');
    for (var i = 0; i < l.finals.length; i += Math.max(1, Math.floor(l.finals.length / 10000))) L.push([i + 1, l.finals[i] * c, l.drawdowns[i]].join(','));
    return L.join('\n') + '\n';
  }

  /* ---- controls ---- */
  form.addEventListener('submit', function (e) { e.preventDefault(); run(true); });
  form.addEventListener('input', function (e) {
    var n = e.target.name;
    if (n === 'trades') { chosen = null; F.example.value = 'own'; }
    if (n === 'example') { chosen = null; if (EX[e.target.value]) { F.trades.value = EX[e.target.value]; F.unit.value = 'pct'; } else F.trades.value = ''; }
    if (n === 'mode') track('simulation_method_selected', { method: e.target.value });
    layout();
    if (n === 'mode' || n === 'example' && e.target.value !== 'own') return run(false);                     // a different question: answer it at once
    if (worker) { worker.terminate(); worker = null; busy(false); }
    if (res) out.classList.add('stale'); say.textContent = 'Inputs changed. Run again to update the results.';
  });
  pick.addEventListener('change', function (e) { e.stopPropagation(); chosen = pick.value === '' ? null : pick.value; if (chosen !== null) run(true); });
  form.addEventListener('reset', function () { if (form.noReset) return; chosen = null; current = ''; history.replaceState({ mc: '' }, '', bare()); setTimeout(function () { run(false); }, 0); });
  K.opener(F.trades, function () { chosen = null; F.example.value = 'own'; track('simulation_csv_imported', { method: F.mode.value }); run(true); });
  [['mcLog', 'log'], ['mcPaths', 'paths']].forEach(function (b) { var el = d.getElementById(b[0]); el.addEventListener('click', function () { opt[b[1]] = !opt[b[1]]; el.setAttribute('aria-pressed', String(opt[b[1]])); if (res) show(); }); });
  $('#mcCsv').addEventListener('click', function () { if (res) { K.download('quantmedia-monte-carlo.csv', 'text/csv', csv()); track('simulation_report_downloaded', { format: 'csv' }); } });
  $('#mcReport').addEventListener('click', function () { if (res) { K.download('quantmedia-monte-carlo-report.html', 'text/html', report()); show(); track('simulation_report_downloaded', { format: 'html' }); } });
  $('#mcLink').addEventListener('click', function (e) {
    var url = link(), b = e.target, old = 'Copy a link';
    if (!url) { $('#mcNote').textContent = 'Your own trades are never put in a link, so this run cannot be shared. Links work for the win/loss method and for the example lists.'; return; }
    b.setAttribute('data-url', url);
    navigator.clipboard.writeText(url).then(function () { b.textContent = 'Copied, without your capital'; setTimeout(function () { b.textContent = old; }, 2600); }, function () { window.prompt('Copy this link', url); });
    track('simulation_shared', { method: F.mode.value });
  });

  /* ---- phones: a bar with the run button and a way to the results and back. It
     belongs to the tool and leaves with it, so it never covers the text or an ad. ---- */
  var seen = { row: false, tool: false, more: false, out: false }, jump = $('#mcJump');
  if (window.IntersectionObserver) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { seen[e.target === go.parentNode ? 'row' : e.target === tool ? 'tool' : e.target === out ? 'out' : 'more'] = e.isIntersecting; });
      dock.classList.toggle('on', (seen.tool || seen.more) && !seen.row);
      jump.classList.toggle('back', seen.out || seen.more); jump.querySelector('span').textContent = seen.out || seen.more ? 'Edit inputs' : 'Results';
    }, { rootMargin: '-64px 0px -64px 0px' });
    [go.parentNode, tool, out, more].forEach(function (e) { io.observe(e); });
  }
  jump.addEventListener('click', function () { (jump.classList.contains('back') ? form : out).scrollIntoView({ block: 'start' }); });
  $('#mcRun2').addEventListener('click', function () { run(true); });
  each('details[data-wide]', function (x) { x.open = wideScreen.matches; });

  var wide = out.clientWidth, timer;
  window.addEventListener('resize', function () { clearTimeout(timer); timer = setTimeout(function () { if (res && Math.abs(out.clientWidth - wide) > 24) { wide = out.clientWidth; show(); } }, 180); });

  var h = fromHash(), s = history.state;
  if (h !== null) { history.replaceState({ mc: S.scenario(h).text }, '', bare()); load(h, true); }
  else if (s && typeof s.mc === 'string') load(s.mc, false);
  else { history.replaceState({ mc: '' }, ''); layout(); run(false); }
});

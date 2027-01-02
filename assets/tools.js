/* Calculator pages. Each <form data-tool="name"> is read, validated, computed
   with QMath and rendered into the .q-out that follows it. Nothing is sent
   anywhere: a shared link keeps its inputs after the #, which browsers do not
   transmit to the server. Fields marked data-private (balances, holdings, return
   series) are left out of links, and the # part is removed from the address bar as
   soon as it is read, so that no script on the page can report it.
   Other files add calculators to window.QMTools before the page has loaded. */
(function () {
  'use strict';
  var M = window.QMath;

  /* ---- formatting ---- */
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function num(v, d) {
    if (v === Infinity) return 'never';
    return v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }).replace('-', '\u2212');
  }
  function pct(v, d) { return v === Infinity ? 'never' : num(v * 100, d == null ? 2 : d) + '%'; }
  function money(v) { return num(v, Math.abs(v) >= 1000 ? 0 : 2); }

  /* ---- charts, same marks as the server-rendered ones. CW is the width of the
     result column, so text is drawn at its real size on every screen. ---- */
  var CW = 720;
  function ticks(lo, hi, n) {
    var span = hi - lo || 1, step = Math.pow(10, Math.floor(Math.log10(span / n))), e = span / n / step;
    step *= e >= 7.5 ? 10 : e >= 3.5 ? 5 : e >= 1.5 ? 2 : 1;
    var out = [];
    for (var v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    return out;
  }
  function chart(o) {
    var W = CW, H = W < 480 ? 250 : 290, L = 54, R = 16, T = 12, B = 44, cls = ['l1', 'l2', 'l3'];
    var ys = [];
    o.series.forEach(function (s) { ys = ys.concat(s.y.filter(isFinite)); });
    (o.refs || []).forEach(function (r) { ys.push(r.y); });
    var y0 = o.y0 != null ? o.y0 : Math.min.apply(null, ys), y1 = o.y1 != null ? o.y1 : Math.max.apply(null, ys);
    if (y0 === y1) { y0 -= 1; y1 += 1; }
    var tx = o.log ? Math.log10 : function (v) { return v; };
    var a = tx(o.x[0]), b = tx(o.x[o.x.length - 1]);
    function X(v) { return L + (tx(v) - a) / (b - a) * (W - L - R); }
    function Y(v) { return T + (y1 - v) / (y1 - y0) * (H - T - B); }
    var s = '';
    ticks(y0, y1, 5).forEach(function (v) {
      s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/>' +
        '<text x="' + (L - 8) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(o.fy(v)) + '</text>';
    });
    (o.xt || ticks(o.x[0], o.x[o.x.length - 1], W < 480 ? 4 : 6)).forEach(function (v) {
      s += '<text x="' + X(v).toFixed(1) + '" y="' + (H - 20) + '" text-anchor="middle">' + esc(o.fx(v)) + '</text>';
    });
    s += '<text x="' + ((L + W - R) / 2) + '" y="' + (H - 3) + '" text-anchor="middle">' + esc(o.xl) + '</text>';
    (o.refs || []).forEach(function (r) {
      s += '<line class="ref" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(r.y).toFixed(1) + '" y2="' + Y(r.y).toFixed(1) + '"/>';
    });
    o.series.forEach(function (q, k) {
      var p = '', pen = 'M';
      q.y.forEach(function (v, i) {
        if (!isFinite(v)) { pen = 'M'; return; }
        p += pen + X(o.x[i]).toFixed(1) + ' ' + Y(Math.max(y0, Math.min(y1, v))).toFixed(1);
        pen = 'L';
      });
      if (o.area && k === 0) s += '<path class="ar" d="' + p + 'L' + X(o.x[o.x.length - 1]).toFixed(1) + ' ' + Y(o.area === true ? y0 : o.area(y0, y1)).toFixed(1) + 'L' + X(o.x[0]).toFixed(1) + ' ' + Y(o.area === true ? y0 : o.area(y0, y1)).toFixed(1) + 'Z"/>';
      s += '<path class="' + cls[k] + '" d="' + p + '"/>';
    });
    if (o.mark) s += '<circle class="dot" r="5" cx="' + X(o.mark[0]).toFixed(1) + '" cy="' + Y(o.mark[1]).toFixed(1) + '"/>';
    s += '<line class="cross" y1="' + T + '" y2="' + (H - B) + '"/>';
    var pts = o.x.map(function (v, i) {
      return [+X(v).toFixed(1), +Y(o.series[0].y[i]).toFixed(1), o.xn + ' ' + o.fx(v) + ': ' + o.series.map(function (q) {
        return (o.series.length > 1 ? q.name + ' ' : '') + o.fy(q.y[i], 1);
      }).join(', ')];
    }).filter(function (p) { return isFinite(p[1]); });
    var leg = o.series.length > 1 || o.refs ? '<div class="q-legend">' + (o.series.length > 1 ? o.series.map(function (q, k) {
      return '<span><i class="s' + (k + 1) + '"></i>' + esc(q.name) + '</span>';
    }).join('') : '') + (o.refs || []).map(function (r) { return '<span><i class="dash"></i>' + esc(r.name) + '</span>'; }).join('') + '</div>' : '';
    return figure(o, leg, W, H, s, ' data-points="' + esc(JSON.stringify(pts)) + '"');
  }
  function figure(o, leg, W, H, s, attrs) {
    return '<figure class="q-fig"><figcaption>' + esc(o.title) + '<span class="sub">' + esc(o.sub) + '</span></figcaption>' + leg +
      '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.title + '. ' + o.sub) + '"' + (attrs || '') + '>' + s + '</svg></figure>';
  }

  /* Plausible true values around an estimate. The shaded share of the area is the
     probability the calculator reports: Phi((estimate - mark) / se). */
  function density(o) {
    var W = CW, H = W < 480 ? 220 : 240, L = 10, R = 10, T = 26, B = 42, lo = Math.min(o.at - 3.6 * o.se, o.mark - o.se), hi = Math.max(o.at + 3.6 * o.se, o.mark + o.se);
    function X(v) { return L + (v - lo) / (hi - lo) * (W - L - R); }
    function Y(d) { return H - B - d * (H - T - B); }
    function f(v) { return Math.exp(-0.5 * Math.pow((v - o.at) / o.se, 2)); }
    function path(a, b) { return range(a, b, 90).map(function (v, i) { return (i ? 'L' : 'M') + X(v).toFixed(1) + ' ' + Y(f(v)).toFixed(1); }).join(''); }
    var end = function (v, other) { return X(v) > other ? 'start' : 'end'; }, s = '';
    if (o.mark < hi) s += '<path class="b1" style="opacity:.3" d="' + path(Math.max(lo, o.mark), hi) + 'L' + X(hi).toFixed(1) + ' ' + (H - B) + 'L' + X(Math.max(lo, o.mark)).toFixed(1) + ' ' + (H - B) + 'Z"/>';
    s += '<path class="l1" d="' + path(lo, hi) + '"/><line class="axis" x1="' + L + '" x2="' + (W - R) + '" y1="' + (H - B) + '" y2="' + (H - B) + '"/>';
    ticks(lo, hi, W < 480 ? 4 : 6).forEach(function (v) { s += '<text x="' + X(v).toFixed(1) + '" y="' + (H - B + 17) + '" text-anchor="middle">' + num(v, hi - lo < 2 ? 1 : 1) + '</text>'; });
    s += '<line class="ref" style="stroke:var(--tx);stroke-dasharray:none" x1="' + X(o.mark).toFixed(1) + '" x2="' + X(o.mark).toFixed(1) + '" y1="' + (T - 8) + '" y2="' + (H - B) + '"/>' +
      '<text class="lb" x="' + (X(o.mark) + (X(o.mark) > W / 2 ? -7 : 7)).toFixed(1) + '" y="' + (T - 1) + '" text-anchor="' + (X(o.mark) > W / 2 ? 'end' : 'start') + '">' + esc(o.markName) + ' ' + num(o.mark, 2) + '</text>' +
      '<text x="' + W / 2 + '" y="' + (H - 4) + '" text-anchor="middle">' + esc(o.xl) + '</text>';
    return figure(o, '', W, H, s);
  }

  /* Horizontal bars. rows: [name, [[from, to, class], ...], label] */
  function hbars(o) {
    var W = CW, over = W < 480, L = over ? 0 : Math.min(190, 20 + 7.3 * Math.max.apply(null, o.rows.map(function (r) { return r[0].length; }))), R = 64, n = o.rows[0][1].length, RH = (over ? 24 : 12) + 16 * (o.stack ? 1 : n), H = RH * o.rows.length + 8;
    var all = [0]; o.rows.forEach(function (r) { r[1].forEach(function (b) { all.push(b[0], b[1]); }); });
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all); if (lo === hi) hi = lo + 1;
    function X(v) { return L + (v - lo) / (hi - lo) * (W - L - R) + (lo < 0 ? 34 * (1 - (v - lo) / (hi - lo)) : 0); }
    var s = '';
    o.rows.forEach(function (r, i) {
      var y = RH * i + (over ? 22 : 8);
      s += '<text class="nm" x="' + (over ? 0 : L - 14) + '" y="' + (over ? y - 6 : y + (RH - 12) / 2 + 4) + '" text-anchor="' + (over ? 'start' : 'end') + '">' + esc(r[0]) + '</text>';
      r[1].forEach(function (b, k) {
        var a = X(Math.min(b[0], b[1])), w = Math.max(1, X(Math.max(b[0], b[1])) - a), yy = y + (o.stack ? 0 : k * 16);
        s += '<rect class="' + b[2] + '" x="' + a.toFixed(1) + '" y="' + yy + '" width="' + w.toFixed(1) + '" height="12" rx="1.5"/>' +
          '<text' + (k === n - 1 ? ' class="lb"' : '') + ' x="' + (b[1] < 0 && b[0] === 0 ? a - 6 : a + w + 7).toFixed(1) + '" y="' + (yy + 10.5) + '"' + (b[1] < 0 && b[0] === 0 ? ' text-anchor="end"' : '') + '>' + esc(b[3]) + '</text>';
      });
    });
    if (!over || lo < 0) s += '<line class="axis" x1="' + X(0).toFixed(1) + '" x2="' + X(0).toFixed(1) + '" y1="2" y2="' + H + '"/>';
    return figure(o, o.legend || '', W, H, s);
  }
  function gauge(g) {
    return '<div class="q-gauge' + ((g[0] >= g[1]) !== !!g[2] ? '' : ' low') + '" aria-hidden="true"><i style="width:' + (100 * Math.max(0, Math.min(1, g[0]))).toFixed(1) + '%"></i><u style="left:' + 100 * g[1] + '%"></u><s style="left:' + 100 * g[1] + '%">' + pct(g[1], 0) + '</s></div>';
  }
  function range(a, b, n, log) {
    var out = [];
    for (var i = 0; i <= n; i++) out.push(log ? Math.pow(10, Math.log10(a) + (Math.log10(b) - Math.log10(a)) * i / n) : a + (b - a) * i / n);
    return out;
  }
  function table(head, rows, cap) {
    return '<div class="q-scroll"><table class="q-table"><caption>' + esc(cap) + '</caption><thead><tr>' + head.map(function (h, i) {
      return '<th' + (i ? ' class="n"' : '') + '>' + esc(h) + '</th>';
    }).join('') + '</tr></thead><tbody>' + rows.map(function (r) {
      return '<tr>' + r.map(function (c, i) { return i ? '<td class="n">' + esc(c) + '</td>' : '<th>' + esc(c) + '</th>'; }).join('') + '</tr>';
    }).join('') + '</tbody></table></div>';
  }

  /* ---- the calculators: values in, {tiles, read, steps, extra} out ---- */
  var TOOLS = {
    dsr: function (v) {
      var f = Math.sqrt(v.ppy), sr = v.sr / f, trials = v.trials, sdT = v.sd / f, from = 'entered';
      if (v.list && v.list.length) {
        if (v.list.length < 2) throw new RangeError('Paste at least two trial Sharpe ratios, or clear the box and enter the count and dispersion.');
        trials = v.list.length; sdT = M.sd(v.list) / f; from = 'from your ' + trials + ' pasted trials';
      }
      var r = M.dsr(sr, v.n, v.skew, v.kurt, trials, sdT), nul = Math.sqrt(1 / (v.n - 1));
      var ok = r.dsr >= 0.95, xs = range(1, 10000, 60, true).map(Math.round).filter(function (x, i, a) { return x !== a[i - 1]; });
      return {
        tiles: [['Deflated Sharpe Ratio', pct(r.dsr), ok ? 'at or above the 95% convention' : 'below the 95% convention'],
          ['Sharpe to beat', num(r.benchmark * f, 2), 'annualised; best of ' + num(trials, 0) + ' with no skill'],
          ['PSR against zero', pct(r.psrZero), 'what you would report ignoring the search']],
        read: (ok ? 'The record clears the bar that luck alone would set. ' : 'The record does not clear the bar that luck alone would set. ') +
          'After ' + num(trials, 0) + ' trials with this much dispersion, the best no-skill strategy is expected to show an annualised Sharpe of ' + num(r.benchmark * f, 2) +
          '. Yours is ' + num(v.sr, 2) + ', and the probability that its true value exceeds that hurdle is ' + pct(r.dsr, 1) + '.' +
          (sdT < nul * 0.8 ? ' Check the dispersion: ' + num(v.n, 0) + ' observations of pure noise already scatter by about ' + num(nul * f, 2) + ' annualised, more than you entered.' : ''),
        steps: ['Sharpe per observation      = ' + v.sr + ' / sqrt(' + v.ppy + ') = ' + sr.toFixed(5),
          'dispersion per observation  = ' + sdT.toFixed(5) + '  (' + from + ')',
          'SR0 = sd * [(1-g)*Z(1-1/N) + g*Z(1-1/(N*e))] = ' + r.benchmark.toFixed(5),
          'denominator = sqrt(1 - g1*SR + (g2-1)/4*SR^2) = ' + r.denominator.toFixed(5),
          'z = (SR - SR0) * sqrt(n-1) / denominator      = ' + r.z.toFixed(4),
          'DSR = Phi(z)                                  = ' + r.dsr.toFixed(5)],
        gauge: [r.dsr, 0.95],
        extra: density({ title: 'Where the true Sharpe ratio could be', sub: 'The shaded part of the curve is the Deflated Sharpe Ratio: the chance of being above the Sharpe to beat.', at: v.sr, se: r.denominator / Math.sqrt(v.n - 1) * f,
          mark: r.benchmark * f, markName: 'Sharpe to beat', xl: 'True Sharpe ratio' + (v.ppy > 1 ? ' (annualised)' : '') }) +
          chart({ area: true, title: 'The same record, judged after more and more trials', sub: 'Deflated Sharpe Ratio against the number of trials, all other inputs as entered.',
          x: xs, log: true, xt: [1, 10, 100, 1000, 10000], fx: function (x) { return num(x, 0); }, fy: function (y, p) { return pct(y, p ? 1 : 0); }, xl: 'Number of trials (log scale)', xn: 'Trials', y0: 0, y1: 1,
          series: [{ name: 'DSR', y: xs.map(function (N) { return M.dsr(sr, v.n, v.skew, v.kurt, N, sdT).dsr; }) }], refs: [{ y: 0.95, name: '95% convention' }], mark: [Math.max(1, Math.min(10000, trials)), r.dsr] }),
        rows: [['dsr', r.dsr], ['benchmark_sharpe_annualised', r.benchmark * f], ['psr_vs_zero', r.psrZero], ['z', r.z], ['trials_used', trials], ['dispersion_used_annualised', sdT * f]]
      };
    },

    sharpe: function (v) {
      var f = M.annualisationFactor(v.ppy, v.rho), sr = v.sr / f, bm = v.bench / f;
      var ci = M.sharpeInterval(sr, v.n, v.skew, v.kurt, v.conf), p = M.psr(sr, bm, v.n, v.skew, v.kurt);
      var need = M.minTrackRecord(sr, bm, v.skew, v.kurt, v.conf), nObs = need === Infinity ? Infinity : Math.max(2, Math.ceil(need));
      var top = Math.max(v.n * 1.5, isFinite(nObs) ? Math.min(nObs * 1.3, v.n * 20) : v.n * 3), xs = range(Math.max(4, v.ppy / 4), top, 60);
      function at(n) { return ci.z * Math.sqrt(p.variance / (n - 1)); }
      return {
        tiles: [[num(v.conf * 100, 0) + '% interval', num(ci.low * f, 2) + ' to ' + num(ci.high * f, 2), 'annualised Sharpe'],
          ['Standard error', num(ci.se * f, 2), 'annualised'],
          ['Minimum track record', nObs === Infinity ? 'Never' : num(nObs, 0) + ' obs', nObs === Infinity ? 'observed Sharpe is not above the benchmark' : num(nObs / v.ppy, 1) + ' years'],
          ['Probability above benchmark', pct(p.psr, 1), 'PSR against ' + num(v.bench, 2)]],
        read: nObs === Infinity ? 'The observed Sharpe is not above the benchmark, so no amount of extra data at this level would support the claim.' :
          'With ' + num(v.n, 0) + ' observations (' + num(v.n / v.ppy, 1) + ' years) an annualised Sharpe of ' + num(v.sr, 2) + ' is compatible with true values from ' + num(ci.low * f, 2) + ' to ' + num(ci.high * f, 2) + '. ' +
          (v.n >= nObs ? 'The record is already longer than the ' + num(nObs, 0) + ' observations needed' : 'It takes ' + num(nObs, 0) + ' observations (' + num(nObs / v.ppy, 1) + ' years) at this same level') +
          ' to say, at ' + num(v.conf * 100, 0) + '% one-sided confidence, that the true Sharpe is above ' + num(v.bench, 2) + '.',
        steps: ['annualising factor          = ' + f.toFixed(4) + (v.rho ? '  (sqrt(' + v.ppy + ') = ' + Math.sqrt(v.ppy).toFixed(4) + ' without autocorrelation)' : '  = sqrt(' + v.ppy + ')'),
          'Sharpe per observation      = ' + v.sr + ' / ' + f.toFixed(4) + ' = ' + sr.toFixed(5),
          'variance term V             = 1 - g1*SR + (g2-1)/4*SR^2 = ' + p.variance.toFixed(5),
          'standard error              = sqrt(V / (n-1)) = ' + ci.se.toFixed(5) + ' per observation',
          'interval                    = SR +/- ' + ci.z.toFixed(4) + ' * SE',
          'minimum track record        = 1 + V * (' + M.normInv(v.conf).toFixed(4) + ' / (SR - SR*))^2 = ' + (need === Infinity ? 'never' : need.toFixed(1))],
        extra: chart({ title: 'How the interval narrows with a longer record', sub: 'Interval for the annualised Sharpe if the same Sharpe, skewness and kurtosis persist.', x: xs, fx: function (x) { return num(x / v.ppy, x / v.ppy < 10 ? 1 : 0); },
          xt: ticks(xs[0] / v.ppy, top / v.ppy, CW < 480 ? 4 : 6).map(function (y) { return y * v.ppy; }).filter(function (x) { return x >= xs[0]; }), fy: function (y) { return num(y, 1); }, xl: 'Length of record (years)', xn: 'Years',
          series: [{ name: 'Lower bound', y: xs.map(function (n) { return (sr - at(n)) * f; }) }, { name: 'Upper bound', y: xs.map(function (n) { return (sr + at(n)) * f; }) }], refs: [{ y: v.bench, name: 'Benchmark' }], mark: [v.n, ci.low * f] }),
        rows: [['interval_low', ci.low * f], ['interval_high', ci.high * f], ['standard_error', ci.se * f], ['min_track_record_obs', nObs], ['psr', p.psr], ['annualising_factor', f]]
      };
    },

    portfolio: function (v) {
      var n = v.assets.length, w = v.assets.map(function (a) { return a[1] / 100; }), s = v.assets.map(function (a) { return a[2] / 100; }), C = v.corr;
      if (C.length !== n) throw new RangeError('You listed ' + n + ' assets but the correlation matrix has ' + C.length + ' rows.');
      var p = M.portfolioRisk(w, s, C), L = M.normalLoss(p.vol, v.days, v.conf), name = v.assets.map(function (a) { return a[0]; });
      var top = p.share.indexOf(Math.max.apply(null, p.share)), alt = [['Your weights', w]];
      if (s.every(function (x) { return x > 0; })) alt.push(['Equal weight', w.map(function () { return 1 / n; })], ['Inverse volatility', M.inverseVolWeights(s)], ['Equal risk contribution', M.equalRiskWeights(s, C)]);
      var res = alt.map(function (a) { var q = M.portfolioRisk(a[1], s, C); return [a[0], q]; });
      return {
        tiles: [['Portfolio volatility', pct(p.vol), 'annualised'], ['Diversification ratio', num(p.diversificationRatio, 2), '1.00 means none'],
          ['Largest risk share', pct(p.share[top], 0), name[top] + ', at ' + pct(w[top], 0) + ' of weight'],
          [num(v.days, 0) + '-day loss at ' + num(v.conf * 100, 0) + '%', money(L.var * v.value), 'normal returns; shortfall ' + money(L.es * v.value)]],
        read: name[top] + ' is ' + pct(w[top], 0) + ' of the money and ' + pct(p.share[top], 0) + ' of the risk. Weights spread like ' + num(p.effectiveAssets, 1) + ' equal positions, and imperfect correlation takes volatility from ' +
          pct(p.standalone, 1) + ' (the weighted average) down to ' + pct(p.vol, 1) + '.' + (Math.abs(p.net - 1) > 0.0005 ? ' The weights add to ' + pct(p.net, 1) + ', not 100%; the result treats the difference as cash or borrowing with no risk.' : ''),
        steps: ['variance          = w\' * Cov * w = ' + (p.vol * p.vol).toFixed(6), 'volatility        = sqrt(variance) = ' + p.vol.toFixed(5),
          'weighted average  = sum |w| * vol = ' + p.standalone.toFixed(5), 'diversification   = ' + p.standalone.toFixed(5) + ' / ' + p.vol.toFixed(5) + ' = ' + p.diversificationRatio.toFixed(4),
          'risk share i      = w_i * (Cov * w)_i / variance', 'loss at ' + pct(v.conf, 0) + '       = ' + M.normInv(v.conf).toFixed(4) + ' * vol * sqrt(' + v.days + '/252) = ' + pct(L.var)],
        extra: hbars({ title: 'Share of the money and share of the risk', sub: 'A risk bar longer than its weight bar marks a holding that matters more than it looks.',
          legend: '<div class="q-legend"><span><i class="sq c5"></i>Weight</span><span><i class="sq"></i>Risk share</span></div>',
          rows: name.map(function (a, i) { return [a.length > 24 ? a.slice(0, 23) + '\u2026' : a, [[0, w[i], 'b5', pct(w[i], 0)], [0, p.share[i], 'b1', pct(p.share[i], 0)]]]; }) }) + table(['Asset', 'Weight', 'Volatility', 'Risk share', 'Risk share / weight'], name.map(function (a, i) {
          return [a, pct(w[i], 1), pct(s[i], 1), pct(p.share[i], 1), w[i] ? num(p.share[i] / w[i], 2) + 'x' : ''];
        }), 'Where the risk comes from. Shares add to 100%; a negative share means the position offsets the rest.') +
          table([''].concat(res.map(function (r) { return r[0]; })), [
            ['Volatility'].concat(res.map(function (r) { return pct(r[1].vol, 2); })),
            ['Diversification ratio'].concat(res.map(function (r) { return num(r[1].diversificationRatio, 2); })),
            ['Largest risk share'].concat(res.map(function (r) { return pct(Math.max.apply(null, r[1].share), 0); }))
          ].concat(name.map(function (a, k) { return [a + ', weight'].concat(alt.map(function (q) { return pct(q[1][k], 1); })); })), 'The same assets under three rules that need no return forecast.'),
        rows: [['volatility', p.vol], ['diversification_ratio', p.diversificationRatio], ['effective_positions', p.effectiveAssets], ['loss_at_confidence', L.var], ['expected_shortfall', L.es]].concat(name.map(function (a, i) { return ['risk_share_' + a, p.share[i]]; }))
      };
    },

    position: function (v) {
      var r = M.positionSize({ equity: v.equity, riskPct: v.risk, entry: v.entry, stop: v.stop, target: v.target, cost: v.cost, lot: v.lot, gap: v.gap });
      if (r.units <= 0) throw new RangeError('At this risk budget the position rounds down to zero units. Raise the risk, tighten the stop or use a smaller tradable unit.');
      var k = r.rewardRisk ? M.kelly(v.win, r.rewardRisk) : null, loss = 1 - v.win;
      var rows = [3, 5, 8, 10, 15].map(function (c) { return [c + ' losses in a row', pct(1 - Math.pow(1 - v.risk, c), 1), pct(M.recoveryGain(1 - Math.pow(1 - v.risk, c)), 1), pct(M.losingStreak(loss, c, v.trades), 1)]; });
      return {
        tiles: [['Position', num(r.units, v.lot < 1 ? 4 : 0) + ' units', r.long ? 'long' : 'short'], ['Loss if stopped', money(r.loss), pct(r.loss / v.equity) + ' of the account'],
          ['Position value', money(r.notional), pct(r.exposure, 0) + ' of the account'], ['Break-even win rate', r.breakEvenWinRate ? pct(r.breakEvenWinRate, 1) : 'n/a', 'reward to risk ' + num(r.rewardRisk, 2) + ', after costs']],
        read: 'Risking ' + pct(v.risk) + ' of ' + money(v.equity) + ' with a stop ' + num(Math.abs(v.entry - v.stop), 2) + ' away gives ' + num(r.units, v.lot < 1 ? 4 : 0) + ' units. If the price gaps ' + pct(v.gap, 0) + ' beyond the stop the loss is ' + money(r.gapLoss) +
          ' (' + pct(r.gapLoss / v.equity, 1) + ' of the account), not ' + money(r.loss) + '. ' + (r.exposure > 1 ? 'The position is larger than the account, so it needs borrowed money. ' : '') +
          (k > 0 ? 'At a ' + pct(v.win, 0) + ' win rate the trade has a positive expectation; full Kelly would risk ' + pct(k, 1) + ', a figure that is only as good as that win rate.' : 'At a ' + pct(v.win, 0) + ' win rate the trade loses money on average, so no position size makes it worth taking.'),
        steps: ['risk per unit      = |entry - stop| + cost = ' + r.riskPerUnit.toFixed(4), 'budget             = ' + v.equity + ' * ' + v.risk + ' = ' + r.budget.toFixed(2),
          'units              = ' + r.budget.toFixed(2) + ' / ' + r.riskPerUnit.toFixed(4) + ' = ' + r.rawUnits.toFixed(4) + ', rounded down to ' + r.units,
          'reward to risk     = (|target - entry| - cost) / risk per unit = ' + r.rewardRisk.toFixed(4), 'break-even win     = 1 / (1 + reward to risk) = ' + r.breakEvenWinRate.toFixed(4),
          'Kelly fraction     = p - (1 - p) / reward to risk = ' + k.toFixed(4)],
        extra: hbars({ title: 'What the stop promises and what a gap costs', sub: 'Loss as a share of the account.', rows: [['Stopped at the stop', [[0, r.loss / v.equity, 'b1', pct(r.loss / v.equity, 1)]]],
          ['Price gaps ' + pct(v.gap, 0) + ' past it', [[0, r.gapLoss / v.equity, 'b3', pct(r.gapLoss / v.equity, 1)]]]] }) + table(['Losing run', 'Account down', 'Gain to recover', 'Chance in ' + num(v.trades, 0) + ' trades'], rows, 'What a losing run does at this risk level, and how likely one is if trades are independent.'),
        rows: [['units', r.units], ['loss_at_stop', r.loss], ['loss_with_gap', r.gapLoss], ['notional', r.notional], ['reward_to_risk', r.rewardRisk], ['break_even_win_rate', r.breakEvenWinRate], ['kelly_fraction', k]]
      };
    },

    drawdown: function (v) {
      var eq = v.mode === 'returns' ? M.equityFromReturns(v.series.map(function (x) { return x / 100; })) : v.series, r = M.drawdowns(eq), g = r.perPeriod;
      var rows = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8].map(function (x) { return [pct(x, 0), pct(M.recoveryGain(x), 1), num(M.recoveryPeriods(x, v.rate), 1)]; });
      var xs = r.underwater.map(function (_, i) { return i; }), cal = r.maxDrawdown > 0 ? (Math.pow(1 + g, v.ppy) - 1) / r.maxDrawdown : null;
      return {
        tiles: [['Maximum drawdown', pct(r.maxDrawdown, 1), r.maxDrawdown ? 'period ' + r.peak + ' to ' + r.trough : 'the series never falls'], ['Gain needed to recover', pct(M.recoveryGain(r.maxDrawdown), 1), 'from the low point'],
          ['Longest time below a peak', num(r.longest, 0) + ' periods', pct(r.periodsUnder / r.underwater.length, 0) + ' of the record'], ['Drawdown now', pct(r.current, 1), r.current ? num(M.recoveryPeriods(r.current, v.rate), 1) + ' periods at your rate' : 'at a high']],
        read: r.maxDrawdown ? 'The worst fall was ' + pct(r.maxDrawdown, 1) + ', which takes a gain of ' + pct(M.recoveryGain(r.maxDrawdown), 1) + ' to undo. ' + (r.recovery === null ? 'It had not been recovered by the end of the series. ' : 'It took ' + (r.recovery - r.trough) + ' periods to get back. ') +
          (cal !== null ? 'Annualised return is ' + num(cal, 2) + ' times the maximum drawdown (the Calmar ratio).' : '') : 'The series never drops below an earlier high, so there is no drawdown to measure.',
        steps: ['drawdown at t      = 1 - equity(t) / highest equity so far', 'maximum            = ' + r.maxDrawdown.toFixed(5) + ' at period ' + r.trough, 'gain to recover    = 1 / (1 - ' + r.maxDrawdown.toFixed(4) + ') - 1 = ' + M.recoveryGain(r.maxDrawdown).toFixed(4),
          'ulcer index        = sqrt(mean(drawdown^2)) = ' + r.ulcer.toFixed(5), 'total return       = ' + pct(r.totalReturn), 'per period         = ' + pct(g, 3) + ' compounded'],
        extra: chart({ area: true, title: 'Value over time', sub: v.mode === 'returns' ? 'The returns compounded, starting at 100.' : 'The values as entered.', x: xs, fx: function (x) { return num(x, 0); }, fy: function (y, p) { return num(y, p ? 1 : 0); }, xl: 'Period', xn: 'Period',
          series: [{ name: 'Value', y: v.mode === 'returns' ? eq.map(function (x) { return 100 * x; }) : eq }] }) +
          chart({ area: function (a, b) { return b; }, title: 'Distance below the previous high', sub: 'Zero means a new high. Period 0 is the starting value.', x: xs, fx: function (x) { return num(x, 0); }, fy: function (y, p) { return pct(y, p ? 1 : 0); }, xl: 'Period', xn: 'Period', y1: 0, y0: -Math.max(r.maxDrawdown * 1.08, 0.01),
          series: [{ name: 'Drawdown', y: r.underwater.map(function (x) { return -x; }) }], mark: [r.trough, -r.maxDrawdown] }) +
          table(['Drawdown', 'Gain to recover', 'Periods at ' + pct(v.rate, 2)], rows, 'Recovery arithmetic at the growth rate you entered. "never" means the rate is zero or negative.'),
        rows: [['max_drawdown', r.maxDrawdown], ['gain_to_recover', M.recoveryGain(r.maxDrawdown)], ['longest_underwater_periods', r.longest], ['ulcer_index', r.ulcer], ['current_drawdown', r.current], ['total_return', r.totalReturn]]
      };
    },

    costs: function (v) {
      var o = { halfSpread: v.spread, commission: v.commission, participation: v.participation, dailyVol: v.dvol, impact: v.k, delay: v.delay, grossReturn: v.gross, vol: v.vol, turnover: v.turnover };
      var r = M.netOfCosts(o), c = r.cost, xs = range(0.0001, 0.2, 60, true);
      function at(p, k) { var q = Object.assign({}, o, { participation: p }); if (k != null) q.impact = k; return M.netOfCosts(q).net; }
      var cap = r.breakEvenParticipation;
      return {
        tiles: [['Net annual return', pct(r.net), 'from ' + pct(v.gross) + ' gross'], ['Annual cost', pct(r.drag), num(c.total, 1) + ' bp per side'], ['Sharpe after costs', num(r.netSharpe, 2), 'from ' + num(r.grossSharpe, 2) + ' before'],
          ['Turnover that breaks even', r.breakEvenTurnover === Infinity ? 'No limit' : num(r.breakEvenTurnover, 1) + 'x', 'a year, at this cost']],
        read: 'Trading ' + num(v.turnover, 1) + ' times the portfolio a year at ' + num(c.total, 1) + ' basis points per side costs ' + pct(r.drag) + ' a year and leaves ' + pct(r.net) + '. ' +
          (r.net <= 0 ? 'Costs consume the whole edge. ' : 'Costs take ' + pct(v.gross > 0 ? r.drag / v.gross : 0, 0) + ' of the gross return. ') +
          (cap === null ? '' : cap <= 0 ? 'Spread, fees and delay alone already exceed the gross return, whatever the order size.' : cap >= 1 ? 'On this model order size is not the binding limit.' : 'Because impact grows with order size, the edge is gone once orders reach ' + pct(cap, 1) + ' of daily volume.'),
        steps: ['half-spread        = ' + c.spread.toFixed(2) + ' bp', 'commission and fees = ' + c.commission.toFixed(2) + ' bp', 'impact             = ' + v.k + ' * ' + v.dvol + ' * sqrt(' + v.participation + ') = ' + c.impact.toFixed(2) + ' bp',
          'delay              = ' + v.dvol + ' * sqrt(' + v.delay + ' / 23400) = ' + c.delay.toFixed(2) + ' bp', 'total per side     = ' + c.total.toFixed(2) + ' bp', 'annual cost        = ' + v.turnover + ' * ' + c.total.toFixed(2) + ' / 10000 = ' + pct(r.drag, 3)],
        extra: (function () {
          var at = v.gross, part = function (bp) { return v.turnover * bp / 1e4; };
          var rows = [['Gross return', [[0, v.gross, 'b5', pct(v.gross, 1)]]]].concat([['Spread', c.spread], ['Commission and fees', c.commission], ['Market impact', c.impact], ['Delay', c.delay]].map(function (q) {
            var d = part(q[1]), b = [at - d, at, 'b3', '\u2212' + pct(d, 1)]; at -= d; return [q[0], [b]];
          }), [['Net return', [[0, r.net, r.net >= 0 ? 'b1' : 'b3', pct(r.net, 1)]]]]);
          return hbars({ stack: true, title: 'From gross to net', sub: 'What each cost takes out of a year.', rows: rows });
        })() + chart({ title: 'Net return as orders get larger', sub: 'Annual return after costs against order size, for three impact coefficients. The coefficient is the least certain input.', x: xs, log: true, xt: [0.0001, 0.001, 0.01, 0.1], fx: function (x) { return x < 0.01 ? num(x * 100, 2) + '%' : num(x * 100, 1) + '%'; },
          fy: function (y, p) { return pct(y, p ? 1 : 0); }, xl: 'Order size as a share of average daily volume (log scale)', xn: 'Order size', y0: Math.min(0, Math.max(-Math.abs(v.gross) * 1.5, at(0.2, v.k * 1.5))),
          series: [{ name: 'As entered (k = ' + v.k + ')', y: xs.map(function (x) { return at(x); }) }, { name: 'k halved', y: xs.map(function (x) { return at(x, v.k / 2); }) }, { name: 'k up by half', y: xs.map(function (x) { return at(x, v.k * 1.5); }) }],
          refs: [{ y: 0, name: 'Break-even' }], mark: v.participation >= 0.0001 && v.participation <= 0.2 ? [v.participation, r.net] : null }),
        rows: [['net_return', r.net], ['annual_cost', r.drag], ['cost_per_side_bp', c.total], ['impact_bp', c.impact], ['net_sharpe', r.netSharpe], ['break_even_turnover', r.breakEvenTurnover], ['break_even_participation', cap]]
      };
    }
  };

  /* Counts per bin. o.bins: [from, to, count]; o.marks: [value, name] each draw a line, with the names stacked above the bars. */
  function histogram(o) {
    var W = CW, H = W < 480 ? 230 : 260, L = 46, R = 12, N = (o.marks || []).length, T = N > 1 ? 9 + 15 * N : 24, B = 44, b = o.bins, a = b[0][0], z = b[b.length - 1][1], top = Math.max.apply(null, b.map(function (x) { return x[2]; })) || 1;
    function X(v) { return L + (v - a) / (z - a) * (W - L - R); }
    function Y(v) { return T + (1 - v / top) * (H - T - B); }
    var s = '';
    ticks(0, top, 4).forEach(function (v) { s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text x="' + (L - 8) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(o.fy ? o.fy(v) : num(v, 0)) + '</text>'; });
    b.forEach(function (x) { if (x[2]) s += '<rect class="' + (o.cls ? o.cls(x) : 'b1') + '" x="' + (X(x[0]) + .7).toFixed(1) + '" y="' + Y(x[2]).toFixed(1) + '" width="' + Math.max(.8, X(x[1]) - X(x[0]) - 1.4).toFixed(1) + '" height="' + (H - B - Y(x[2])).toFixed(1) + '"/>'; });
    ticks(a, z, W < 480 ? 4 : 6).forEach(function (v) { s += '<text x="' + X(v).toFixed(1) + '" y="' + (H - B + 17) + '" text-anchor="middle">' + esc(o.fx(v)) + '</text>'; });
    s += '<line class="axis" x1="' + L + '" x2="' + (W - R) + '" y1="' + (H - B) + '" y2="' + (H - B) + '"/><text x="' + (L + W - R) / 2 + '" y="' + (H - 4) + '" text-anchor="middle">' + esc(o.xl) + '</text>';
    (o.marks || []).forEach(function (m, i) {
      if (m[0] < a || m[0] > z) return;
      var x = X(m[0]), right = x > W * .6, y = T - 3 - 15 * (N - 1 - i);
      s += '<line class="ref" style="stroke:var(--tx);stroke-dasharray:' + (i ? '4 4' : 'none') + '" x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + (y - 10) + '" y2="' + (H - B) + '"/><text class="lb" x="' + (x + (right ? -6 : 6)).toFixed(1) + '" y="' + y + '" text-anchor="' + (right ? 'end' : 'start') + '">' + esc(m[1]) + '</text>';
    });
    return figure(o, '', W, H, s);
  }
  function binned(sorted, lo, hi, n) {
    var b = [], w = (hi - lo) / n || 1;
    for (var i = 0; i < n; i++) b.push([lo + i * w, lo + (i + 1) * w, 0]);
    sorted.forEach(function (v) { if (v >= lo - 1e-12 && v <= hi + 1e-12) b[Math.max(0, Math.min(n - 1, Math.floor((v - lo) / w)))][2]++; });
    return b;
  }

  /* ---- reading and validating a form ---- */
  function parse(el) {
    var raw = el.value.trim(), kind = el.getAttribute('data-kind') || 'num';
    if (kind === 'text') return raw;
    if (kind === 'table') return window.QSeries.parseTable(el.value, +el.getAttribute('data-lo') || 1);
    if (kind === 'list' || kind === 'matrix' || kind === 'assets') {
      if (!raw) { if (el.hasAttribute('data-optional')) return []; throw new RangeError('This box is empty.'); }
      if (kind === 'list') return raw.split(/[\s,;]+/).filter(Boolean).map(function (t, i) { return number(t.replace('%', ''), 'Value ' + (i + 1)); });
      return raw.split(/\r?\n/).filter(function (l) { return l.trim(); }).map(function (l, r) {
        if (kind === 'matrix') return l.trim().split(/[\s,;]+/).filter(Boolean).map(function (t) { return number(t, 'Row ' + (r + 1)); });
        var c = l.split(/[,;\t]/).map(function (t) { return t.trim(); });
        if (c.length !== 3) throw new RangeError('Row ' + (r + 1) + ' needs three values: name, weight, volatility.');
        return [c[0] || 'Asset ' + (r + 1), number(c[1].replace('%', ''), 'Weight in row ' + (r + 1)), number(c[2].replace('%', ''), 'Volatility in row ' + (r + 1))];
      });
    }
    var v = number(raw, 'This field');
    var lo = el.getAttribute('data-lo'), hi = el.getAttribute('data-hi');
    if (kind === 'int' && Math.floor(v) !== v) throw new RangeError('Enter a whole number.');
    if (lo !== null && v < +lo) throw new RangeError('Enter ' + lo + ' or more.');
    if (hi !== null && v > +hi) throw new RangeError('Enter ' + hi + ' or less.');
    return kind === 'pct' ? v / 100 : v;
  }
  function number(t, name) {
    var v = Number(t);
    if (t === '' || !isFinite(v)) throw new RangeError(name + (t === '' ? ' is empty.' : ' is not a number: "' + t.slice(0, 20) + '".'));
    return v;
  }

  /* A box that takes data can also be filled from a file. It is read here and goes nowhere else. */
  function opener(el, done) {
    var b = document.createElement('button'), f = document.createElement('input');
    f.type = 'file'; f.accept = '.csv,.txt,.tsv,text/csv,text/plain'; f.hidden = true; f.setAttribute('aria-label', 'Choose a CSV file'); f.tabIndex = -1;
    b.type = 'button'; b.className = 'q-btn alt q-open'; b.textContent = 'Open a CSV file';
    b.addEventListener('click', function () { f.click(); });
    f.addEventListener('change', function () {
      var file = f.files[0], slot = document.getElementById(el.id + '-err');
      if (!file) return;
      if (file.size > 5e6) { slot.textContent = 'That file is larger than 5 MB.'; f.value = ''; return; }
      file.text().then(function (t) {
        f.value = '';
        if (t.indexOf('\u0000') > -1 || /^PK/.test(t)) { slot.textContent = 'This is not a text file. Save the sheet as CSV first.'; return; }
        el.value = t.replace(/^\ufeff/, '').trim(); done();
      });
    });
    el.parentNode.insertBefore(b, document.getElementById(el.id + '-h')); el.parentNode.insertBefore(f, b);
  }
  function download(name, type, body) {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([body], { type: type })); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function readLink(form) {
    var link = location.hash.slice(1);
    if (link.indexOf('=') < 0) return;
    new URLSearchParams(link).forEach(function (v, k) { var f = form.elements[k]; if (f && f.name) f.value = v; });
    history.replaceState(null, '', location.pathname + location.search);
  }
  function shareLink(form, fields, b) {
    var p = new URLSearchParams(), held = 0;
    fields.forEach(function (f) {
      if (!f.hasAttribute('data-private')) p.set(f.name, f.value);
      else if (f.value.trim() !== (f.defaultValue || '').trim()) held++;
    });
    var url = (document.querySelector('link[rel=canonical]') || {}).href || location.origin + location.pathname, old = b.getAttribute('data-label') || b.textContent;
    if (!/^(localhost|127\.)/.test(location.hostname)) url = url.split('#')[0]; else url = location.origin + location.pathname;
    url += '#' + p.toString(); b.setAttribute('data-label', old); b.setAttribute('data-url', url);
    function say(t) { b.textContent = t; setTimeout(function () { b.textContent = old; }, 3200); }
    navigator.clipboard.writeText(url).then(function () { say(held ? 'Copied, without your own balances and data' : 'Link copied'); }, function () { window.prompt('Copy this link', url); });
    if (window.QMSite) window.QMSite.track('share_click', { page: location.pathname });
  }

  function start(form) {
    var name = form.getAttribute('data-tool'), out = document.getElementById(form.getAttribute('data-out'));
    var fields = Array.prototype.slice.call(form.querySelectorAll('[name]')), formErr = out.querySelector('.q-err'), last = null, touched = false;
    var tiles = out.querySelector('.q-tiles');
    /* On narrow screens the answer follows the reader while the inputs are in view. */
    var dock = document.createElement('button'), seen = { form: false, tiles: false };
    dock.type = 'button'; dock.className = 'q-dock'; dock.setAttribute('aria-hidden', 'true'); dock.tabIndex = -1;
    document.body.appendChild(dock);
    dock.addEventListener('click', function () { out.scrollIntoView({ block: 'start' }); });
    if (window.IntersectionObserver) {
      var io = new IntersectionObserver(function (es) {
        es.forEach(function (e) { seen[e.target === form ? 'form' : 'tiles'] = e.isIntersecting; });
        dock.classList.toggle('on', seen.form && !seen.tiles);
      }, { rootMargin: '-70px 0px -60px 0px' });
      io.observe(form); io.observe(tiles);
    }
    readLink(form);
    fields.forEach(function (el) { if (el.hasAttribute('data-file')) opener(el, function () { touched = touched || true; run(); }); });

    function run() {
      var v = {}, bad = false;
      fields.forEach(function (el) {
        var slot = document.getElementById(el.id + '-err');
        try { v[el.name] = parse(el); el.removeAttribute('aria-invalid'); slot.textContent = ''; }
        catch (e) { if (!(e instanceof RangeError)) throw e; bad = true; el.setAttribute('aria-invalid', 'true'); slot.textContent = e.message; }
      });
      CW = Math.max(290, Math.min(760, out.clientWidth - parseFloat(getComputedStyle(out).paddingLeft) * 2));
      if (!bad) {
        try { last = TOOLS[name](v); } catch (e) { if (!(e instanceof RangeError)) throw e; bad = true; formErr.textContent = e.message; }
      } else formErr.textContent = 'Fix the marked inputs to see a result.';
      out.setAttribute('data-state', bad ? 'invalid' : 'ok');
      if (bad) { last = null; dock.innerHTML = '<span>Check the inputs</span>'; return; }
      formErr.textContent = '';
      tiles.classList.toggle('two', last.tiles.length === 3);
      tiles.innerHTML = last.tiles.map(function (t, i) {
        return '<div class="q-tile"><div class="k">' + esc(t[0]) + '</div><div class="v">' + esc(t[1]) + '</div><div class="s">' + esc(t[2] || '') + '</div>' + (!i && last.gauge ? gauge(last.gauge) : '') + '</div>';
      }).join('');
      dock.innerHTML = '<span>' + esc(last.tiles[0][0]) + '</span><b>' + esc(last.tiles[0][1]) + '</b>';
      out.querySelector('.q-read').textContent = last.read;
      out.querySelector('.q-steps').textContent = last.steps.join('\n');
      var x = out.querySelector('.q-extra');
      x.innerHTML = last.extra;
      if (window.QMSite) { window.QMSite.figures(x); x.querySelectorAll('svg[data-points]').forEach(function (s) { window.QMSite.readout(s, JSON.parse(s.getAttribute('data-points'))); }); }
      if (touched === true) { touched = 'sent'; if (window.QMSite) window.QMSite.track('calculator_used', { tool: name }); }
    }
    form.addEventListener('input', function () { if (!touched) touched = true; run(); });
    form.addEventListener('submit', function (e) { e.preventDefault(); run(); });
    form.addEventListener('reset', function () { setTimeout(run, 0); });
    out.querySelector('[data-act="csv"]').addEventListener('click', function () {
      if (!last) return;
      var q = function (s) { return '"' + String(s).replace(/"/g, '""') + '"'; };
      var lines = ['section,name,value'].concat(fields.map(function (f) { return ['input', q(f.name), q(f.value)].join(','); }), last.rows.map(function (r) { return ['result', q(r[0]), r[1] === null ? '' : r[1]].join(','); }));
      if (last.csv) lines = lines.concat('', last.csv);
      download('quantmedia-' + name + '.csv', 'text/csv', lines.join('\n') + '\n');
    });
    out.querySelector('[data-act="link"]').addEventListener('click', function (e) {
      shareLink(form, fields, e.target);
    });
    run();
    form.classList.toggle('stick', form.offsetHeight < window.innerHeight - 90);      // only if all of it stays in view
    var wide = out.clientWidth, timer;
    window.addEventListener('resize', function () {
      clearTimeout(timer);
      timer = setTimeout(function () { if (Math.abs(out.clientWidth - wide) > 24) { wide = out.clientWidth; run(); } }, 160);
    });
  }
  window.QMTools = TOOLS;
  window.QMKit = { esc: esc, num: num, pct: pct, money: money, ticks: ticks, chart: chart, figure: figure, density: density, hbars: hbars, histogram: histogram, binned: binned, range: range, table: table, parse: parse,
    opener: opener, download: download, readLink: readLink, shareLink: shareLink, gauge: gauge, width: function (w) { if (w) CW = Math.max(290, Math.min(760, w)); return CW; } };
  document.addEventListener('DOMContentLoaded', function () { document.querySelectorAll('form[data-tool]').forEach(start); });
  window.QMChart = { density: density, gauge: gauge, width: function (w) { CW = Math.max(290, Math.min(760, w)); } };
})();

/* QuantMedia calculator maths. No DOM, no dependencies: the pages and
   scripts/test_tools.js run this same file. Every function returns finite
   numbers or throws RangeError with a message fit to show the reader. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.QMath = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var GAMMA = 0.5772156649015329;                 // Euler-Mascheroni

  function need(ok, msg) { if (!ok) throw new RangeError(msg); }
  function finite(v, name) { need(typeof v === 'number' && isFinite(v), name + ' must be a finite number.'); return v; }
  function sum(a) { return a.reduce(function (s, v) { return s + v; }, 0); }
  function mean(a) { return sum(a) / a.length; }
  function sd(a) {                                // sample standard deviation
    var m = mean(a);
    return Math.sqrt(sum(a.map(function (v) { return (v - m) * (v - m); })) / (a.length - 1));
  }

  /* Standard normal CDF: Hart's rational approximation (West 2005), ~1e-15. */
  function normCdf(x) {
    var a = Math.abs(x), c = 0, b, e;
    if (a <= 37) {
      e = Math.exp(-a * a / 2);
      if (a < 7.07106781186547) {
        b = 3.52624965998911e-2 * a + 0.700383064443688;
        b = b * a + 6.37396220353165; b = b * a + 33.912866078383;
        b = b * a + 112.079291497871; b = b * a + 221.213596169931;
        b = b * a + 220.206867912376;
        c = e * b;
        b = 8.83883476483184e-2 * a + 1.75566716318264;
        b = b * a + 16.064177579207; b = b * a + 86.7807322029461;
        b = b * a + 296.564248779674; b = b * a + 637.333633378831;
        b = b * a + 793.826512519948; b = b * a + 440.413735824752;
        c /= b;
      } else {
        b = a + 0.65; b = a + 4 / b; b = a + 3 / b; b = a + 2 / b; b = a + 1 / b;
        c = e / b / 2.506628274631;
      }
    }
    return x > 0 ? 1 - c : c;
  }
  function normPdf(x) { return Math.exp(-x * x / 2) / Math.sqrt(2 * Math.PI); }

  /* Inverse CDF: Acklam's approximation, then two Newton-Halley steps. */
  function normInv(p) {
    need(p > 0 && p < 1, 'Probability must be strictly between 0 and 1.');
    var a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239],
        b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572],
        c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783],
        d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416], q, r, x;
    if (p > 0.5) return -normInv(1 - p);
    if (p < 0.02425) {
      q = Math.sqrt(-2 * Math.log(p));
      x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    } else {
      q = p - 0.5; r = q * q;
      x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
    }
    for (var i = 0; i < 2; i++) {
      var u = (normCdf(x) - p) / normPdf(x);
      x -= u / (1 + x * u / 2);
    }
    return x;
  }

  /* ---- showing probabilities. One formatter for the whole site: a chance that is
     not zero is never printed as 0%, and one that is not certain never as 100%. ---- */
  function prob(p) {
    need(p >= 0 && p <= 1, 'A probability must be between 0 and 1.');
    if (p === 0) return '0%';
    if (p === 1) return '100%';
    var y = 100 * p, near = 100 * (1 - p), small = Math.min(y, near);
    if (small < 1e-6) return y < 50 ? '<0.000001%' : '>99.999999%';
    if (small >= 1) return y.toFixed(1) + '%';
    var d = 1 - Math.floor(Math.log10(small)), s = y.toFixed(d);          // two figures of the small side
    if (+s === 100) s = y.toFixed(d + 1);
    return s.replace(/0+$/, '').replace(/\.$/, '') + '%';
  }
  /* Nothing seen in n independent tries: the one-sided upper limit for its chance. */
  function zeroBound(n, conf) {
    need(n >= 1, 'At least one try is needed.');
    return 1 - Math.pow(1 - (conf || 0.95), 1 / n);
  }

  /* ---- Sharpe ratio inference. All Sharpe ratios PER OBSERVATION. ---- */
  function sharpeVariance(sr, skew, kurt) {
    [[sr, 'Sharpe ratio'], [skew, 'Skewness'], [kurt, 'Kurtosis']].forEach(function (x) { finite(x[0], x[1]); });
    need(kurt >= 1 + skew * skew - 1e-12,
      'No distribution has this pair: kurtosis must be at least 1 + skewness² = ' + (1 + skew * skew).toFixed(2) + '. Enter ordinary kurtosis (normal = 3), not excess.');
    var v = 1 - skew * sr + (kurt - 1) / 4 * sr * sr;
    need(isFinite(v) && v > 0, 'These inputs do not give a finite, positive variance.');
    return v;
  }
  function checkN(n) {
    need(isFinite(n) && Math.floor(n) === n && n >= 2, 'Observations must be a whole number of at least 2.');
  }
  function psr(sr, bench, n, skew, kurt) {
    checkN(n); finite(bench, 'Benchmark');
    var v = sharpeVariance(sr, skew, kurt), z = (sr - bench) * Math.sqrt(n - 1) / Math.sqrt(v);
    return { variance: v, denominator: Math.sqrt(v), z: z, psr: normCdf(z) };
  }
  /* Expected best Sharpe of N independent no-skill trials (Bailey & Lopez de Prado 2014). */
  function expectedMaxSharpe(trials, sdTrials) {
    need(isFinite(trials) && Math.floor(trials) === trials && trials >= 1, 'Trials must be a whole number of at least 1.');
    need(isFinite(sdTrials) && sdTrials >= 0, 'Dispersion across trials cannot be negative.');
    if (trials === 1) return 0;
    return sdTrials * ((1 - GAMMA) * normInv(1 - 1 / trials) + GAMMA * normInv(1 - 1 / (trials * Math.E)));
  }
  function dsr(sr, n, skew, kurt, trials, sdTrials) {
    var b = expectedMaxSharpe(trials, sdTrials), r = psr(sr, b, n, skew, kurt);
    return { benchmark: b, denominator: r.denominator, z: r.z, dsr: r.psr, psrZero: psr(sr, 0, n, skew, kurt).psr };
  }
  function sharpeInterval(sr, n, skew, kurt, conf) {
    checkN(n); need(conf > 0 && conf < 1, 'Confidence must be between 0% and 100%.');
    var se = Math.sqrt(sharpeVariance(sr, skew, kurt) / (n - 1)), z = normInv((1 + conf) / 2);
    return { se: se, z: z, low: sr - z * se, high: sr + z * se };
  }
  /* Observations needed for PSR(bench) to reach conf, one-sided. */
  function minTrackRecord(sr, bench, skew, kurt, conf) {
    need(conf > 0.5 && conf < 1, 'Confidence must be above 50% and below 100%.');
    var v = sharpeVariance(sr, skew, kurt);
    if (!(sr > bench)) return Infinity;            // more data cannot help
    return 1 + v * Math.pow(normInv(conf) / (sr - bench), 2);
  }
  /* Lo (2002) scaling from one period to q periods when returns are AR(1). */
  function annualisationFactor(q, rho) {
    need(q >= 1 && Math.floor(q) === q, 'Periods per year must be a whole number of at least 1.');
    need(rho > -1 && rho < 1, 'Autocorrelation must be strictly between -1 and 1.');
    var s = 0, pow = 1;
    for (var k = 1; k < q; k++) { pow *= rho; s += (q - k) * pow; }
    return q / Math.sqrt(q + 2 * s);
  }

  /* ---- Portfolio risk ---- */
  function checkCorrelation(C) {
    var n = C.length;
    C.forEach(function (row, i) {
      need(row.length === n, 'The correlation matrix needs ' + n + ' columns in every row; row ' + (i + 1) + ' has ' + row.length + '.');
      row.forEach(function (v, j) {
        need(isFinite(v) && v >= -1 && v <= 1, 'Correlation at row ' + (i + 1) + ', column ' + (j + 1) + ' is not between -1 and 1.');
        need(i !== j || Math.abs(v - 1) < 1e-9, 'The diagonal of the correlation matrix must be 1 (row ' + (i + 1) + ').');
        need(Math.abs(v - C[j][i]) < 1e-9, 'The correlation matrix is not symmetric at rows ' + (i + 1) + ' and ' + (j + 1) + '.');
      });
    });
    var L = C.map(function () { return new Array(n).fill(0); });      // Cholesky
    for (var i = 0; i < n; i++) for (var j = 0; j <= i; j++) {
      var s = C[i][j];
      for (var k = 0; k < j; k++) s -= L[i][k] * L[j][k];
      if (i === j) {
        need(s > -1e-9, 'These correlations cannot all hold at once: the matrix is not positive semi-definite. Check asset ' + (i + 1) + '.');
        L[i][i] = Math.sqrt(Math.max(s, 0));
      } else L[i][j] = L[j][j] > 1e-9 ? s / L[j][j] : 0;
    }
  }
  function portfolioRisk(weights, vols, C) {
    var n = weights.length;
    need(n >= 1 && vols.length === n && C.length === n, 'Weights, volatilities and correlations must cover the same assets.');
    weights.forEach(function (w, i) { finite(w, 'Weight ' + (i + 1)); });
    vols.forEach(function (v, i) { need(isFinite(v) && v >= 0, 'Volatility ' + (i + 1) + ' cannot be negative.'); });
    checkCorrelation(C);
    var cov = C.map(function (r, i) { return r.map(function (c, j) { return c * vols[i] * vols[j]; }); });
    var m = cov.map(function (r) { return sum(r.map(function (c, j) { return c * weights[j]; })); });
    var variance = sum(m.map(function (v, i) { return v * weights[i]; }));
    var vol = Math.sqrt(Math.max(variance, 0));
    var standalone = sum(weights.map(function (w, i) { return Math.abs(w) * vols[i]; }));
    var contrib = weights.map(function (w, i) { return vol > 0 ? w * m[i] / vol : 0; });
    var share = contrib.map(function (c) { return vol > 0 ? c / vol : 0; });
    var gross = sum(weights.map(Math.abs));
    var hhi = sum(weights.map(function (w) { return gross > 0 ? Math.pow(w / gross, 2) : 0; }));
    return {
      vol: vol, standalone: standalone, diversificationRatio: vol > 0 ? standalone / vol : NaN,
      contribution: contrib, share: share, effectiveAssets: hhi > 0 ? 1 / hhi : 0, gross: gross, net: sum(weights)
    };
  }
  function inverseVolWeights(vols) {
    need(vols.every(function (v) { return v > 0; }), 'Inverse-volatility weights need every volatility above zero.');
    var inv = vols.map(function (v) { return 1 / v; }), t = sum(inv);
    return inv.map(function (v) { return v / t; });
  }
  /* Long-only equal risk contribution, cyclical coordinate descent. */
  function equalRiskWeights(vols, C) {
    var n = vols.length, x = inverseVolWeights(vols);
    for (var it = 0; it < 5000; it++) {
      var worst = 0;
      for (var i = 0; i < n; i++) {
        var a = vols[i] * vols[i], b = 0;
        for (var j = 0; j < n; j++) if (j !== i) b += C[i][j] * vols[i] * vols[j] * x[j];
        var nx = (-b + Math.sqrt(b * b + 4 * a / n)) / (2 * a);
        worst = Math.max(worst, Math.abs(nx - x[i]) / nx);
        x[i] = nx;
      }
      if (worst < 1e-12) break;
    }
    var t = sum(x);
    return x.map(function (v) { return v / t; });
  }
  /* Normal-theory loss at `conf` over `days`, as a positive share of value. */
  function normalLoss(annualVol, days, conf) {
    need(days > 0, 'Horizon must be positive.');
    need(conf > 0.5 && conf < 1, 'Confidence must be above 50% and below 100%.');
    var s = annualVol * Math.sqrt(days / 252), z = normInv(conf);
    return { var: z * s, es: s * normPdf(z) / (1 - conf) };
  }

  /* ---- Position sizing ---- */
  function positionSize(o) {
    need(o.equity > 0, 'Account value must be above zero.');
    need(o.riskPct > 0 && o.riskPct < 1, 'Risk per trade must be between 0% and 100%.');
    need(o.entry > 0 && o.stop > 0, 'Entry and stop must be above zero.');
    need(o.entry !== o.stop, 'Entry and stop cannot be the same price.');
    need(o.cost >= 0, 'Costs cannot be negative.');
    need(o.lot > 0, 'Smallest tradable unit must be above zero.');
    var long = o.stop < o.entry, perUnit = Math.abs(o.entry - o.stop) + o.cost;
    var raw = o.equity * o.riskPct / perUnit, units = Math.floor(raw / o.lot + 1e-9) * o.lot;
    var r = { long: long, riskPerUnit: perUnit, rawUnits: raw, units: units, notional: units * o.entry,
      exposure: units * o.entry / o.equity, loss: units * perUnit, budget: o.equity * o.riskPct };
    if (o.target != null) {
      need(o.target > 0 && (long ? o.target > o.entry : o.target < o.entry),
        long ? 'For a long position the target must be above the entry.' : 'For a short position the target must be below the entry.');
      var win = Math.abs(o.target - o.entry) - o.cost;
      need(win > 0, 'Costs are larger than the distance to the target, so the trade cannot make money.');
      r.gain = units * win; r.rewardRisk = win / perUnit; r.breakEvenWinRate = perUnit / (perUnit + win);
    }
    if (o.gap != null) {
      need(o.gap >= 0 && o.gap < 1, 'Gap must be between 0% and 100%.');
      var px = long ? o.stop * (1 - o.gap) : o.stop * (1 + o.gap);
      r.gapLoss = units * (Math.abs(o.entry - px) + o.cost);
    }
    return r;
  }
  function kelly(winRate, rewardRisk) {
    need(winRate >= 0 && winRate <= 1, 'Win rate must be between 0% and 100%.');
    need(rewardRisk > 0, 'Reward-to-risk must be above zero.');
    return winRate - (1 - winRate) / rewardRisk;
  }
  /* Chance of at least one run of k losses in n independent trades. Exact. */
  function losingStreak(lossRate, k, n) {
    need(lossRate >= 0 && lossRate <= 1 && k >= 1 && n >= 1, 'Streak inputs are out of range.');
    if (k > n) return 0;
    var state = new Array(k).fill(0), hit = 0;
    state[0] = 1;
    for (var t = 0; t < n; t++) {
      var next = new Array(k).fill(0), alive = sum(state);
      next[0] = alive * (1 - lossRate);
      for (var j = 0; j < k - 1; j++) next[j + 1] = state[j] * lossRate;
      hit += state[k - 1] * lossRate;
      state = next;
    }
    return hit;
  }

  /* ---- Drawdown ---- */
  function recoveryGain(dd) {
    need(dd >= 0 && dd < 1, 'Drawdown must be at least 0% and below 100%.');
    return 1 / (1 - dd) - 1;
  }
  function recoveryPeriods(dd, r) {
    recoveryGain(dd); finite(r, 'Return per period');
    if (dd === 0) return 0;
    return r > 0 ? -Math.log(1 - dd) / Math.log(1 + r) : Infinity;
  }
  function equityFromReturns(returns) {
    var e = [1];
    returns.forEach(function (r, i) {
      need(isFinite(r) && r > -1, 'Return ' + (i + 1) + ' is -100% or worse; an equity curve cannot continue from zero.');
      e.push(e[e.length - 1] * (1 + r));
    });
    return e;
  }
  function drawdowns(equity) {
    need(equity.length >= 2, 'Enter at least two equity values, or one return.');
    equity.forEach(function (v, i) { need(isFinite(v) && v > 0, 'Equity value ' + (i + 1) + ' must be above zero.'); });
    var peak = equity[0], peakAt = 0, under = [], best = { depth: 0, peak: 0, trough: 0, recovery: 0 }, longest = 0, run = 0, candidatePeak = 0;
    equity.forEach(function (v, i) {
      if (v >= peak) { peak = v; peakAt = i; run = 0; } else { run++; longest = Math.max(longest, run); }
      var dd = 1 - v / peak;
      under.push(dd);
      if (dd > best.depth) { best = { depth: dd, peak: peakAt, trough: i, recovery: null }; candidatePeak = peak; }
    });
    if (best.depth > 0) {
      for (var i = best.trough + 1; i < equity.length; i++) if (equity[i] >= candidatePeak) { best.recovery = i; break; }
    }
    var n = equity.length - 1, last = equity[n];
    return {
      underwater: under, maxDrawdown: best.depth, peak: best.peak, trough: best.trough, recovery: best.recovery,
      longest: longest, current: under[n], periodsUnder: under.filter(function (x) { return x > 0; }).length,
      ulcer: Math.sqrt(sum(under.map(function (x) { return x * x; })) / under.length),
      totalReturn: last / equity[0] - 1, perPeriod: Math.pow(last / equity[0], 1 / n) - 1
    };
  }

  /* ---- Transaction costs. Rates in basis points per side. ---- */
  function costPerSide(o) {
    ['halfSpread', 'commission', 'participation', 'dailyVol', 'impact', 'delay'].forEach(function (k) {
      need(isFinite(o[k]) && o[k] >= 0, 'Cost inputs must be zero or above.');
    });
    var impact = o.impact * o.dailyVol * Math.sqrt(o.participation) * 1e4;
    var delay = o.dailyVol * Math.sqrt(o.delay / 23400) * 1e4;
    return { spread: o.halfSpread, commission: o.commission, impact: impact, delay: delay,
      total: o.halfSpread + o.commission + impact + delay };
  }
  /* turnover: total value traded per year / portfolio value, buys AND sells. */
  function netOfCosts(o) {
    finite(o.grossReturn, 'Gross return');
    need(o.vol > 0, 'Volatility must be above zero.');
    need(isFinite(o.turnover) && o.turnover >= 0, 'Turnover must be zero or above.');
    var c = costPerSide(o), drag = o.turnover * c.total / 1e4, net = o.grossReturn - drag;
    var fixed = c.spread + c.commission + c.delay, room = o.turnover > 0 ? o.grossReturn / o.turnover * 1e4 : Infinity;
    var cap = null;                                // participation where net return is zero
    if (o.impact * o.dailyVol > 0 && isFinite(room)) {
      cap = room > fixed ? Math.pow((room - fixed) / (o.impact * o.dailyVol * 1e4), 2) : 0;
    }
    return { cost: c, drag: drag, net: net, grossSharpe: o.grossReturn / o.vol, netSharpe: net / o.vol,
      breakEvenCost: room, breakEvenTurnover: c.total > 0 ? Math.max(0, o.grossReturn) / (c.total / 1e4) : Infinity,
      breakEvenParticipation: cap };
  }

  return { prob: prob, zeroBound: zeroBound, normCdf: normCdf, normPdf: normPdf, normInv: normInv, mean: mean, sd: sd, sum: sum,
    sharpeVariance: sharpeVariance, psr: psr, expectedMaxSharpe: expectedMaxSharpe, dsr: dsr,
    sharpeInterval: sharpeInterval, minTrackRecord: minTrackRecord, annualisationFactor: annualisationFactor,
    checkCorrelation: checkCorrelation, portfolioRisk: portfolioRisk, inverseVolWeights: inverseVolWeights,
    equalRiskWeights: equalRiskWeights, normalLoss: normalLoss, positionSize: positionSize, kelly: kelly,
    losingStreak: losingStreak, recoveryGain: recoveryGain, recoveryPeriods: recoveryPeriods,
    equityFromReturns: equityFromReturns, drawdowns: drawdowns, costPerSide: costPerSide, netOfCosts: netOfCosts };
});

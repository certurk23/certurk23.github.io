/* QuantMedia shared behaviour. Every page works without it: navigation links,
   tables and charts are all in the HTML. This adds menus, theme, sorting,
   filtering, chart read-outs and a staleness notice. */
(function () {
  'use strict';
  var d = document, root = d.documentElement;
  function $(s, c) { return (c || d).querySelector(s); }
  function $$(s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); }

  /* Usage events, only if analytics is on the page. What happened, never what was
     typed: no input values, file contents, search words or link fragments. */
  function track(name, params) {
    if (typeof window.gtag === 'function') window.gtag('event', name, params || {});
  }

  /* ---- theme ---- */
  var themeBtn = $('#qTheme'), bar = $('meta[name="theme-color"]');
  function tint() { if (bar) bar.content = root.getAttribute('data-theme') === 'light' ? '#f7f9f8' : '#0b0e0d'; }
  tint();
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    tint();
    try { localStorage.setItem('qm-theme', next); } catch (e) { /* private mode */ }
  });

  /* ---- menus ---- */
  var burger = $('#hamburger'), mob = $('#mobileNav');
  function setMobile(open) {
    mob.classList.toggle('open', open);
    burger.setAttribute('aria-expanded', String(open));
    d.body.style.overflow = open ? 'hidden' : '';
  }
  if (burger && mob) {
    burger.addEventListener('click', function () { setMobile(!mob.classList.contains('open')); });
    $$('a', mob).forEach(function (a) { a.addEventListener('click', function () { setMobile(false); }); });
    window.addEventListener('resize', function () {
      if (window.innerWidth > 980 && mob.classList.contains('open')) setMobile(false);
    });
  }
  var drops = $$('.q-dd > button');
  function closeDrops(except) {
    drops.forEach(function (b) { if (b !== except) b.setAttribute('aria-expanded', 'false'); });
  }
  drops.forEach(function (b) {
    b.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = b.getAttribute('aria-expanded') !== 'true';
      closeDrops(b);
      b.setAttribute('aria-expanded', String(open));
    });
  });
  d.addEventListener('click', function (e) {
    if (!e.target.closest || !e.target.closest('.q-dd')) closeDrops();
  });
  d.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var open = $('.q-dd > button[aria-expanded="true"]');
    closeDrops();
    if (open) open.focus();
    if (mob && mob.classList.contains('open')) { setMobile(false); burger.focus(); }
  });

  /* ---- sortable tables ---- */
  $$('table[data-sortable]').forEach(function (t) {
    var body = t.tBodies[0];
    $$('thead th', t).forEach(function (th, col) {
      var btn = $('.q-sort', th);
      if (!btn) return;
      btn.addEventListener('click', function () {
        var dir = th.getAttribute('aria-sort') === 'descending' ? 1 : -1;
        $$('thead th', t).forEach(function (o) { o.removeAttribute('aria-sort'); });
        th.setAttribute('aria-sort', dir === 1 ? 'ascending' : 'descending');
        var key = function (r) {
          var c = r.cells[col], v = c.getAttribute('data-v');
          if (v === null) v = c.textContent.trim();
          var n = parseFloat(v);
          return isNaN(n) ? v.toLowerCase() : n;
        };
        Array.prototype.slice.call(body.rows).sort(function (a, b) {
          var x = key(a), y = key(b);
          if (typeof x !== typeof y) return typeof x === 'number' ? -1 : 1;
          return (x < y ? -1 : x > y ? 1 : 0) * dir;
        }).forEach(function (r) { body.appendChild(r); });
      });
    });
  });

  /* ---- filterable tables: controls carry data-filter="<row data attribute>" ---- */
  $$('[data-filters]').forEach(function (bar) {
    var table = d.getElementById(bar.getAttribute('data-filters')), used = false;
    if (!table) return;
    var rows = Array.prototype.slice.call(table.tBodies[0].rows);
    var count = $('[data-count]', bar.parentNode), fbtn = $('.q-fbtn', bar);
    if (fbtn) fbtn.addEventListener('click', function () {
      var open = bar.classList.toggle('open');
      fbtn.setAttribute('aria-expanded', String(open));
      fbtn.textContent = fbtn.textContent.replace(/^(Hide filters|Filter the list)/, open ? 'Hide filters' : 'Filter the list');
      if (open) $('input,select', bar).focus({ preventScroll: true });
    });
    function apply() {
      var shown = 0;
      rows.forEach(function (r) {
        var ok = $$('[data-filter]', bar).every(function (c) {
          var k = c.getAttribute('data-filter'), v = c.type === 'checkbox' ? (c.checked ? '1' : '') : c.value.trim();
          if (!v) return true;
          var have = r.getAttribute('data-' + k) || '';
          if (c.type === 'search') return have.toLowerCase().indexOf(v.toLowerCase()) !== -1;
          if (c.hasAttribute('data-min')) return parseFloat(have) >= parseFloat(v);
          return have === v;
        });
        r.hidden = !ok;
        shown += ok ? 1 : 0;
      });
      if (fbtn) {
        var on = $$('[data-filter]', bar).filter(function (c) { return c.type === 'checkbox' ? c.checked : c.value.trim(); }).length;
        fbtn.textContent = (bar.classList.contains('open') ? 'Hide filters' : 'Filter the list') + (on ? ' (' + on + ' on)' : '');
      }
      if (count) count.textContent = shown === rows.length
        ? 'Showing all ' + rows.length + ' rows.' : 'Showing ' + shown + ' of ' + rows.length + ' rows.';
      if (!used) { used = true; track('signal_filter_used', { page: location.pathname }); }
    }
    $$('[data-filter]', bar).forEach(function (c) { c.addEventListener('input', apply); });
  });

  /* ---- chart read-out: nearest point, mouse, touch or keyboard ---- */
  $$('.q-fig svg[data-points],.q-now svg[data-points]').forEach(function (svg) { readout(svg, JSON.parse(svg.getAttribute('data-points'))); });
  function readout(svg, pts) {
    var fig = svg.closest('.q-fig,.q-now'), tip = $('.q-tip', fig), line = $('.cross', svg), i = pts.length - 1;
    if (!tip) { tip = d.createElement('div'); tip.className = 'q-tip'; fig.appendChild(tip); }
    if (!svg.hasAttribute('tabindex')) svg.setAttribute('tabindex', '0');
    function show(k) {
      i = Math.max(0, Math.min(pts.length - 1, k));
      var p = pts[i], box = svg.getBoundingClientRect(), f = fig.getBoundingClientRect();
      var s = box.width / svg.viewBox.baseVal.width;
      tip.textContent = p[2];
      tip.style.display = 'block';
      var left = box.left - f.left + p[0] * s + 12;
      if (left + tip.offsetWidth > f.width - 6) left = box.left - f.left + p[0] * s - tip.offsetWidth - 12;
      tip.style.left = Math.max(4, left) + 'px';
      tip.style.top = Math.max(4, box.top - f.top + p[1] * s - 40) + 'px';
      if (line) { line.setAttribute('x1', p[0]); line.setAttribute('x2', p[0]); line.style.visibility = 'visible'; }
    }
    function hide() { tip.style.display = 'none'; if (line) line.style.visibility = 'hidden'; }
    svg.style.touchAction = 'pan-y';                       // a sideways finger reads the chart, an upright one scrolls
    ['pointerdown', 'pointermove'].forEach(function (ev) { svg.addEventListener(ev, function (e) {
      var box = svg.getBoundingClientRect(), x = (e.clientX - box.left) * svg.viewBox.baseVal.width / box.width;
      var best = 0, gap = Infinity;
      pts.forEach(function (p, k) { var g = Math.abs(p[0] - x); if (g < gap) { gap = g; best = k; } });
      show(best);
    }); });
    svg.addEventListener('pointerleave', hide);
    svg.addEventListener('blur', hide);
    svg.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { show(i - 1); e.preventDefault(); }
      if (e.key === 'ArrowRight') { show(i + 1); e.preventDefault(); }
    });
  }

  /* ---- contents list: open beside the text where there is room, and follow it ---- */
  var toc = $('.q-toc');
  if (toc) {
    if (window.matchMedia('(min-width:1100px)').matches) toc.open = true;
    var links = $$('a', toc), heads = links.map(function (a) { return d.getElementById(decodeURIComponent(a.hash.slice(1))); });
    var due = false, follow = function () {
      due = false;
      var k = -1;
      heads.forEach(function (h, i) { if (h && h.getBoundingClientRect().top < window.innerHeight * 0.3) k = i; });
      links.forEach(function (a, i) { if (i === k) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    };
    window.addEventListener('scroll', function () { if (!due) { due = true; requestAnimationFrame(follow); } }, { passive: true });
    links.forEach(function (a) { a.addEventListener('click', function () { if (window.innerWidth < 1100) toc.open = false; }); });
  }

  /* ---- signals on narrow screens: one group of columns at a time, first rows first ---- */
  $$('.q-views').forEach(function (g) {
    var t = $('table[data-view]', g.parentNode), bs = $$('button', g);
    bs.forEach(function (b, i) {
      b.addEventListener('click', function () {
        t.setAttribute('data-view', i);
        bs.forEach(function (o) { o.setAttribute('aria-pressed', String(o === b)); });
      });
    });
    var n = t.tBodies[0].rows.length, box = t.closest('.q-scroll');
    if (n <= 18) t.classList.remove('cap');
    else {
      var more = d.createElement('button');
      more.type = 'button'; more.className = 'q-btn alt q-more'; more.textContent = 'Show all ' + n + ' stocks';
      box.parentNode.insertBefore(more, box.nextSibling);
      var uncap = function () { t.classList.remove('cap'); more.remove(); };
      more.addEventListener('click', uncap);
      $$('[data-filter]', g.parentNode).forEach(function (c) { c.addEventListener('input', uncap); });
    }
  });

  /* ---- research library: show one topic ---- */
  var find = $('#libFind');
  if (find) {
    var note = $('.q-status', find), btns = $$('[data-topic]', find);
    btns.forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-topic'), total = 0;
        btns.forEach(function (o) { o.setAttribute('aria-pressed', String(o === b)); });
        $$('section[data-kind]').forEach(function (s) {
          var n = 0;
          $$('li[data-topics]', s).forEach(function (li) {
            var ok = !k || (' ' + li.getAttribute('data-topics') + ' ').indexOf(' ' + k + ' ') > -1;
            li.hidden = !ok; n += ok ? 1 : 0;
          });
          s.hidden = !n; total += n;
        });
        note.hidden = !k;
        note.textContent = total + (total === 1 ? ' piece' : ' pieces') + ' on ' + b.textContent.toLowerCase() + '.';
      });
    });
  }

  /* ---- staleness: judged when the page is read, not when it was built ---- */
  $$('[data-scan-time]').forEach(function (el) {
    var h = (Date.now() - Date.parse(el.getAttribute('data-scan-time'))) / 36e5;
    if (!(h > 110)) return;                       // longer than any holiday weekend
    var n = d.createElement('p');
    n.className = 'q-stale';
    n.setAttribute('role', 'status');
    n.textContent = 'The daily scan is behind. These figures are the last completed scan, for ' +
      el.getAttribute('data-session') + ', published ' + Math.round(h / 24) + ' days ago.';
    el.parentNode.insertBefore(n, el);
  });

  /* ---- copy buttons and downloads ---- */
  $$('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      var src = d.getElementById(b.getAttribute('data-copy'));
      navigator.clipboard.writeText(src.textContent.trim()).then(function () {
        var old = b.textContent; b.textContent = 'Copied';
        setTimeout(function () { b.textContent = old; }, 1600);
        track(b.getAttribute('data-track') || 'research_citation_copied', { page: location.pathname });
      });
    });
  });
  $$('.qm-copy[data-target]').forEach(function (b) { b.addEventListener('click', function () { track('research_citation_copied', { page: location.pathname }); }); });
  $$('a[data-track]').forEach(function (a) { a.addEventListener('click', function () { track(a.getAttribute('data-track'), { method: 'email link opened' }); }); });
  /* Code examples: a copy button on each block that is a program. */
  $$('.q-body pre,.q-body .qm-formula').forEach(function (p) {
    if (!/^(import |from \w+(\.\w+)* import |def )/m.test(p.textContent) || p.closest('.q-steps')) return;
    var b = d.createElement('button'), box = p.closest('.code-wrap') || p;
    b.type = 'button'; b.className = 'qm-copy q-codecopy'; b.textContent = 'Copy code';
    b.addEventListener('click', function () {
      navigator.clipboard.writeText(p.textContent.trim() + '\n\n# From ' + location.origin + location.pathname + '\n').then(function () {
        b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy code'; }, 1600);
        track('research_code_copy', { page: location.pathname });
      });
    });
    box.parentNode.insertBefore(b, box.nextSibling);
  });
  d.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="/data/"],a[download]');
    if (a && !/^blob:/.test(a.href)) track(/^\/quantmedia-research\//.test(a.getAttribute('href')) ? 'research_dataset_downloaded' : 'dataset_download', { file: a.getAttribute('href').slice(0, 80) });
  });

  /* ---- any chart can be saved as a picture, with its title and its source ---- */
  function png(fig, done) {
    var svg = $$('svg[role=img]', fig).filter(function (s) { return s.getBoundingClientRect().width > 0; })[0];
    if (!svg) return;
    var copy = svg.cloneNode(true), from = [svg].concat($$('*', svg)), to = [copy].concat($$('*', copy)), vb = svg.viewBox.baseVal;
    from.forEach(function (e, i) {
      var c = getComputedStyle(e);
      to[i].setAttribute('style', ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-linejoin', 'stroke-linecap', 'opacity', 'fill-opacity', 'font-size', 'font-weight', 'text-anchor', 'visibility', 'paint-order']
        .map(function (k) { return k + ':' + c.getPropertyValue(k); }).join(';') + ';font-family:IBM Plex Sans,Arial,sans-serif');
    });
    copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg'); copy.setAttribute('width', vb.width * 2); copy.setAttribute('height', vb.height * 2); copy.removeAttribute('data-points');
    var st = getComputedStyle(root), col = function (v) { return st.getPropertyValue(v).trim(); }, pad = 28, W = vb.width + 2 * pad, can = d.createElement('canvas'), x = can.getContext('2d');
    var cap = $('figcaption', fig), sub = $('.sub', cap), t = $('.t', cap), title = t ? t.textContent : cap.firstChild.textContent, face = '"IBM Plex Sans",Arial,sans-serif';
    function wrap(text, font) {
      var out = [], line = ''; x.font = font;
      text.trim().split(/\s+/).forEach(function (w) { if (line && x.measureText(line + ' ' + w).width > W - 2 * pad) { out.push(line); line = w; } else line += (line ? ' ' : '') + w; });
      return out.concat(line);
    }
    var a = wrap(title, '600 17px ' + face), b = sub ? wrap(sub.textContent, '14px ' + face) : [], keys = $$('.q-legend span', fig), rows = [[]], lx = 0;
    x.font = '14px ' + face;
    keys.forEach(function (k) { var w = x.measureText(k.textContent).width + 46; if (lx && lx + w > W - 2 * pad) { rows.push([]); lx = 0; } rows[rows.length - 1].push([k, lx]); lx += w; });
    var head = pad + a.length * 23 + b.length * 20 + (keys.length ? rows.length * 24 + 6 : 0) + 8, H = head + vb.height + 50;
    can.width = W * 2; can.height = H * 2; x.scale(2, 2);
    x.fillStyle = col('--s1'); x.fillRect(0, 0, W, H); x.textBaseline = 'alphabetic';
    var y = pad + 8; x.fillStyle = col('--tx'); x.font = '600 17px ' + face; a.forEach(function (l) { x.fillText(l, pad, y); y += 23; });
    x.fillStyle = col('--tx3'); x.font = '14px ' + face; b.forEach(function (l) { x.fillText(l, pad, y); y += 20; });
    if (keys.length) { y += 5; rows.forEach(function (r) { r.forEach(function (q) {
      var c = getComputedStyle($('i', q[0])), flat = parseFloat(c.height) > 3; x.fillStyle = x.strokeStyle = flat && c.backgroundColor !== 'rgba(0, 0, 0, 0)' ? c.backgroundColor : c.borderTopColor; x.lineWidth = 2;
      if (c.borderRadius === '50%') { x.beginPath(); x.arc(pad + q[1] + 9, y - 5, 4.5, 0, 7); x.stroke(); } else if (flat) x.fillRect(pad + q[1] + 5, y - 10, 11, 11); else { x.setLineDash(c.borderTopStyle === 'dashed' ? [4, 4] : []); x.beginPath(); x.moveTo(pad + q[1], y - 5); x.lineTo(pad + q[1] + 18, y - 5); x.stroke(); x.setLineDash([]); }
      x.fillStyle = col('--tx2'); x.font = '14px ' + face; x.fillText(q[0].textContent, pad + q[1] + 26, y); }); y += 24; }); }
    x.strokeStyle = col('--ln2'); x.lineWidth = 1; x.beginPath(); x.moveTo(pad, H - 36.5); x.lineTo(W - pad, H - 36.5); x.stroke();
    x.fillStyle = col('--tx3'); x.font = '13px ' + face; x.fillText('quantmedia.io' + location.pathname, pad, H - 15);
    if (fig.closest('[data-hypothetical]')) { x.textAlign = 'right'; x.fillText('Hypothetical simulation', W - pad, H - 15); }
    var img = new Image();
    img.onload = function () { x.drawImage(img, pad, head, vb.width, vb.height); can.toBlob(function (blob) { done(blob, title); }, 'image/png'); };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(copy));
  }
  function figures(where) {
    $$('.q-fig', where).forEach(function (fig) {
      if ($('.q-save', fig) || !$('svg[role=img]', fig)) return;
      var b = d.createElement('button'), cap = $('figcaption', fig);
      b.type = 'button'; b.className = 'q-save'; b.textContent = 'Save image'; b.setAttribute('aria-label', 'Save image: ' + cap.firstChild.textContent);
      b.addEventListener('click', function () {
        png(fig, function (blob, title) {
          var l = d.createElement('a'); l.href = URL.createObjectURL(blob); l.download = 'quantmedia-' + title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) + '.png';
          d.body.appendChild(l); l.click(); l.remove(); setTimeout(function () { URL.revokeObjectURL(l.href); }, 1000);
          track(fig.closest('[data-hypothetical]') ? 'simulation_chart_downloaded' : 'chart_download', { page: location.pathname });
        });
      });
      fig.appendChild(b);
    });
  }
  figures(d);

  window.QMSite = { track: track, readout: readout, figures: figures };
})();

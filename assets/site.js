/* QuantMedia shared behaviour. Every page works without it: navigation links,
   tables and charts are all in the HTML. This adds menus, theme, sorting,
   filtering, chart read-outs and a staleness notice. */
(function () {
  'use strict';
  var d = document, root = d.documentElement;
  function $(s, c) { return (c || d).querySelector(s); }
  function $$(s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); }

  /* Usage events, only if analytics is on the page. Counts, no inputs. */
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
    var count = $('[data-count]', bar.parentNode);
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
      if (count) count.textContent = shown === rows.length
        ? 'Showing all ' + rows.length + ' rows.' : 'Showing ' + shown + ' of ' + rows.length + ' rows.';
      if (!used) { used = true; track('signal_filter', { page: location.pathname }); }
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
    svg.addEventListener('pointermove', function (e) {
      var box = svg.getBoundingClientRect(), x = (e.clientX - box.left) * svg.viewBox.baseVal.width / box.width;
      var best = 0, gap = Infinity;
      pts.forEach(function (p, k) { var g = Math.abs(p[0] - x); if (g < gap) { gap = g; best = k; } });
      show(best);
    });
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
    if (window.IntersectionObserver) {
      var spy = new IntersectionObserver(function () {
        var k = -1;
        heads.forEach(function (h, i) { if (h && h.getBoundingClientRect().top < window.innerHeight * 0.3) k = i; });
        links.forEach(function (a, i) { if (i === k) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
      }, { rootMargin: '-10% 0px -70% 0px' });
      heads.forEach(function (h) { if (h) spy.observe(h); });
    }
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
    var n = t.tBodies[0].rows.length;
    if (n <= 18) t.classList.remove('cap');
    else {
      var more = d.createElement('button');
      more.type = 'button'; more.className = 'q-btn alt q-more'; more.textContent = 'Show all ' + n + ' stocks';
      t.parentNode.parentNode.insertBefore(more, t.parentNode.nextSibling);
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
      });
    });
  });
  d.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="/data/"],a[download]');
    if (a) track('dataset_download', { file: a.getAttribute('href').slice(0, 80) });
  });

  window.QMSite = { track: track, readout: readout };
})();

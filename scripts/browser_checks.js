// Open the built site in Chrome and use it.
//   npm install --no-save playwright-core && node scripts/browser_checks.js
// PLAYWRIGHT_PATH and CHROME_PATH override where the two are found. Third-party
// requests are blocked, so nothing is sent to analytics or ad servers.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright-core');
const ROOT = path.join(__dirname, '..');
const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css', js: 'text/javascript', json: 'application/json', svg: 'image/svg+xml', png: 'image/png', webp: 'image/webp', csv: 'text/csv', xml: 'application/xml', txt: 'text/plain' };
const CHROME = process.env.CHROME_PATH || ['/usr/bin/google-chrome', 'C:/Program Files/Google/Chrome/Application/chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(fs.existsSync);

const server = http.createServer((q, r) => {
  let p = decodeURIComponent(new URL(q.url, 'http://x').pathname);
  if (p.endsWith('/')) p += 'index.html';
  let f = path.join(ROOT, p), code = 200;
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { f = path.join(ROOT, '404.html'); code = 404; }
  r.writeHead(code, { 'Content-Type': TYPES[path.extname(f).slice(1)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(r);
});

const failures = [];
let passed = 0;
async function check(name, fn) {
  try { await fn(); passed++; console.log('PASS ' + name); }
  catch (e) { failures.push(name); console.log('FAIL ' + name + '\n     ' + String(e.message).split('\n').slice(0, 60).join('\n     ')); }
}
async function pool(items, n, fn) {
  const q = items.slice();
  await Promise.all(Array.from({ length: n }, async () => { while (q.length) await fn(q.shift()); }));
}

/* Runs in the page. Problems a reader would hit, as strings. */
function inspect() {
  // clientWidth, not innerWidth: a phone zooms out to fit a page that is too wide, and innerWidth grows with it.
  const out = [], de = document.documentElement, screenW = de.clientWidth;
  if (de.scrollWidth > screenW + 1) {
    const wide = [...document.querySelectorAll('main *')].find(e => e.getBoundingClientRect().right > screenW + 1 && !e.closest('.q-scroll,.q-fig,pre,.qm-formula,.qm-tablewrap,.qm-table-wrap,.code-body,.q-steps,.MathJax,mjx-container'));
    out.push('page scrolls sideways by ' + (de.scrollWidth - screenW) + 'px' + (wide ? ' (' + wide.tagName + '.' + wide.className + ')' : ''));
  }
  document.querySelectorAll('img:not([alt])').forEach(i => out.push('image without alt ' + i.src));
  document.querySelectorAll('input:not([type=hidden]),select,textarea').forEach(i => { if (!i.labels.length && !i.getAttribute('aria-label')) out.push('unlabelled field ' + (i.id || i.name)); });
  document.querySelectorAll('button,a[href]').forEach(b => { if (!(b.textContent.trim() || b.getAttribute('aria-label') || b.querySelector('img[alt]:not([alt=""])'))) out.push('unnamed ' + b.tagName); });
  const ids = [...document.querySelectorAll('[id]')].map(e => e.id), dup = ids.filter((v, i) => ids.indexOf(v) !== i);
  if (dup.length) out.push('duplicate id ' + dup[0]);
  let last = 1;
  document.querySelectorAll('main h1,main h2,main h3,main h4').forEach(h => { const l = +h.tagName[1]; if (l > last + 1) out.push('heading jumps to ' + h.tagName + ' at "' + h.textContent.trim().slice(0, 40) + '"'); last = l; });
  // Contrast of visible text against the nearest opaque background.
  const rgb = s => (s.match(/[\d.]+/g) || []).map(Number), lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const seen = new Set(), w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode, e = t.parentElement;
    if (!t.data.trim() || !e || e.closest('script,style,noscript,svg,.q-skip,mjx-container') || !e.getClientRects().length) continue;
    const s = getComputedStyle(e); if (s.visibility === 'hidden') continue;
    const layers = []; let bg = null;
    for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor), a = c.length > 3 ? c[3] : 1; if (a > 0) { if (a >= .99) { bg = c; break; } layers.push(c); } }
    bg = bg || [10, 10, 10]; layers.reverse().forEach(c => { bg = bg.map((v, i) => i < 3 ? v * (1 - c[3]) + c[i] * c[3] : v); });
    const a = lum(rgb(s.color)), b = lum(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), px = parseFloat(s.fontSize);
    const need = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700) ? 3 : 4.5;
    if (ratio < need - .05) { const k = e.tagName + '.' + e.className; if (!seen.has(k)) { seen.add(k); out.push('contrast ' + ratio.toFixed(2) + ' on ' + k + ' "' + t.data.trim().slice(0, 30) + '"'); } }
  }
  return out;
}

/* Web fonts arrive after the load event and change every width. Offline, carry on without them. */
const settled = p => p.waitForFunction(() => [...document.fonts].some(f => /Plex Sans/.test(f.family) && f.status === 'loaded'), null, { timeout: 4000 }).catch(() => {}).then(() => p.evaluate(() => document.fonts.ready.then(() => {})));

(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const context = async (opt = {}, theme = 'dark') => {
    const c = await browser.newContext({ acceptDownloads: true, ...opt });
    await c.route(u => !u.href.startsWith(base) && !u.href.startsWith('blob:') && !/fonts\.(googleapis|gstatic)|mathjax|jsdelivr/.test(u.href), r => r.abort());
    await c.addInitScript(t => { try { localStorage.setItem('qm-theme', t); } catch (e) { /* ignored */ } }, theme);
    return c;
  };
  const urls = [...fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').matchAll(/<loc>https:\/\/quantmedia\.io([^<]*)</g)].map(m => m[1]).concat('/search.html', '/no/such/page');

  // --- every page, three ways ---
  await pool([['desktop, dark', { viewport: { width: 1280, height: 900 } }, 'dark'], ['desktop, light', { viewport: { width: 1280, height: 900 } }, 'light'],
    ['phone', { viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true }, 'dark'], ['smallest phone, light', { viewport: { width: 320, height: 640 }, isMobile: true, hasTouch: true }, 'light'],
    ['tablet, light', { viewport: { width: 768, height: 1024 } }, 'light']], 3, ([label, opt, theme]) =>
    check(`${urls.length} pages, ${label}: no script errors, missing files, overflow, contrast or labelling faults`, async () => {
      const c = await context(opt, theme), bad = [];
      await pool(urls, 5, async u => {
        const p = await c.newPage();
        p.on('pageerror', e => bad.push(`${u}: ${e.message}`));
        p.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && !u.startsWith('/no/')) bad.push(`${u}: ${r.status()} ${r.url()}`); });
        await p.goto(base + u, { waitUntil: 'load' });
        await settled(p); await p.waitForTimeout(60);
        (await p.evaluate(inspect)).forEach(m => bad.push(`${u}: ${m}`));
        await p.close();
      });
      await c.close();
      assert.ok(!bad.length, bad.length + ' problems\n' + bad.slice(0, 58).join('\n'));
    }));

  const c = await context({ viewport: { width: 1280, height: 900 } });
  const open = async u => { const p = await c.newPage(); await p.goto(base + u, { waitUntil: 'load' }); return p; };
  const text = (p, s) => p.locator(s).innerText();

  // --- navigation ---
  await check('desktop menus open by click and close with Escape; current page is marked', async () => {
    const p = await open('/tools/portfolio-risk-calculator.html'), b = p.locator('.q-dd > button', { hasText: 'Tools' });
    await p.mouse.move(5, 600); await b.click();
    assert.equal(await b.getAttribute('aria-expanded'), 'true');
    assert.equal(await p.locator('#menu-tools a').count(), 8);
    await p.locator('#menu-tools a[aria-current=page]').waitFor();      // the menu fades in
    assert.equal(await p.locator('#menu-tools a[aria-current=page]').innerText(), 'Portfolio risk');
    await p.keyboard.press('Escape'); assert.equal(await b.getAttribute('aria-expanded'), 'false');
    await p.close();
  });
  await check('phone menu opens, lists every section and navigates', async () => {
    const m = await context({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true }), p = await m.newPage();
    await p.goto(base + '/'); await p.locator('#hamburger').click();
    assert.ok(await p.locator('#mobileNav').isVisible());
    assert.ok(await p.locator('#mobileNav a').count() >= 20);
    await p.locator('#mobileNav a', { hasText: 'Research library' }).click();
    await p.waitForURL('**/papers.html'); await m.close();
  });
  await check('theme switch works and is remembered', async () => {
    const fresh = await browser.newContext(), p = await fresh.newPage();
    await p.goto(base + '/about.html'); await p.locator('#qTheme').click();
    assert.equal(await p.locator('html').getAttribute('data-theme'), 'light');
    await p.goto(base + '/papers.html'); assert.equal(await p.locator('html').getAttribute('data-theme'), 'light');
    await fresh.close();
  });
  await check('search finds research, tools and data, and handles no match', async () => {
    const p = await open('/search.html?q=sharpe'); await p.waitForSelector('#qr li');
    assert.ok(await p.locator('#qr li').count() >= 6);
    await p.fill('#q', 'breadth predict'); assert.match(await p.locator('#qr li a').first().innerText(), /Does Signal Breadth Predict/);
    await p.fill('#q', 'zzqq'); assert.match(await text(p, '#qn'), /Nothing matches/); await p.close();
  });

  // --- daily data ---
  await check('signals table filters, sorts and matches the published scan', async () => {
    const sig = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/quantum_signals.json'), 'utf8')), p = await open('/quantum-signals.html');
    const vis = () => p.locator('#signalBody tr:visible').count();
    assert.equal(await vis(), sig.buy_count);
    await p.selectOption('[data-filter=score]', '24');
    assert.equal(await vis(), sig.signals.filter(r => r.sc >= 24).length);
    await p.selectOption('[data-filter=score]', ''); await p.fill('[data-filter=name]', 'energy');
    const n = await vis(); assert.ok(n > 0 && n < sig.buy_count);
    assert.match(await text(p, '[data-count]'), new RegExp(`Showing ${n} of ${sig.buy_count}`));
    await p.fill('[data-filter=name]', ''); await p.locator('th button', { hasText: 'RSI(14)' }).click();
    const rsi = (await p.locator('#signalBody tr td:nth-child(7)').allInnerTexts()).map(Number);
    assert.deepEqual(rsi, rsi.slice().sort((a, b) => b - a)); await p.close();
  });
  await check('signals on a phone: one group of columns at a time, never wider than the screen, all rows on request', async () => {
    for (const width of [320, 360, 430]) {
    const m = await context({ viewport: { width, height: 640 }, isMobile: true, hasTouch: true }, 'light'), p = await m.newPage(); await p.goto(base + '/quantum-signals.html'); await settled(p);
    const all = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/quantum_signals.json'), 'utf8')).buy_count;
    if (await p.locator('.q-more').count()) await p.locator('.q-more').click();      // the widest figures may be in the hidden rows
    for (let i = 0; i < 4; i++) {
      await p.locator('.q-views button').nth(i).click();
      assert.equal(await p.locator('.q-views button[aria-pressed=true]').count(), 1);
      assert.ok(await p.locator('#signalBody tr').first().locator('td:visible').count() >= 2, 'group ' + i + ' shows too little');
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1 && document.querySelector('#signalTable').getBoundingClientRect().right <= document.documentElement.clientWidth + 1), 'group ' + i + ' is wider than a ' + width + ' px screen');
    }
    assert.equal(await p.locator('#signalBody tr:visible').count(), all); await m.close(); }
  });
  await check('the five readings fill their rows: one and four on a phone, three and two on a tablet, five on a desktop', async () => {
    for (const [width, want] of [[360, '1,2,2'], [430, '1,2,2'], [768, '3,2'], [1280, '5']]) for (const u of ['/', '/quantum-signals.html']) {
      const m = await context({ viewport: { width, height: 800 } }), p = await m.newPage(); await p.goto(base + u);
      const rows = await p.evaluate(() => { const y = {}; document.querySelectorAll('.q-tiles.five>.q-tile').forEach(e => { const t = Math.round(e.getBoundingClientRect().top / 4); y[t] = (y[t] || 0) + 1; }); return Object.values(y).join(','); });
      assert.equal(rows, want, u + ' at ' + width + ' px'); await m.close();
    }
  });
  await check('library shows one topic and returns to all', async () => {
    const p = await open('/papers.html'), vis = () => p.locator('li[data-topics]:visible').count(), total = await vis();
    await p.locator('[data-topic=portfolio]').click(); const n = await vis(); assert.ok(n > 0 && n < total);
    assert.match(await text(p, '#libFind .q-status'), new RegExp('^' + n + ' piece'));
    await p.locator('[data-topic=""]').click(); assert.equal(await vis(), total); await p.close();
  });
  await check('contents list points at real sections and follows the reader', async () => {
    const p = await open('/paper-vpin-order-flow-toxicity.html');
    assert.ok(await p.locator('.q-toc a').count() >= 6);
    await p.locator('.q-toc a', { hasText: 'Limitations' }).click(); await p.waitForFunction(() => /Limitations/.test((document.querySelector('.q-toc a[aria-current]') || {}).textContent)); await p.close();
  });
  await check('calculator on a phone: the answer stays in view while typing', async () => {
    const m = await context({ viewport: { width: 375, height: 700 }, isMobile: true, hasTouch: true }), p = await m.newPage(); await p.goto(base + '/tools/transaction-cost-calculator.html');
    await p.locator('[name=turnover]').fill('50'); await p.waitForSelector('.q-dock.on');
    assert.equal(await text(p, '.q-dock b'), await p.locator('.q-out .q-tile .v').first().innerText()); await m.close();
  });
  await check('chart read-out follows the pointer and the arrow keys', async () => {
    const p = await open('/indices/signal-breadth.html'), s = p.locator('.q-fig svg').first();
    await s.hover(); assert.match(await text(p, '.q-tip'), /^2026-\d\d-\d\d: \d/);
    await s.focus(); const a = await text(p, '.q-tip'); await p.keyboard.press('ArrowLeft'); assert.notEqual(await text(p, '.q-tip'), a); await p.close();
  });
  await check('without JavaScript the readings, tables, charts and text are all there', async () => {
    const nojs = await context({ javaScriptEnabled: false }), p = await nojs.newPage(), b = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/signal_breadth.json'), 'utf8'));
    for (const u of ['/', '/quantum-signals.html', '/indices/signal-breadth.html']) {
      await p.goto(base + u); assert.ok((await text(p, 'main')).includes(`${b.buy_signals} of ${b.scored_stocks}`), u); assert.ok(await p.locator('main svg[role=img]').count() >= 1, u);
    }
    await p.goto(base + '/tools/deflated-sharpe-ratio-calculator.html'); assert.match(await text(p, 'main'), /needs JavaScript/); await nojs.close();
  });

  // --- calculators: the page's worked example was computed in Python ---
  const TOOLS = {
    'deflated-sharpe-ratio': { example: [/DSR = ([\d.]+%)/, 0], change: ['trials', '1000'], bad: ['kurt', '1.05', /kurtosis must be at least/], empty: 'n' },
    'sharpe-ratio-confidence': { example: [/so (\d+) months/, 2], change: ['sr', '0.5'], bad: ['rho', '2', /or less/], empty: 'n' },
    'portfolio-risk': { example: [/Portfolio volatility is ([\d.]+%)/, 0], change: ['assets', 'A, 50, 10\nB, 50, 10\nC, 0, 1\nD, 0, 1\nE, 0, 1'], bad: ['corr', '1 0.5\n0.4 1', /correlation matrix has 2 rows/], empty: 'assets' },
    'position-size': { example: [/rounded down to (\d+)/, 0], change: ['stop', '47'], bad: ['target', '40', /above the entry/], empty: 'entry' },
    'drawdown-recovery': { example: [/worst fall is ([\d.]+%)/, 0], change: ['series', '10 -50 20'], bad: ['series', '5 -100 3', /cannot continue from zero/], empty: 'series' },
    'transaction-cost': { example: [/= ([\d.]+%)\nSharpe/, 0], change: ['turnover', '100'], bad: ['vol', '0', /or more/], empty: 'gross' } };
  await pool(Object.entries(TOOLS), 3, ([slug, t]) => check(`${slug}: agrees with Python, recalculates, refuses bad input, exports, shares`, async () => {
    const p = await open(`/tools/${slug}-calculator.html`), tile = i => p.locator('.q-out .q-tile .v').nth(i).innerText();
    const want = (await text(p, 'main')).split('Worked example').pop().match(t.example[0]);
    assert.ok(want, 'no worked example value found');
    assert.equal(parseFloat((await tile(t.example[1])).replace(/,/g, '')), parseFloat(want[1]), 'JavaScript and Python disagree');
    const first = await text(p, '.q-read');
    await p.fill(`[name=${t.change[0]}]`, t.change[1]);
    assert.notEqual(await text(p, '.q-read'), first);
    assert.doesNotMatch(await text(p, '.q-out'), /NaN|undefined|Infinity/);
    await p.fill(`[name=${t.bad[0]}]`, t.bad[1]);
    assert.match(await text(p, '.q-tool'), t.bad[2]); assert.ok(!(await p.locator('.q-res').isVisible()), 'a stale result stays visible');
    await p.locator('button[type=reset]').click(); await p.waitForFunction(() => document.querySelector('.q-out').dataset.state === 'ok');
    assert.equal(await text(p, '.q-read'), first, 'reset must restore the example');
    await p.fill(`[name=${t.empty}]`, ''); assert.equal(await p.locator(`[name=${t.empty}]`).getAttribute('aria-invalid'), 'true');
    await p.fill(`[name=${t.empty}]`, 'abc'); assert.ok(!(await p.locator('.q-res').isVisible()));
    await p.locator('button[type=reset]').click(); await p.fill(`[name=${t.change[0]}]`, t.change[1]);
    const changed = await text(p, '.q-read');
    const [d] = await Promise.all([p.waitForEvent('download'), p.locator('[data-act=csv]').click()]);
    const csv = fs.readFileSync(await d.path(), 'utf8'); assert.match(csv, /^section,name,value\ninput,/); assert.match(csv, /\nresult,/); assert.doesNotMatch(csv, /NaN|undefined/);
    await p.locator('[data-act=link]').click();
    const q = await c.newPage(); await q.goto(p.url()); assert.equal(await text(q, '.q-read'), changed, 'a shared link must reproduce the result');
    await q.close(); await p.close();
  }));
  await check('PSR calculator: the search-visible original still works, now with frequency', async () => {
    const p = await open('/tools/probabilistic-sharpe-ratio-calculator.html');
    assert.equal(await text(p, '#psr-value'), '99.81%');
    await p.selectOption('#psr-ppy', '12'); assert.equal(await text(p, '#psr-value'), '93.91%');
    await p.fill('#psr-bm', '1'); await p.selectOption('#psr-ppy', '1'); assert.equal(await text(p, '#psr-value'), '83.27%'); await p.close();
  });

  await browser.close(); server.close();
  console.log(`${passed} browser checks passed, ${failures.length} failed`);
  process.exit(failures.length ? 1 : 0);
})();

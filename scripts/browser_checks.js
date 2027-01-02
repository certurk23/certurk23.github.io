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
    assert.ok(await p.locator('#menu-tools a').count() >= 8);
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
  // shared: the changed field is allowed in a link. Otherwise the link must not contain it.
  const TOOLS = {
    'deflated-sharpe-ratio-calculator': { example: [/DSR = ([\d.]+%)/, 0], change: ['trials', '1000'], bad: ['kurt', '1.05', /kurtosis must be at least/], empty: 'n' },
    'sharpe-ratio-confidence-calculator': { example: [/so (\d+) months/, 2], change: ['sr', '0.5'], bad: ['rho', '2', /or less/], empty: 'n' },
    'portfolio-risk-calculator': { example: [/Portfolio volatility is ([\d.]+%)/, 0], change: ['assets', 'A, 50, 10\nB, 50, 10\nC, 0, 1\nD, 0, 1\nE, 0, 1'], bad: ['corr', '1 0.5\n0.4 1', /correlation matrix has 2 rows/], empty: 'assets' },
    'position-size-calculator': { example: [/rounded down to (\d+)/, 0], change: ['stop', '47'], bad: ['target', '40', /above the entry/], empty: 'entry' },
    'drawdown-recovery-calculator': { example: [/worst fall is ([\d.]+%)/, 0], change: ['series', '10 -50 20'], bad: ['series', '5 -100 3', /cannot continue from zero/], empty: 'series' },
    'transaction-cost-calculator': { example: [/= ([\d.]+%)\nSharpe/, 0], change: ['turnover', '100'], bad: ['vol', '0', /or more/], empty: 'gross' },
    'risk-of-ruin-calculator': { example: [/trades\) = ([\d.]+%)/, 0, 0.06], change: ['risk', '5'], bad: ['win', '120', /or less/], empty: 'n' },
    'kelly-criterion-calculator': { example: [/or ([\d.]+%) of the account/, 0], change: ['win', '70'], bad: ['avgloss', '0', /above zero/], empty: 'avgwin' },
    'trading-expectancy-calculator': { example: [/= (-?[\d.]+) per trade/, 0], change: ['list', '100 -50 80 -60 120 -40 30'], bad: ['list', '1 2 3 4 5', /losing trade/], empty: 'n' },
    'cagr-calculator': { example: [/= ([\d.]+%)\nafter/, 0], change: ['years', '9'], bad: ['years', '0', /above zero/], empty: 'end' },
    'sortino-ratio-calculator': { example: [/sqrt\(12\) = ([\d.]+)\nSharpe/, 0], change: ['target', '8'], bad: ['series', '1 2 3', /no downside/], empty: 'series' },
    'correlation-matrix-calculator': { example: [/pairs = ([\d.]+)/, 0], change: ['method', 'spearman'], bad: ['data', 'a,b\n1,2\n3', /Line 3 has 1/], empty: 'data' },
    'rolling-returns-calculator': { example: [/= (\d+%)\n/, 0], change: ['w', '24'], bad: ['w', '500', /window must be/], empty: 'series' },
    'strategy-robustness-analyzer': { example: [/parts that made money\s+= (\d+) of 6/, 2], change: ['series', '1 2 -1 3 1 2 -1 2 1 2 1 3 -1 2 1 2 1 1 2 3 1 2 -1 2 1 2 1 3 2 1'], bad: ['series', '1 2 3', /At least 24/], empty: 'series' },
    'backtest-overfitting-calculator': { example: [/PBO\s+= (\d+%)/, 0], change: ['blocks', '6'], bad: ['data', '1 2\n3 4', /Too few rows/], empty: 'data' },
    'portfolio-backtest-simulator': { example: [/- 1 = ([\d.]+%)/, 0], change: ['weights', '20 70 10'], bad: ['weights', '80 30 10', /add to 120/], empty: 'weights' } };
  await pool(Object.entries(TOOLS), 3, ([slug, t]) => check(`${slug}: agrees with Python, recalculates, refuses bad input, exports, shares`, async () => {
    const p = await open(`/tools/${slug}.html`), put = async (n, v) => (await p.locator(`[name=${n}]`).evaluate(e => e.tagName)) === 'SELECT' ? p.selectOption(`[name=${n}]`, v) : p.fill(`[name=${n}]`, v), tile = i => p.locator('.q-out .q-tile .v').nth(i).innerText();
    const want = (await text(p, 'main')).split('Worked example').pop().match(t.example[0]);
    assert.ok(want, 'no worked example value found');
    const got = parseFloat((await tile(t.example[1])).replace(/,/g, '').replace('\u2212', '-')); assert.ok(Math.abs(got - parseFloat(want[1])) <= (t.example[2] || 1e-9), `JavaScript ${got} and Python ${want[1]} disagree`);
    const first = await text(p, '.q-read');
    await put(...t.change);
    assert.notEqual(await text(p, '.q-read'), first);
    assert.doesNotMatch(await text(p, '.q-out'), /NaN|undefined|Infinity/);
    await p.fill(`[name=${t.bad[0]}]`, t.bad[1]);
    assert.match(await text(p, '.q-tool'), t.bad[2]); assert.ok(!(await p.locator('.q-res').isVisible()), 'a stale result stays visible');
    await p.locator('button[type=reset]').click(); await p.waitForFunction(() => document.querySelector('.q-out').dataset.state === 'ok');
    assert.equal(await text(p, '.q-read'), first, 'reset must restore the example');
    await p.fill(`[name=${t.empty}]`, ''); assert.equal(await p.locator(`[name=${t.empty}]`).getAttribute('aria-invalid'), 'true');
    await p.fill(`[name=${t.empty}]`, 'abc'); assert.ok(!(await p.locator('.q-res').isVisible()));
    await p.locator('button[type=reset]').click(); await put(...t.change);
    const changed = await text(p, '.q-read');
    const [d] = await Promise.all([p.waitForEvent('download'), p.locator('[data-act=csv]').click()]);
    const csv = fs.readFileSync(await d.path(), 'utf8'); assert.match(csv, /^section,name,value\ninput,/); assert.match(csv, /\nresult,/); assert.doesNotMatch(csv, /NaN|undefined/);
    await p.locator('[data-act=link]').click();
    await p.locator('[data-act=link][data-url]').waitFor();
    const link = await p.locator('[data-act=link]').getAttribute('data-url'), hidden = await p.locator(`[name=${t.change[0]}]`).evaluate(e => e.hasAttribute('data-private'));
    const q = await c.newPage(); await q.goto(link); assert.equal(await text(q, '.q-read'), hidden ? first : changed, 'a shared link must reproduce the scenario and nothing private');
    if (hidden) assert.ok(!link.includes(t.change[0] + '='), 'private field in a link');
    assert.equal(new URL(q.url()).hash, '', 'inputs must not stay in the address bar'); assert.equal(new URL(p.url()).hash, '');
    for (const n of await p.locator('[data-private]').evaluateAll(es => es.map(e => e.name))) assert.ok(!link.includes(n + '='), n + ' is private and in the link');
    await q.close(); await p.close();
  }));
  // --- the simulator
  const SIM = '/tools/monte-carlo-trading-simulator.html', HASH = o => '#' + new URLSearchParams({ mode: 'parametric', win: '50', avgwin: '1', avgloss: '1', risk: '10', cost: '0', ruin: '75', n: '10', sims: '20000', seed: '42', sizes: '1', ...o });
  const simDone = p => p.waitForFunction(() => /^Done/.test(document.getElementById('mcSay').textContent) && !document.querySelector('.q-out.stale') && document.querySelector('.q-out').getAttribute('aria-busy') === 'false');
  const simState = p => p.evaluate(() => ({ n: document.querySelector('[name=n]').value, win: document.querySelector('[name=win]').value, mode: document.querySelector('[name=mode]').value, capital: document.querySelector('[name=capital]').value, read: document.querySelector('.q-read').textContent, hash: location.hash, assume: document.getElementById('mcAssume').textContent, rows: document.querySelector('[data-part=sizes] tbody').rows.length }));
  await check('simulator: exact figures, same seed, cancel, files, downloads', async () => {
    const p = await open(SIM), tile = i => p.locator('.q-out .q-tile .v').nth(i).innerText();
    await simDone(p); const ex = (await text(p, 'main')).split('Worked example, with exact').pop();
    assert.ok(Math.abs(parseFloat(await tile(1)) - parseFloat(ex.match(/wins\s+= ([\d.]+)%/)[1])) < 1.6, 'share below the start'); assert.ok(Math.abs(parseFloat(await tile(2)) - parseFloat(ex.match(/losing half\s+= ([\d.]+)%/)[1])) < 0.35, 'ruin');
    const med = parseFloat((await tile(0)).replace(/,/g, '')), want = parseFloat(ex.match(/= ([\d,]+)\nmean/)[1].replace(/,/g, '')); assert.ok(Math.abs(med / want - 1) < 0.06, med + ' vs ' + want);
    const first = await text(p, '.q-out'); assert.match(await text(p, '#mc-more'), /Touch ruin, exact/i);
    await p.fill('[name=seed]', '43'); assert.match(await text(p, '#mcSay'), /Run again/); await p.locator('#mcRun').click(); await simDone(p); assert.notEqual(await text(p, '.q-out'), first);
    await p.fill('[name=seed]', '42'); await p.locator('#mcRun').click(); await simDone(p); assert.equal(await text(p, '.q-out'), first, 'same seed, same result');
    await p.fill('[name=n]', '1000'); await p.fill('[name=sims]', '100000'); await p.locator('#mcRun').click(); await p.locator('#mcStop').click(); assert.match(await text(p, '#mcSay'), /Cancelled/); assert.ok(await p.locator('#mcRun').isVisible());
    await p.fill('[name=sims]', '2000'); await p.locator('#mcRun').click(); await simDone(p);
    for (const mode of ['bootstrap', 'block', 'shuffle']) { await p.selectOption('[name=mode]', mode); await simDone(p); assert.doesNotMatch(await text(p, '.q-out') + await p.locator('#mc-more').textContent(), /NaN|undefined|Infinity/); }
    assert.match(await text(p, '.q-read'), /order cannot change/);
    await p.locator('input[type=file]').setInputFiles({ name: 't.csv', mimeType: 'text/csv', buffer: Buffer.from('date,profit,fee\n2026-01-02,120,1\n2026-01-03,-80,1\n2026-01-04,60,1\n') }); await p.waitForFunction(() => /^3 trades read from "profit"/.test(document.getElementById('mcRead').textContent)); assert.equal(await p.inputValue('[name=example]'), 'own');
    await p.locator('input[type=file]').setInputFiles({ name: 'bad.csv', mimeType: 'text/csv', buffer: Buffer.from('profit\n1\noops\n3\n') }); await p.waitForFunction(() => /line 3 \("oops"\)/.test(document.getElementById('f-trades-err').textContent)); assert.ok(!(await p.locator('.q-res').isVisible()));
    await p.locator('button[type=reset]').click(); await simDone(p);
    const get = async s => { const [d] = await Promise.all([p.waitForEvent('download'), p.locator(s).click()]); return [d.suggestedFilename(), fs.readFileSync(await d.path())]; };
    const csv = (await get('#mcCsv'))[1].toString(); assert.match(csv, /^# Hypothetical simulation/); assert.match(csv, /\ntrade,p05,p25,median,p75,p95\n0,10000,/); assert.match(csv, /\npercentile,final_value,max_drawdown\n1,/); assert.doesNotMatch(csv, /NaN|undefined/);
    const [name, html] = await get('#mcReport'); assert.match(name, /\.html$/); assert.match(html.toString(), /Hypothetical\.<\/strong>/); assert.match(html.toString(), /<svg/); assert.match(html.toString(), /random seed 42/); assert.doesNotMatch(html.toString(), /NaN|undefined|<script|data-points/);
    const png = (await get('#mcFan .q-save'))[1]; assert.equal(png.toString('latin1', 1, 4), 'PNG'); assert.ok(png.length > 20000);
    const sample = await p.request.get(base + '/assets/examples/trades-example.csv'); assert.match(await sample.text(), /^trade,return_pct\n1,/); await p.close();
  });
  await check('simulator links: the same tab, a new tab, reload, back and forward', async () => {
    const p = await open(SIM + HASH({})); await simDone(p); let a = await simState(p); assert.equal(a.n, '10'); assert.equal(a.hash, '', 'the address is cleaned'); const ten = a.read;
    await p.goto(base + SIM + HASH({ n: '20', win: '60' })); await p.waitForFunction(() => document.querySelector('[name=n]').value === '20'); await simDone(p); a = await simState(p);      // same document: no page load
    assert.deepEqual([a.n, a.win, a.hash, a.rows], ['20', '60', '', 1]); assert.match(a.assume, /Trades per path: 20/); assert.match(a.read, /20 trades/); assert.notEqual(a.read, ten);
    await p.goto(base + SIM + HASH({ mode: 'shuffle', example: 'clustered', sims: '5000' })); await p.waitForFunction(() => document.querySelector('[name=mode]').value === 'shuffle'); await simDone(p); a = await simState(p); assert.match(a.read, /9,510/); assert.match(a.assume, /permutation/); assert.ok(!(await p.locator('[name=win]').isVisible()));
    await p.goBack(); await p.waitForFunction(() => document.querySelector('[name=n]').value === '20' && document.querySelector('[name=mode]').value === 'parametric'); await simDone(p); assert.match((await simState(p)).assume, /Trades per path: 20/);
    await p.goBack(); await p.waitForFunction(() => document.querySelector('[name=n]').value === '10'); await simDone(p); assert.equal((await simState(p)).read, ten, 'back shows the first scenario again');
    await p.goForward(); await p.waitForFunction(() => document.querySelector('[name=n]').value === '20'); await simDone(p);
    await p.reload(); await simDone(p); assert.equal((await simState(p)).n, '20', 'a reload keeps the scenario');
    await p.evaluate(() => { location.hash = '#methods'; }); await p.waitForTimeout(150); await p.fill('[name=n]', '33'); await p.goBack(); await p.waitForTimeout(250); assert.equal((await simState(p)).n, '33', 'a section link must not reset the form');
    for (const n of ['11', '12', '13', '14']) await p.evaluate(h => { location.hash = h; }, HASH({ n, sims: '100000' }).slice(1));                // four links before any can finish
    await p.waitForFunction(() => document.querySelector('[name=n]').value === '14'); await simDone(p); a = await simState(p); assert.match(a.assume, /Trades per path: 14/); assert.match(a.read, /14 trades/); await p.close();
  });
  await check('simulator links: nothing private goes out or comes in, bad values are refused', async () => {
    const p = await open(SIM + '#mode=parametric&win=55&capital=987654&trades=1+2&n=abc&seed=-5&sizes=1+2&evil=%3Cimg%3E'); await simDone(p); let a = await simState(p);
    assert.deepEqual([a.win, a.capital, a.n], ['55', '10000', '200']); assert.match(await text(p, '#mcNote'), /could not be used/); assert.doesNotMatch(JSON.stringify(await p.evaluate(() => history.state)), /987654|trades|evil/);
    await p.fill('[name=capital]', '987654'); await p.locator('#mcLink').click(); await p.locator('#mcLink[data-url]').waitFor(); let link = await p.locator('#mcLink').getAttribute('data-url'); assert.match(link, /win=55/); assert.doesNotMatch(link, /987654|capital|trades/); assert.equal(new URL(p.url()).hash, '');
    await p.selectOption('[name=mode]', 'bootstrap'); await simDone(p); await p.locator('#mcLink').click(); link = await p.locator('#mcLink').getAttribute('data-url'); assert.match(link, /example=forty/); assert.doesNotMatch(link, /trades=/);
    await p.fill('[name=trades]', '1.2345 -6.789 3'); await p.locator('#mcLink').evaluate(b => b.removeAttribute('data-url')); await p.locator('#mcLink').click(); assert.match(await text(p, '#mcNote'), /never put in a link/); assert.equal(await p.locator('#mcLink').getAttribute('data-url'), null); await p.close();
  });
  await check('simulator: small chances, certain outcomes and wording on the page', async () => {
    const p = await open(SIM + HASH({ win: '99.9', risk: '1', n: '50', ruin: '50', sims: '100000' })); await simDone(p); let all = await text(p, '.q-out') + await p.locator('#mc-more').textContent();
    const bits = await p.evaluate(() => [...document.querySelectorAll('.q-out *,#mc-more *')].filter(e => !e.children.length && !e.closest('svg')).map(e => e.textContent)); assert.deepEqual(bits.filter(x => /(^|[^\d.])0\.0+%/.test(x)), [], 'a rounded zero'); assert.doesNotMatch(all, /Reorder|every order/); assert.match(all, /0 of 100,000/); assert.match(all, /impossible with these inputs/);
    await p.goto(base + SIM + HASH({ win: '100', n: '1' })); await p.waitForFunction(() => document.querySelector('[name=win]').value === '100'); await simDone(p); assert.match(await text(p, '.q-read'), /Every trade wins, so nothing here is random.*after 1 trade\./);
    await p.goto(base + SIM + HASH({})); await p.waitForFunction(() => document.querySelector('[name=win]').value === '50'); await simDone(p); assert.match(await text(p, '.q-read'), /exactly there/); const tiles = await p.locator('.q-out .q-tile .v').allInnerTexts(), why = await p.locator('#mcWhy').textContent(); assert.equal(tiles[0], '9,510'); assert.ok(why.includes(tiles[1]) && why.includes(tiles[2]) && why.includes('27.1%')); await p.close();
  });
  await check('simulator on phones: started from the first screen, bar with the tool only, no sideways scrolling', async () => {
    for (const [width, height] of [[320, 568], [360, 640], [390, 844], [430, 932]]) {
      const m = await context({ viewport: { width, height }, isMobile: true, hasTouch: true }, width === 360 ? 'light' : 'dark'), p = await m.newPage(); await p.goto(base + SIM); await settled(p); await simDone(p); await p.waitForTimeout(150);
      const first = await p.evaluate(() => ['#mcRun', '#mcRun2'].some(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.bottom <= innerHeight; })); assert.ok(first, 'no run button on the first screen at ' + width);
      assert.ok(await p.evaluate(() => document.querySelector('#mcRun').getBoundingClientRect().top + scrollY) < 800);
      await p.locator('.q-adv summary').tap(); await p.fill('[name=sims]', '3000'); await p.evaluate(() => { const b = document.querySelector('#mcDock.on #mcRun2') || document.querySelector('#mcRun'); b.click(); }); await simDone(p); await p.waitForFunction(() => { const r = document.querySelector('.q-out .q-tile .v').getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }, null, { timeout: 4000 });
      await p.locator('#mcJump.back').waitFor(); assert.match(await text(p, '#mcJump'), /Edit inputs/); await p.locator('#mcJump').tap(); await p.waitForFunction(() => Math.abs(document.querySelector('#simulator').getBoundingClientRect().top) < 120, null, { timeout: 4000 });
      for (const s of await p.locator('#mc-more summary').all()) await s.click(); assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1), 'wider than ' + width);
      assert.ok(await p.evaluate(() => [...document.querySelectorAll('.q-cards')].every(t => t.scrollWidth <= t.parentElement.clientWidth + 1)), 'a table is cut at ' + width);
      await p.locator('#methods').scrollIntoViewIfNeeded(); await p.evaluate(() => scrollBy(0, 900)); await p.waitForTimeout(300); assert.ok(!(await p.locator('#mcDock').isVisible()), 'the bar must leave with the tool'); await m.close();
    }
  });
  await check('charts on research pages can be saved as images', async () => {
    const p = await open('/indices/signal-breadth.html'); const [d] = await Promise.all([p.waitForEvent('download'), p.locator('.q-save').first().click()]);
    assert.match(d.suggestedFilename(), /^quantmedia-.*\.png$/); assert.ok(fs.statSync(await d.path()).size > 20000); await p.close();
  });
  await check('no sideways scrolling with a classic scrollbar, 1024 to 1920 px', async () => {
    const b2 = await chromium.launch({ executablePath: CHROME, headless: true, ignoreDefaultArgs: ['--hide-scrollbars'] }), bad = [];
    for (const width of [1024, 1280, 1440, 1920]) { const x = await b2.newContext({ viewport: { width, height: 900 } }); await x.route(u => !u.href.startsWith(base), r => r.abort()); const p = await x.newPage();
      for (const u of ['/', '/papers.html', '/quantum-signals.html', '/tools/', '/tools/monte-carlo-trading-simulator.html']) { await p.goto(base + u, { waitUntil: 'load' }); const o = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); if (o > 0) bad.push(u + ' at ' + width + ': ' + o + ' px'); } await x.close(); }
    await b2.close(); assert.deepEqual(bad, []);
  });
  await check('signals on a phone: the first stock is on the first screen, filters open on request', async () => {
    const m = await context({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true }), p = await m.newPage(); await p.goto(base + '/quantum-signals.html'); await settled(p);
    assert.ok(await p.evaluate(() => document.querySelector('#signalBody tr').getBoundingClientRect().top) < 812); assert.ok(!(await p.locator('[data-filter=sector]').isVisible()));
    await p.locator('.q-fbtn').click(); await p.selectOption('[data-filter=score]', '24'); assert.match(await text(p, '.q-fbtn'), /\(1 on\)/); await p.locator('.q-fbtn').click(); assert.ok(!(await p.locator('[data-filter=sector]').isVisible())); assert.match(await text(p, '[data-count]'), /Showing \d+ of/); await m.close();
  });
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

// Social preview images, 1200 x 630, one per research piece, calculator and guide.
//   python scripts/catalog_cards.py > cards.json && node scripts/make_cards.js cards.json
// Run by hand when a title changes; the images are committed to assets/cards/.
// Uses the site's own fonts, colours and illustrations. Cards carry titles, never results.
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright-core');
const ROOT = path.join(__dirname, '..'), OUT = path.join(ROOT, 'assets/cards');
const CHROME = process.env.CHROME_PATH || ['/usr/bin/google-chrome', 'C:/Program Files/Google/Chrome/Application/chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(fs.existsSync);
const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

(async () => {
  const cards = JSON.parse(fs.readFileSync(process.argv[2], 'utf8').replace(/^\ufeff/, '')), only = process.argv.slice(3);
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch({ executablePath: CHROME, headless: true }), list = cards.filter(c => !only.length || only.some(o => c.file.includes(o)));
  await Promise.all(Array.from({ length: 4 }, async () => {
    const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
    while (list.length) {
      const c = list.shift(), img = c.art ? 'data:image/avif;base64,' + fs.readFileSync(path.join(ROOT, 'assets/art', c.art + '-1280.avif')).toString('base64') : null;
      await p.setContent(`<!DOCTYPE html><html><head><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@60,600&display=block"><style>
        *{box-sizing:border-box;margin:0}body{width:1200px;height:630px;background:#0b0e0d;color:#eef2f0;font-family:"IBM Plex Sans";display:flex;overflow:hidden}
        .l{width:${img ? 700 : 820}px;padding:58px 54px 50px 64px;display:flex;flex-direction:column}.k{font-size:25px;font-weight:500;color:#46cf93;margin-bottom:20px}
        h1{font:600 ${c.title.length > 74 ? 47 : c.title.length > 46 ? 54 : 64}px/1.13 "Source Serif 4";letter-spacing:-.018em;text-wrap:balance}.g{margin-top:auto;display:flex;align-items:center;justify-content:space-between}
        .g svg{height:50px;width:auto}.mk{fill:#22b573}.wd{fill:#eef2f0}.r{flex:1;position:relative;border-left:1px solid #232c28}.r img{width:100%;height:100%;object-fit:cover}
        .i{display:flex;align-items:center;justify-content:center;background:#111614}.i svg{width:230px;height:230px;fill:none;stroke:#929e98;stroke-width:1}.i .a{stroke:#22b573;stroke-width:1.5}.i .f{fill:rgba(34,181,115,.14);stroke:none}
        </style></head><body><div class="l"><div class="k">${esc(c.kind)}</div><h1>${esc(c.title)}</h1><div class="g">${c.logo}</div></div><div class="r ${img ? '' : 'i'}">${img ? `<img src="${img}">` : c.icon}</div></body></html>`, { waitUntil: 'networkidle' });
      await p.evaluate(() => document.fonts.ready);
      const over = await p.evaluate(() => document.querySelector('h1').getBoundingClientRect().bottom > document.querySelector('.g').getBoundingClientRect().top - 12);
      if (over) throw new Error('title does not fit: ' + c.title);
      await p.screenshot({ path: path.join(OUT, c.file), type: 'jpeg', quality: 84 });
    }
  }));
  await b.close();
  console.log(fs.readdirSync(OUT).length + ' cards, ' + Math.round(fs.readdirSync(OUT).reduce((s, f) => s + fs.statSync(path.join(OUT, f)).size, 0) / 1024) + ' KB');
})();

// Render one 1920x1080 PNG slide per word with Playwright/Chromium.
// Usage: node render.js <out_dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const SRC = __dirname;
const OUT = process.argv[2];
const WORDS = process.env.WORDS_FILE || path.join(SRC, 'words.txt');

// Flat table icon: Unicode has no "table" emoji, and the chair emoji
// would show the same picture for "laud" (table) and "tool" (chair).
const TABLE_SVG = `<svg viewBox="0 0 200 160" width="470" height="376" xmlns="http://www.w3.org/2000/svg">
  <rect x="10" y="40" width="180" height="22" rx="6" fill="#a0522d"/>
  <rect x="10" y="40" width="180" height="8" rx="4" fill="#c0703f"/>
  <rect x="26" y="62" width="16" height="88" rx="4" fill="#8b4513"/>
  <rect x="158" y="62" width="16" height="88" rx="4" fill="#8b4513"/>
  <rect x="42" y="78" width="116" height="8" rx="3" fill="#8b4513"/>
</svg>`;
const ICON_OVERRIDES = { laud: TABLE_SVG };  // keyed by the Estonian word

function fontUrl(name) {
  return 'file://' + path.join(SRC, 'fonts', name);
}

function esc(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function slideHtml(r, pos, total) {
  const picture = ICON_OVERRIDES[r.et] || `<span class="emoji">${esc(r.emoji)}</span>`;
  return `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: 'EtSans'; font-weight: 400; src: url('${fontUrl('noto-sans-latin-400-normal.woff2')}'); }
@font-face { font-family: 'EtSans'; font-weight: 700; src: url('${fontUrl('noto-sans-latin-700-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 400; src: url('${fontUrl('vazirmatn-arabic-400-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 700; src: url('${fontUrl('vazirmatn-arabic-700-normal.woff2')}'); }
html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; background: #ffffff; overflow: hidden; }
body { position: relative; font-family: 'EtSans', sans-serif; }
.counter { position: absolute; top: 28px; right: 44px; font-size: 34px; color: #888; }
.pic { position: absolute; top: 30px; left: 0; width: 1920px; height: 432px;
       display: flex; align-items: center; justify-content: center; }
.emoji { font-family: 'Noto Color Emoji'; font-size: 395px; line-height: 1; }
.fit { position: absolute; left: 0; width: 1920px; text-align: center; white-space: nowrap; line-height: 1.25; }
.et-word { top: 478px; font-size: 150px; font-weight: 700; color: #1b5e20; }
.fa { font-family: 'Vazirmatn', sans-serif; direction: rtl; unicode-bidi: isolate; color: #000; }
.fa-word { top: 680px; font-size: 75px; font-weight: 700; }
.et-sent { top: 850px; font-size: 58px; color: #222; }
.fa-sent { top: 940px; font-size: 52px; font-weight: 400; color: #222; }
</style></head><body>
<div class="counter">${pos} / ${total}</div>
<div class="pic">${picture}</div>
<div class="fit et-word" lang="et">${esc(r.et)}</div>
<div class="fit fa fa-word" lang="fa" dir="rtl">${esc(r.fa)}</div>
<div class="fit et-sent" lang="et">${esc(r.sent_et)}</div>
<div class="fit fa fa-sent" lang="fa" dir="rtl">${esc(r.sent_fa)}</div>
</body></html>`;
}

// Shrink any line that is wider than the safe area.
async function fitText(page) {
  return page.evaluate(() => {
    const maxW = 1760;
    const report = [];
    for (const el of document.querySelectorAll('.fit')) {
      const range = document.createRange();
      range.selectNodeContents(el);
      let size = parseFloat(getComputedStyle(el).fontSize);
      while (range.getBoundingClientRect().width > maxW && size > 10) {
        size -= 2;
        el.style.fontSize = size + 'px';
      }
      const rect = range.getBoundingClientRect();
      report.push({ cls: el.className, size, left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom });
    }
    return report;
  });
}

(async () => {
  const lines = fs.readFileSync(WORDS, 'utf8').trim().split('\n');
  const keys = lines[0].split('|');
  const rows = lines.slice(1).map(l => {
    const v = l.split('|');
    const o = {};
    keys.forEach((k, i) => { o[k] = v[i]; });
    o.num = parseInt(o.num, 10);
    return o;
  });
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const layout = {};
  for (const [i, r] of rows.entries()) {
    const html = path.join(OUT, `slide_${String(r.num).padStart(3, '0')}.html`);
    fs.writeFileSync(html, slideHtml(r, i + 1, rows.length));
    await page.goto('file://' + html);
    await page.evaluate(() => document.fonts.ready);
    layout[r.num] = await fitText(page);
    await page.screenshot({ path: html.replace(/\.html$/, '.png') });
  }
  fs.writeFileSync(path.join(OUT, 'layout.json'), JSON.stringify(layout, null, 1));
  await browser.close();
  console.log('rendered', rows.length);
})();

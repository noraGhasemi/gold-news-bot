// Render lesson video slides (1920x1080 PNG) from a slides JSON file.
// Usage: node render_slides.js <slides.json> <out_dir>
// Slide types: title, word, text, grammar. Text inside [[...]] is Estonian (LTR).
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const FONTS = path.resolve(__dirname, '../../estonian_video_lesson01/src/fonts');
const fontUrl = (f) => 'file://' + path.join(FONTS, f);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const rich = (s) => esc(s).replace(/\[\[(.+?)\]\]/g, '<bdi class="et">$1</bdi>');

const TABLE_SVG = `<svg viewBox="0 0 200 160" width="470" height="376" xmlns="http://www.w3.org/2000/svg">
  <rect x="10" y="40" width="180" height="22" rx="6" fill="#a0522d"/>
  <rect x="10" y="40" width="180" height="8" rx="4" fill="#c0703f"/>
  <rect x="26" y="62" width="16" height="88" rx="4" fill="#8b4513"/>
  <rect x="158" y="62" width="16" height="88" rx="4" fill="#8b4513"/>
  <rect x="42" y="78" width="116" height="8" rx="3" fill="#8b4513"/>
</svg>`;
const ICONS = { table: TABLE_SVG };

const CSS = `
@font-face { font-family: 'EtSans'; font-weight: 400; src: url('${fontUrl('noto-sans-latin-400-normal.woff2')}'); }
@font-face { font-family: 'EtSans'; font-weight: 700; src: url('${fontUrl('noto-sans-latin-700-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 400; src: url('${fontUrl('vazirmatn-arabic-400-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 700; src: url('${fontUrl('vazirmatn-arabic-700-normal.woff2')}'); }
html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; background: #fff; overflow: hidden; }
body { position: relative; font-family: 'EtSans', sans-serif; color: #000; }
.counter { position: absolute; top: 28px; right: 44px; font-size: 34px; color: #888; }
.tag { position: absolute; top: 28px; left: 44px; font-size: 34px; color: #888; font-family: 'Vazirmatn'; }
.pic { position: absolute; top: 30px; left: 0; width: 1920px; height: 432px; display: flex; align-items: center; justify-content: center; }
.emoji { font-family: 'Noto Color Emoji'; font-size: 395px; line-height: 1; }
.fit { position: absolute; left: 0; width: 1920px; text-align: center; white-space: nowrap; line-height: 1.25; }
.et-word { top: 478px; font-size: 150px; font-weight: 700; color: #1b5e20; }
.fa { font-family: 'Vazirmatn', sans-serif; direction: rtl; unicode-bidi: isolate; }
.fa-word { top: 680px; font-size: 75px; font-weight: 700; }
.et-sent { top: 850px; font-size: 58px; color: #222; }
.fa-sent { top: 940px; font-size: 52px; color: #222; }
bdi.et { font-family: 'EtSans', sans-serif; direction: ltr; unicode-bidi: isolate; color: #1b5e20; }
.box { position: absolute; left: 110px; width: 1700px; text-align: center; }
.title-fa { top: 330px; font-size: 120px; font-weight: 700; }
.title-et { top: 560px; font-size: 80px; color: #1b5e20; font-weight: 700; }
.title-sub { top: 760px; font-size: 52px; color: #555; }
.text-et { top: 250px; font-size: 76px; line-height: 1.35; color: #1b5e20; font-weight: 700; }
.text-fa { top: 640px; font-size: 58px; line-height: 1.6; }
.g-title { top: 60px; font-size: 64px; font-weight: 700; color: #1b3a5e; }
.g-formula { top: 190px; font-size: 54px; line-height: 1.6; background: #f1f6fb; border-radius: 24px; padding: 24px 0; }
.g-et { top: 640px; font-size: 96px; font-weight: 700; color: #1b5e20; }
.g-fa { top: 840px; font-size: 58px; }
`;

function slideBody(s) {
  const counter = s.counter ? `<div class="counter">${esc(s.counter)}</div>` : '';
  const tag = s.tag ? `<div class="tag">${esc(s.tag)}</div>` : '';
  if (s.type === 'title') {
    return `${tag}<div class="box fa title-fa">${rich(s.title_fa)}</div>
      <div class="box title-et" lang="et">${esc(s.title_et || '')}</div>
      <div class="box fa title-sub">${rich(s.sub_fa || '')}</div>`;
  }
  if (s.type === 'word') {
    const pic = ICONS[s.icon] || `<span class="emoji">${esc(s.emoji)}</span>`;
    return `${counter}${tag}<div class="pic">${pic}</div>
      <div class="fit et-word" lang="et">${esc(s.et)}</div>
      <div class="fit fa fa-word" dir="rtl">${esc(s.fa)}</div>
      <div class="fit et-sent" lang="et">${esc(s.sent_et)}</div>
      <div class="fit fa fa-sent" dir="rtl">${esc(s.sent_fa)}</div>`;
  }
  if (s.type === 'text') {
    return `${counter}${tag}<div class="box text-et wrap" lang="et">${esc(s.et)}</div>
      <div class="box fa text-fa wrap" dir="rtl">${esc(s.fa)}</div>`;
  }
  if (s.type === 'grammar') {
    const lines = s.formula_fa.map((l) => `<div>${rich(l)}</div>`).join('');
    return `${counter}${tag}<div class="box fa g-title" dir="rtl">${rich(s.title_fa)}</div>
      <div class="box fa g-formula wrap" dir="rtl">${lines}</div>
      <div class="box g-et wrap" lang="et">${esc(s.et)}</div>
      <div class="box fa g-fa wrap" dir="rtl">${esc(s.fa)}</div>`;
  }
  throw new Error('unknown slide type ' + s.type);
}

// Shrink single-line .fit elements to the safe width, and wrapping boxes
// until they do not run into the next block or off the slide.
async function fit(page) {
  return page.evaluate(() => {
    const issues = [];
    for (const el of document.querySelectorAll('.fit')) {
      const r = document.createRange();
      r.selectNodeContents(el);
      let size = parseFloat(getComputedStyle(el).fontSize);
      while (r.getBoundingClientRect().width > 1760 && size > 10) { size -= 2; el.style.fontSize = size + 'px'; }
    }
    const boxes = [...document.querySelectorAll('.wrap')];
    boxes.forEach((el, i) => {
      const limit = i + 1 < boxes.length ? boxes[i + 1].getBoundingClientRect().top - 20 : 1060;
      let size = parseFloat(getComputedStyle(el).fontSize);
      while (el.getBoundingClientRect().bottom > limit && size > 20) { size -= 2; el.style.fontSize = size + 'px'; }
      if (el.getBoundingClientRect().bottom > limit) issues.push(el.className);
    });
    return issues;
  });
}

(async () => {
  const slides = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const out = process.argv[3];
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const problems = [];
  for (const [i, s] of slides.entries()) {
    const file = path.join(out, `s${String(i).padStart(4, '0')}.html`);
    fs.writeFileSync(file, `<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${slideBody(s)}</body></html>`);
    await page.goto('file://' + file);
    await page.evaluate(() => document.fonts.ready);
    const issues = await fit(page);
    if (issues.length) problems.push({ slide: i, issues });
    await page.screenshot({ path: file.replace(/\.html$/, '.png') });
  }
  await browser.close();
  fs.writeFileSync(path.join(out, 'render_problems.json'), JSON.stringify(problems));
  console.log('rendered', slides.length, 'slides; overflow problems:', problems.length);
  if (problems.length) process.exit(1);
})();

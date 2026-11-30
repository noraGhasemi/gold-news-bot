// Render lesson video slides (1920x1080 PNG) from a slides JSON file.
// Usage: node render_slides.js <slides.json> <out_dir>
// Slide types: title, word, text, grammar, explain. Text inside [[...]] is Estonian (LTR).
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const FONTS = path.resolve(__dirname, '../../estonian_video_lesson01/src/fonts');
const fontUrl = (f) => 'file://' + path.join(FONTS, f);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const rich = (s) => esc(s).replace(/\[\[(.+?)\]\]/g, '<bdi class="et">$1</bdi>');

const CSS = `
@font-face { font-family: 'EtSans'; font-weight: 400; src: url('${fontUrl('noto-sans-latin-400-normal.woff2')}'); }
@font-face { font-family: 'EtSans'; font-weight: 700; src: url('${fontUrl('noto-sans-latin-700-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 400; src: url('${fontUrl('vazirmatn-arabic-400-normal.woff2')}'); }
@font-face { font-family: 'Vazirmatn'; font-weight: 700; src: url('${fontUrl('vazirmatn-arabic-700-normal.woff2')}'); }
html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; background: #fff; overflow: hidden; }
body { position: relative; font-family: 'EtSans', sans-serif; color: #000; }
.counter { position: absolute; top: 24px; right: 44px; font-size: 34px; color: #888; }
.tag { position: absolute; top: 24px; left: 44px; font-size: 34px; color: #888; font-family: 'Vazirmatn'; }
.fa { font-family: 'Vazirmatn', 'EtSans', sans-serif; direction: rtl; unicode-bidi: isolate; }
.pron { font-family: 'Vazirmatn', 'EtSans', sans-serif; direction: rtl; unicode-bidi: isolate; color: #6a6a6a; }
bdi.et { font-family: 'EtSans', sans-serif; direction: ltr; unicode-bidi: isolate; color: #1b5e20; }
.et { color: #1b5e20; }
/* word slide */
.pic { position: absolute; top: 12px; left: 0; width: 1920px; height: 250px; display: flex; align-items: center; justify-content: center; }
.emoji { font-family: 'Noto Color Emoji'; font-size: 232px; line-height: 1; }
.fit { position: absolute; left: 0; width: 1920px; text-align: center; white-space: nowrap; line-height: 1.2; }
.en { font-family: 'EtSans', sans-serif; color: #2b5d8a; font-style: italic; }
.w-et { top: 262px; font-size: 122px; font-weight: 700; color: #1b5e20; }
.w-pron { top: 414px; font-size: 48px; }
.w-fa { top: 484px; font-size: 60px; font-weight: 700; }
.w-en { top: 566px; font-size: 46px; }
.s-et { top: 650px; font-size: 52px; color: #1b5e20; }
.s-pron { top: 720px; font-size: 40px; }
.s-fa { top: 782px; font-size: 46px; color: #222; }
.s-en { top: 852px; font-size: 40px; }
/* column slides */
.col { position: absolute; top: 90px; bottom: 40px; left: 100px; right: 100px; display: flex; flex-direction: column;
       justify-content: center; align-items: center; gap: 34px; text-align: center; }
.col > div { max-width: 1720px; }
.title-fa { font-size: 120px; font-weight: 700; }
.title-et { font-size: 80px; font-weight: 700; }
.title-sub { font-size: 52px; color: #555; }
.t-et { font-size: 76px; font-weight: 700; line-height: 1.3; }
.t-pron { font-size: 54px; line-height: 1.5; }
.t-fa { font-size: 60px; line-height: 1.5; }
.t-en { font-size: 50px; line-height: 1.4; }
.g-title { font-size: 60px; font-weight: 700; color: #1b3a5e; }
.g-formula { font-size: 44px; line-height: 1.55; background: #f1f6fb; border-radius: 24px; padding: 18px 40px; }
.g-et { font-size: 80px; font-weight: 700; }
.g-pron { font-size: 50px; }
.g-fa { font-size: 56px; }
.e-line { font-size: 54px; line-height: 1.7; text-align: right; }
`;

function body(s) {
  const counter = s.counter ? `<div class="counter">${esc(s.counter)}</div>` : '';
  const tag = s.tag ? `<div class="tag">${esc(s.tag)}</div>` : '';
  if (s.type === 'word') {
    return `${counter}${tag}<div class="pic"><span class="emoji">${esc(s.emoji)}</span></div>
      <div class="fit w-et" lang="et">${esc(s.et)}</div>
      <div class="fit pron w-pron">${esc(s.pron)}</div>
      <div class="fit fa w-fa">${esc(s.fa)}</div>
      ${s.en ? `<div class="fit en w-en">${esc(s.en)}</div>` : ''}
      <div class="fit s-et" lang="et">${esc(s.sent_et)}</div>
      <div class="fit pron s-pron">${esc(s.sent_pron)}</div>
      <div class="fit fa s-fa">${esc(s.sent_fa)}</div>
      ${s.sent_en ? `<div class="fit en s-en">${esc(s.sent_en)}</div>` : ''}`;
  }
  let inner;
  if (s.type === 'title') {
    inner = `<div class="fa title-fa">${rich(s.title_fa)}</div><div class="et title-et">${esc(s.title_et || '')}</div>
      <div class="fa title-sub">${rich(s.sub_fa || '')}</div>`;
  } else if (s.type === 'text') {
    inner = `<div class="et t-et">${esc(s.et)}</div><div class="pron t-pron">${esc(s.pron)}</div><div class="fa t-fa">${esc(s.fa)}</div>`
      + (s.en ? `<div class="en t-en">${esc(s.en)}</div>` : '');
  } else if (s.type === 'grammar') {
    inner = `<div class="fa g-title">${rich(s.title_fa)}</div>
      <div class="fa g-formula">${s.formula_fa.map((l) => `<div>${rich(l)}</div>`).join('')}</div>
      <div class="et g-et">${esc(s.et)}</div><div class="pron g-pron">${esc(s.pron)}</div><div class="fa g-fa">${esc(s.fa)}</div>`;
  } else if (s.type === 'explain') {
    inner = `<div class="fa g-title">${rich(s.title_fa)}</div>` + s.lines.map((l) => `<div class="fa e-line">${rich(l)}</div>`).join('');
  } else {
    throw new Error('unknown slide type ' + s.type);
  }
  return `${counter}${tag}<div class="col">${inner}</div>`;
}

async function fit(page) {
  return page.evaluate(() => {
    const issues = [];
    for (const el of document.querySelectorAll('.fit')) {
      const r = document.createRange();
      r.selectNodeContents(el);
      let size = parseFloat(getComputedStyle(el).fontSize);
      while (r.getBoundingClientRect().width > 1780 && size > 10) { size -= 2; el.style.fontSize = size + 'px'; }
    }
    const col = document.querySelector('.col');
    if (col) {
      const kids = [...col.children];
      let scale = 1;
      const base = kids.map((k) => parseFloat(getComputedStyle(k).fontSize));
      while (col.scrollHeight > col.clientHeight + 1 && scale > 0.4) {
        scale -= 0.04;
        kids.forEach((k, i) => { k.style.fontSize = (base[i] * scale) + 'px'; });
      }
      if (col.scrollHeight > col.clientHeight + 1) issues.push('column overflow');
    }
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
    fs.writeFileSync(file, `<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${body(s)}</body></html>`);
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

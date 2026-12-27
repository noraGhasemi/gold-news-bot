// Screenshot every page of a built lesson deck (phone-sized portrait), one PNG per page.
// Usage: node deck_shots.js <deck index.html> <out dir> <page count>
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

(async () => {
  const [file, outDir, count] = process.argv.slice(2);
  const n = parseInt(count, 10);
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 430, height: 900 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  // audio is added to the video separately; keep the page silent and fast
  await ctx.addInitScript(() => { HTMLMediaElement.prototype.play = function () { return Promise.resolve(); }; });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://' + path.resolve(file));
  await page.waitForTimeout(1500);
  await page.click('#go');
  await page.waitForTimeout(400);
  for (let i = 0; i < n; i++) {
    const want = `${i + 1} / ${n}`;
    await page.waitForFunction(w => document.getElementById('count').textContent.trim() === w, want, { timeout: 5000 });
    await page.waitForTimeout(250);
    const base = path.join(outDir, `p${String(i + 1).padStart(3, '0')}`);
    await page.screenshot({ path: `${base}.png` });
    // the video must show the word being read: one shot per word row, that row highlighted at the top;
    // a page taller than the screen (explanations) also gets a shot of its lower part
    const info = await page.evaluate(i => {
      const pg = document.querySelectorAll('.track > .page')[i];
      return { rows: pg.querySelectorAll('.gr[data-r]').length, sh: pg.scrollHeight, ch: pg.clientHeight };
    }, i);
    for (let r = 0; r < info.rows; r++) {
      await page.evaluate(([i, r]) => {
        const pg = document.querySelectorAll('.track > .page')[i];
        pg.querySelectorAll('.gr.on').forEach(e => e.classList.remove('on'));
        const el = pg.querySelector(`.gr[data-r="${r}"]`);
        el.classList.add('on');
        pg.scrollTop += el.getBoundingClientRect().top - pg.getBoundingClientRect().top - 8;
      }, [i, r]);
      await page.waitForTimeout(120);
      await page.screenshot({ path: `${base}_r${String(r).padStart(2, '0')}.png` });
    }
    if (!info.rows && info.sh > info.ch + 40) {
      await page.evaluate(i => { const pg = document.querySelectorAll('.track > .page')[i]; pg.scrollTop = pg.scrollHeight; }, i);
      await page.waitForTimeout(120);
      await page.screenshot({ path: `${base}_end.png` });
      fs.writeFileSync(`${base}_end.json`, JSON.stringify(info));
    }
    await page.evaluate(i => { const pg = document.querySelectorAll('.track > .page')[i];
      pg.querySelectorAll('.gr.on').forEach(e => e.classList.remove('on')); pg.scrollTop = 0; }, i);
    if (i < n - 1) await page.click('#next');
  }
  await browser.close();
  if (errors.length) { console.error('page errors:', errors.slice(0, 5)); process.exit(1); }
  console.log(`${n} pages captured`);
})();

// Screenshot every page of a built lesson deck (phone-sized portrait), one PNG per page.
// Usage: node deck_shots.js <deck index.html> <out dir> <page count>
const { chromium } = require('playwright');
const path = require('path');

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
    await page.screenshot({ path: path.join(outDir, `p${String(i + 1).padStart(3, '0')}.png`) });
    if (i < n - 1) await page.click('#next');
  }
  await browser.close();
  if (errors.length) { console.error('page errors:', errors.slice(0, 5)); process.exit(1); }
  console.log(`${n} pages captured`);
})();

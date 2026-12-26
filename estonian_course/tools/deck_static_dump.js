// Renders the scripted offline deck once in Chromium and prints its CSS and the finished HTML of every page,
// so tools/static_deck.py can write a copy that needs no JavaScript.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  await p.goto('file://' + process.argv[2]);
  await p.waitForTimeout(1500);
  const out = await p.evaluate(() => ({
    css: [...document.querySelectorAll('style')].map(s => s.textContent).join('\n'),
    pages: [...document.querySelectorAll('#track > section.page')].map(s => {
      s.querySelectorAll('[style]').forEach(e => e.style.removeProperty('zoom'));
      s.querySelectorAll('.on,.cur').forEach(e => e.classList.remove('on', 'cur'));
      return s.innerHTML;
    }),
  }));
  require('fs').writeFileSync(process.argv[3], JSON.stringify(out));
  await b.close();
})();

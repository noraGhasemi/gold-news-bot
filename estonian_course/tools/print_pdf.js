// Print an HTML file to PDF with Chromium (A4, backgrounds on).
// Usage: node print_pdf.js <in.html> <out.pdf>
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.resolve(process.argv[2]));
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: process.argv[3], format: 'A4', printBackground: true, preferCSSPageSize: true });
  await browser.close();
  console.log('pdf written', process.argv[3]);
})();

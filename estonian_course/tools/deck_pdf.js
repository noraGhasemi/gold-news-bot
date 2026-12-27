// Print the script-free slide files (tundNN_slides*.html) as one slide per PDF page:
// each word card and each explanation starts a new page; audio and navigation are left out,
// each verb/pronoun table is shown open once, where it first appears (later copies are dropped), and the self-check quiz gets its answers on separate pages at the end.
// usage: node deck_pdf.js out_dir ui.json part1.html [part2.html ...]
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [outDir, uiPath, ...parts] = process.argv.slice(2);
  const ui = JSON.parse(fs.readFileSync(uiPath, 'utf8'));
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 440, height: 900 } });
  const p = await ctx.newPage();
  const outs = [];
  let seen = [];
  for (let k = 0; k < parts.length; k++) {
    const html = fs.readFileSync(parts[k], 'utf8').replace(/<audio[^>]*><\/audio>/g, '');
    const tmp = `${outDir}/print_${k}.html`;
    fs.writeFileSync(tmp, html);
    await p.goto('file://' + tmp, { waitUntil: 'networkidle' });
    await p.addStyleTag({ content: `
      @page { size: 440px 900px; margin: 0 }
      html, body { background: var(--bg) }
      .nav, .snav, .hint, audio { display: none !important }
      .sp { display: block !important; min-height: 0 !important; break-before: page }
      .sp:first-of-type { break-before: auto }
      .sp .page { display: block !important }
      .gr ~ .gr, .card ~ .card { break-before: page }
      .bdc, tr { break-inside: avoid }
      .sq .ans { display: none }
      .sq details { break-inside: avoid }
      .key { break-before: page; direction: rtl; max-width: 760px; margin: 0 auto; padding: 16px }
      .key ol { direction: ltr; text-align: left; font-size: 20px; line-height: 1.7; padding-left: 40px }
    ` });
    seen = await p.evaluate(([ui, seen]) => {
      const known = new Set(seen);
      document.querySelectorAll('details.bdt').forEach(d => {
        const head = d.querySelector('summary').textContent.trim();
        if (known.has(head)) d.remove(); else { known.add(head); d.open = true; }
      });
      document.querySelectorAll('details').forEach(d => { d.open = true; });
      seen = [...known];
      const sq = document.querySelector('.sq');
      if (!sq) return seen;
      const hint = sq.querySelector('p.fa');
      if (hint) hint.textContent = ui.pdf_quiz_hint;
      const key = document.createElement('div');
      key.className = 'key';
      const h = document.createElement('div');
      h.className = 'gt fa';
      h.textContent = ui.pdf_answers;
      const ol = document.createElement('ol');
      sq.querySelectorAll('.ans .et').forEach(e => {
        const li = document.createElement('li');
        li.className = 'et';
        li.textContent = e.textContent;
        ol.appendChild(li);
      });
      key.append(h, ol);
      sq.closest('.sp').after(key);
      return seen;
    }, [ui, seen]);
    await p.evaluate(() => document.fonts.ready);
    const out = `${outDir}/part_${k}.pdf`;
    await p.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
    outs.push(out);
    fs.unlinkSync(tmp);
  }
  console.log(JSON.stringify(outs));
  await b.close();
})();

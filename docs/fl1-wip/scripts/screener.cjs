const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/screener');
  await p.getByRole('button', { name: 'Add row' }).first().click();
  await p.screenshot({ path: 'b-screener.png' });
  const row = p.getByRole('group', { name: 'Row 1.1' });
  console.log(JSON.stringify(await row.evaluate((el) => [...el.querySelectorAll('select,input,button,label')].map((x) => { const r = x.getBoundingClientRect(); return [x.tagName, x.getAttribute('aria-label') ?? x.textContent.slice(0, 20), Math.round(r.left), Math.round(r.top), Math.round(r.width)]; }))));
  await p.getByRole('button', { name: 'Watch this screen' }).click(); await p.waitForTimeout(700);
  await p.screenshot({ path: 'b-watcher.png' });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 600)); process.exit(1); });

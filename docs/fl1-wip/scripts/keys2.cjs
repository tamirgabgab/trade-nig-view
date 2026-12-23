const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart');
  await p.waitForSelector('tr[data-symbol=AAPL]');
  const act = () => p.evaluate(() => { const e = document.activeElement; return e.tagName + ' ' + (e.getAttribute('aria-label') ?? e.getAttribute('data-symbol') ?? e.textContent.slice(0, 20)).slice(0, 60); });
  const sym = () => p.evaluate(() => document.querySelector('tr[aria-current=true]')?.dataset.symbol);
  const hit = await p.evaluate(() => { const e = document.elementFromPoint(560, 330); return [e.tagName, e.className?.toString().slice(0, 40), e.closest('[tabindex]')?.outerHTML.slice(0, 160)]; });
  console.log('element under the chart point:', JSON.stringify(hit));
  await p.mouse.click(560, 330); await p.waitForTimeout(150);
  console.log('focus after a chart click:', await act());
  // What Space does when a toolbar button has the focus (after clicking it)
  const btn = p.getByRole('button', { name: /^(Weekly|1W|W|Week)/ }).first();
  const w = p.locator('header button', { hasText: /^W$/ }).first();
  await w.click().catch(() => console.log('no W button')); await p.waitForTimeout(400);
  console.log('focus after clicking W:', await act(), 'pressed', await w.getAttribute('aria-pressed'));
  await p.keyboard.press('Space'); await p.waitForTimeout(300);
  console.log('Space then:', await act(), await sym());
  await p.mouse.click(560, 330); await p.waitForTimeout(150); console.log('focus after clicking the chart again:', await act());
  // a watchlist row has the focus after its click; then the chart is clicked
  await p.locator('tr[data-symbol=NVDA]').click(); await p.mouse.click(560, 330); await p.waitForTimeout(150); console.log('row click, then chart click ->', await act());
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart');
  await p.waitForSelector('tr[data-symbol=AAPL]');
  const act = () => p.evaluate(() => { const e = document.activeElement; return e.tagName + '/' + (e.getAttribute('role') ?? e.type ?? '') + ' «' + (e.getAttribute('aria-label') ?? e.getAttribute('data-symbol') ?? e.textContent.trim().slice(0, 20)).slice(0, 60) + '»'; });
  const bar = await p.evaluate(() => [...document.querySelectorAll('*')].filter((e) => e.childElementCount === 0 && e.textContent === 'W').map((e) => e.tagName + '|' + (e.closest('button,label,[role]')?.outerHTML.slice(0, 200) ?? '')));
  console.log(bar.slice(0, 3));
  const box = await p.evaluate(() => { const e = [...document.querySelectorAll('*')].find((x) => x.childElementCount === 0 && x.textContent.trim() === 'W' && x.getBoundingClientRect().width > 0); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
  await p.mouse.click(...box); await p.waitForTimeout(400);
  console.log('after clicking the W interval:', await act());
  await p.keyboard.press('Space'); await p.waitForTimeout(200); console.log('Space there keeps the focus on it:', await act());
  await p.mouse.click(560, 330); await p.waitForTimeout(100); console.log('then a chart click:', await act());
  await p.locator('tr[data-symbol=NVDA]').click(); console.log('row click:', await act());
  await p.mouse.click(560, 330); await p.waitForTimeout(100); console.log('row, then chart click:', await act());
  console.log('page scrolls:', await p.evaluate(() => document.scrollingElement.scrollHeight > innerHeight));
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

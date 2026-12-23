const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart');
  const act = () => p.evaluate(() => { const e = document.activeElement; return e.tagName + ' ' + (e.getAttribute('aria-label') ?? e.getAttribute('data-symbol') ?? e.className).slice(0, 60); });
  const sym = () => p.evaluate(() => document.querySelector('tr[aria-current=true]')?.dataset.symbol);
  console.log('load focus:', await act(), 'symbol', await sym());
  await p.locator('canvas').first().click({ position: { x: 300, y: 200 } }).catch((e) => console.log('canvas click', String(e).slice(0, 100)));
  console.log('after chart click:', await act());
  await p.keyboard.press('Space'); await p.waitForTimeout(200); console.log('Space on chart -> symbol', await sym(), await act());
  await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200); console.log('ArrowDown on chart -> symbol', await sym(), await act());
  await p.locator('tr[data-symbol=NVDA]').click(); await p.waitForTimeout(300); console.log('row click ->', await sym(), '| focus', await act());
  await p.keyboard.press('ArrowDown'); await p.waitForTimeout(300); console.log('ArrowDown on row ->', await sym(), '| focus', await act());
  await p.keyboard.press('Space'); await p.waitForTimeout(300); console.log('Space on row ->', await sym(), '| focus', await act());
  await p.keyboard.press('j'); await p.waitForTimeout(400); console.log('j opens:', await p.evaluate(() => document.querySelector('[role=dialog]')?.getAttribute('aria-label') ?? document.querySelector('[role=dialog] h2')?.textContent));
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

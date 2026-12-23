const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/today', { dpr: 2 });
  await p.waitForTimeout(1200);
  await p.screenshot({ path: 'today.png' });
  console.log((await p.locator('section, article').evaluateAll((els) => els.map((e) => e.getAttribute('aria-label') + ':' + e.textContent.slice(0, 90)))).join('\n'));
  await p.goto('http://127.0.0.1:8021/#/chart'); await p.waitForTimeout(1500);
  const row = p.locator('tr[data-symbol=NVDA]').first();
  await row.click({ button: 'right' }); await p.waitForTimeout(300);
  await p.screenshot({ path: 'menu-now.png', clip: { x: 1000, y: 0, width: 440, height: 640 } });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

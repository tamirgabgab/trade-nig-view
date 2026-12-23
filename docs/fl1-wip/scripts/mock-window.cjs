const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart', { dpr: 2, w: 1200, h: 520 });
  await p.waitForTimeout(1500); await p.screenshot({ path: 'v2/win-app.png' });
  await p.goto('http://127.0.0.1:8021/#/portfolio'); await p.waitForTimeout(1500); await p.screenshot({ path: 'v2/win-port.png' });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

// node closeups.cjs <port> <outdir>: the same screens before and after the round, at 1440, 1280 and 960.
const { chromium } = require('playwright');
const fs = require('node:fs');
const [port, out] = process.argv.slice(2);
const URL = `http://127.0.0.1:${port}`;
fs.mkdirSync(out, { recursive: true });
const shot = async (name, fn) => { try { await fn(); } catch (e) { console.log('FAIL', name, String(e).split('\n')[0].slice(0, 160)); } };
(async () => {
  const b = await chromium.launch();
  for (const [w, h] of [[1440, 900], [1280, 800], [960, 800]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    p.setDefaultTimeout(8000);
    p.on('pageerror', (e) => console.log('pageerror', w, e.message.slice(0, 200)));
    const go = async (hash) => { await p.goto(URL + '/' + hash); await p.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(500); };
    const save = (name) => p.screenshot({ path: `${out}/${name}-${w}.png` });
    await shot('today', async () => { await go('#/today'); await save('today'); });
    await shot('today-menu', async () => { await p.locator('button', { hasText: 'NVDA' }).first().click({ button: 'right' }); await p.waitForTimeout(300); await save('today-menu'); await p.keyboard.press('Escape'); });
    await shot('markets', async () => { await go('#/markets'); await save('markets'); });
    await shot('sectors-residuals', async () => { await go('#/sectors/residuals'); await save('sectors-residuals'); });
    await shot('sectors-etf', async () => { await go('#/sectors/etf-lab'); await save('sectors-etf'); await p.getByRole('columnheader', { name: /Deflated|Tracking error/ }).first().hover(); await p.waitForTimeout(600); await save('sectors-etf-term'); });
    await shot('sectors-rotation', async () => { await go('#/sectors/rotation'); await save('sectors-rotation'); });
    await shot('screener', async () => { await go('#/screener'); await p.getByRole('button', { name: 'Add row' }).first().click(); await save('screener'); });
    await shot('watcher', async () => { await p.getByRole('button', { name: 'Watch this screen' }).click(); await p.waitForTimeout(600); await save('watcher'); await p.keyboard.press('Escape'); await p.waitForTimeout(300); });
    await shot('screener-run', async () => { await p.getByRole('button', { name: 'Run screen' }).click(); await p.waitForTimeout(2500); await save('screener-run'); });
    await shot('board', async () => { await go('#/board'); await save('board'); });
    await shot('portfolio', async () => { await go('#/portfolio'); await save('portfolio'); });
    await shot('agents', async () => { await go('#/agents'); await save('agents'); });
    await shot('chart', async () => { await go('#/chart'); await save('chart'); console.log(w, 'title:', await p.title()); });
    await shot('watchlist-menu', async () => { await p.locator('tr[data-symbol]').nth(1).click({ button: 'right' }); await p.waitForTimeout(300); await save('watchlist-menu'); await p.keyboard.press('Escape'); });
    await shot('palette', async () => { await p.keyboard.press('Control+k'); await p.waitForTimeout(500); await save('palette'); await p.keyboard.press('Escape'); });
    await shot('settings', async () => { await p.getByRole('button', { name: /^Settings/ }).first().click(); await p.waitForTimeout(700); await save('settings'); await p.getByRole('tab', { name: 'Quant' }).click(); await p.waitForTimeout(300); await save('settings-quant'); await p.keyboard.press('Escape'); });
    await ctx.close();
  }
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 600)); process.exit(1); });

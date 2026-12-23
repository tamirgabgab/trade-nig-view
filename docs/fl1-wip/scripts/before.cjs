const { chromium } = require('playwright');
const URL = 'http://127.0.0.1:8021';
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  await p.goto(URL + '/screener'); await p.waitForTimeout(2500);
  console.log('url', p.url());
  await p.getByRole('button', { name: 'Add row' }).first().click();
  await p.waitForTimeout(300);
  await p.screenshot({ path: 'b-screener.png' });
  // the watcher form
  await p.getByRole('button', { name: 'Watch this screen' }).click(); await p.waitForTimeout(800);
  await p.screenshot({ path: 'b-watcher.png' });
  await p.keyboard.press('Escape');
  await p.goto(URL + '/research'); await p.waitForTimeout(2500); console.log('url', p.url());
  await p.screenshot({ path: 'b-sectors.png' });
  await p.goto(URL + '/'); await p.waitForTimeout(2500);
  await p.getByRole('button', { name: /^Settings/ }).first().click(); await p.waitForTimeout(700);
  await p.screenshot({ path: 'b-settings.png' });
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });

const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart');
  await p.getByRole('button', { name: /Settings/ }).first().click(); await p.waitForTimeout(600);
  await p.screenshot({ path: 'b-settings.png' });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 600)); process.exit(1); });

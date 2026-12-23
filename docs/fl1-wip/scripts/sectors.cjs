const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/sectors/returns');
  await p.screenshot({ path: 'b-sectors.png' });
  console.log(JSON.stringify(await p.getByRole('tab').evaluateAll((els) => els.map((x) => { const r = x.getBoundingClientRect(); return [x.textContent, Math.round(r.left), Math.round(r.width)]; }))));
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 600)); process.exit(1); });

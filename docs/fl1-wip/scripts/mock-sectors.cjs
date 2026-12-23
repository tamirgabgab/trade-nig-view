const { open } = require('./lib.cjs');
const GROUPS = [
  ['Market', ['returns', 'map', 'strength', 'correlation', 'rotation', 'breadth']],
  ['Models', ['residuals', 'portfolio', 'etfs', 'relations']],
  ['Data', ['universe', 'events']],
  ['Agent', ['agent']],
];
(async () => {
  const clip = { x: 0, y: 36, width: 1440, height: 46 };
  const { b, p } = await open('#/sectors/returns', { dpr: 2 });
  await p.screenshot({ path: 'sec-before.png', clip });
  const variant = async (kind) => {
    await p.reload(); await p.waitForSelector('[role=tablist][aria-label="Sector research"]'); await p.waitForTimeout(700);
    await p.evaluate(([groups, kind]) => {
      const list = document.querySelector('[role=tablist][aria-label="Sector research"]');
      groups.forEach(([name, ids], g) => {
        if (g > 0) {
          const s = document.createElement('span');
          s.style.cssText = 'flex:none;width:1px;height:18px;margin:auto 6px;background:var(--color-border-strong, var(--color-border))';
          list.append(s);
        }
        if (kind === 'names' && ids.length > 1) {
          const n = document.createElement('span'); n.textContent = name;
          n.style.cssText = 'flex:none;align-self:center;font-size:var(--text-caption);font-weight:600;color:var(--color-text-muted);opacity:.7;padding:0 2px';
          list.append(n);
        }
        for (const id of ids) list.append(document.getElementById('research-tab-' + id));
      });
    }, [GROUPS, kind]);
    await p.waitForTimeout(150);
    await p.screenshot({ path: `sec-${kind}.png`, clip });
    console.log(kind, await p.evaluate(() => { const l = document.querySelector('[role=tablist][aria-label="Sector research"]'); return [l.scrollWidth, l.clientWidth]; }));
  };
  await variant('lines'); await variant('names');
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

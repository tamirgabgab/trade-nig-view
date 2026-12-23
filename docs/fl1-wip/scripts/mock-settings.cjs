const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart', { dpr: 2 });
  await p.getByRole('button', { name: /Settings/ }).first().click(); await p.waitForTimeout(500);
  const dlg = p.getByRole('dialog', { name: 'Settings' });
  await dlg.screenshot({ path: 'set-before.png' });
  await p.evaluate(() => {
    const list = document.querySelector('[role=tablist][aria-label="Settings sections"]');
    const tab = (id) => document.getElementById('settings-tab-' + id);
    // The order of today, cut into runs: nothing moves.
    const GROUPS = [
      [null, ['general']],
      ['Look', ['appearance', 'chart', 'numbers', 'dates', 'currency']],
      ['Analysis', ['day-trading', 'market-data', 'calculations', 'backtests', 'quant']],
      ['Money', ['planner', 'equity', 'portfolio', 'tax']],
      ['Agents', ['agents', 'claude']],
      ['App', ['notifications', 'tools', 'my-defaults', 'storage', 'privacy', 'about']],
    ];
    const changed = new Set(['appearance', 'day-trading', 'claude']);
    for (const [name, ids] of GROUPS) {
      if (name) {
        const h = document.createElement('div');
        h.textContent = name;
        h.style.cssText = 'margin-top:8px;padding:2px 8px;color:var(--color-text-muted);font-size:var(--text-caption);font-weight:600;opacity:.85';
        list.append(h);
      }
      for (const id of ids) {
        const t = tab(id);
        t.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:4px';
        if (changed.has(id)) {
          const dot = document.createElement('span');
          dot.style.cssText = 'width:6px;height:6px;border-radius:50%;background:var(--color-accent-text);flex:none';
          t.append(dot);
        }
        list.append(t);
      }
    }
    list.scrollTop = 0;
    // "Changed only" beside the search
    const search = document.querySelector('input[aria-label="Search settings"]');
    const box = search.parentElement; box.style.cssText = 'display:flex;gap:12px;align-items:center';
    const l = document.createElement('label'); l.style.cssText = 'display:inline-flex;gap:6px;align-items:center;white-space:nowrap';
    l.innerHTML = '<input type="checkbox" style="width:auto"> Changed only'; box.append(l);
  });
  await p.waitForTimeout(150);
  await dlg.screenshot({ path: 'set-after.png' });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

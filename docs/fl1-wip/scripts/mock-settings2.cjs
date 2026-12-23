const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/chart', { dpr: 2 });
  await p.getByRole('button', { name: /Settings/ }).first().click(); await p.waitForTimeout(500);
  const dlg = p.getByRole('dialog', { name: 'Settings' });
  await dlg.screenshot({ path: 'v2/set-before.png' });
  await p.evaluate(() => {
    const list = document.querySelector('[role=tablist][aria-label="Settings sections"]');
    const tab = (id) => document.getElementById('settings-tab-' + id);
    // The order of today, cut into runs: nothing moves.
    const GROUPS = [
      [null, ['general']],
      ['Display', ['appearance', 'chart', 'numbers', 'dates', 'currency']],
      ['Data & analysis', ['day-trading', 'market-data', 'calculations', 'backtests', 'quant']],
      ['Money', ['planner', 'equity', 'portfolio', 'tax']],
      ['Automation', ['agents', 'claude', 'notifications']],
      ['Defaults & app', ['tools', 'my-defaults', 'storage', 'privacy', 'about']],
    ];
    const changed = new Set(['appearance', 'chart', 'tax', 'notifications']);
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
  await dlg.screenshot({ path: 'v2/set-after.png' });
  // The list "Changed only" would show: names with their section, a Reset each
  await p.evaluate(() => {
    document.querySelector('[role=dialog] input[type=checkbox]:not([id])');
    const boxes = [...document.querySelectorAll('[role=dialog] label')].filter((l) => l.textContent.trim() === 'Changed only');
    boxes[0].querySelector('input').checked = true;
    const panel = document.querySelector('[role=dialog] [role=tabpanel]');
    const rows = [['Theme', 'Appearance'], ['Text size', 'Appearance'], ['Small chart', 'Chart'], ['Gains tax', 'Tax'], ['Channels', 'Notifications']];
    panel.innerHTML = '<p style="margin:0 0 8px;color:var(--color-text-muted);font-size:var(--text-small)">5 settings differ from the app’s defaults.</p>' + rows.map(([n, s]) => `<div style="display:flex;align-items:center;gap:12px;padding:7px 0;border-top:1px solid var(--color-border)"><span style="flex:1">${n} <span style="color:var(--color-text-muted)">· ${s}</span></span><span style="padding:3px 10px;border:1px solid var(--color-border-strong,var(--color-border));border-radius:4px;font-size:var(--text-small)">Reset</span></div>`).join('');
  });
  await p.waitForTimeout(100);
  await dlg.screenshot({ path: 'v2/set-changed.png' });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

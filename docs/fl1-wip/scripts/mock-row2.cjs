const { open } = require('./lib.cjs');
// Mock-up only: the after state is CSS put on the running page, nothing in the repo changes.
const CSS = `
  [role=group][aria-label^="Row "]{display:flex!important;flex-wrap:nowrap!important;align-items:flex-start!important;gap:4px!important;padding-block:4px}
  [role=group][aria-label^="Row "]+[role=group][aria-label^="Row "]{border-top:1px solid var(--color-border)}
  [role=group][aria-label^="Row "]>.mock-fields{display:flex;flex-wrap:wrap;gap:4px;align-items:center;flex:1;min-width:0}
  [role=group][aria-label^="Row "] select{field-sizing:content;min-width:0;max-width:34ch;text-overflow:ellipsis}
  [role=group][aria-label^="Row "]>button{flex:none}
  .mock-until{display:inline-flex;align-items:center;gap:4px}
`;
const apply = async (p) => {
  await p.addStyleTag({ content: CSS });
  await p.evaluate(() => {
    for (const row of document.querySelectorAll('[role=group][aria-label^="Row "]')) {
      if (row.querySelector('.mock-fields')) continue;
      const x = row.lastElementChild;
      const box = document.createElement('div'); box.className = 'mock-fields';
      while (row.firstElementChild !== x) box.append(row.firstElementChild);
      row.prepend(box);
      const cb = row.querySelector('input[type=checkbox][aria-label$=": until"]');
      if (cb) { const l = cb.closest('label'); const u = document.createElement('span'); u.className = 'mock-until'; const n = l.nextElementSibling; l.before(u); u.append(l); if (cb.checked && n) u.append(n); }
      for (const l of row.querySelectorAll('label')) {
        const box = l.querySelector('input[type=checkbox]'); if (!box || !/until$/.test(box.getAttribute('aria-label') ?? '')) continue;
        for (const n of l.childNodes) if (n.nodeType === 3 && n.data.trim() === 'until') n.data = box.checked ? 'stays true until ' : 'stays true until…';
        if (!box.checked) for (const n of [...l.childNodes]) if (n.nodeType === 3 && /^[<>]$/.test(n.data.trim())) n.data = '';
      }
    }
  });
};
(async () => {
  const { b, p } = await open('#/screener', { dpr: 2 });
  await p.getByRole('button', { name: 'Add row' }).first().click();
  const left = p.getByLabel('Row 1.2: left', { exact: true });
  const rsi = await left.locator('option').evaluateAll((o) => o.find((x) => /^RSI · /.test(x.textContent))?.value);
  await left.selectOption(rsi);
  const second = p.getByRole('group', { name: 'Row 1.2', exact: true });
  await second.getByLabel('Value', { exact: true }).fill('70');
  await p.keyboard.press('Tab');
  await p.getByLabel('Row 1.2: until', { exact: true }).check();
  await p.getByLabel('Row 1.2: until value', { exact: true }).fill('63'); await p.keyboard.press('Tab');
  await p.waitForTimeout(200);
  const clip = { x: 0, y: 36, width: 1440, height: 330 };
  await p.evaluate(() => document.activeElement.blur()); await p.mouse.move(700, 800); await p.waitForTimeout(150);
  await p.screenshot({ path: 'v2/row-before.png', clip });
  await p.getByRole('button', { name: 'Watch this screen' }).click(); await p.waitForTimeout(500);
  const dlg = p.getByRole('dialog');
  await dlg.screenshot({ path: 'v2/watch-before.png' });
  await apply(p); await p.waitForTimeout(200);
  await dlg.screenshot({ path: 'v2/watch-after.png' });
  await p.keyboard.press('Escape'); await p.waitForTimeout(500);
  await apply(p); await p.evaluate(() => document.activeElement.blur()); await p.mouse.move(700, 800); await p.waitForTimeout(250);
  await p.screenshot({ path: 'v2/row-after.png', clip });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

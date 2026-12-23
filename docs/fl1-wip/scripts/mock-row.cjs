const { open } = require('./lib.cjs');
// Mock-up only: the after state is CSS put on the running page, nothing in the repo changes.
const CSS = `
  [role=group][aria-label^="Row "]{flex-wrap:nowrap!important;align-items:flex-start!important;gap:4px!important}
  [role=group][aria-label^="Row "]>.mock-fields{display:flex;flex-wrap:wrap;gap:4px;align-items:center;flex:1;min-width:0}
  [role=group][aria-label^="Row "] select{field-sizing:content;max-width:100%}
  [role=group][aria-label^="Row "]>button{flex:none}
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
      for (const l of row.querySelectorAll('label')) for (const n of l.childNodes)
        if (n.nodeType === 3 && n.data.trim() === 'until') n.data = 'hold until ';
    }
  });
};
(async () => {
  const { b, p } = await open('#/screener', { dpr: 2 });
  await p.getByRole('button', { name: 'Add row' }).first().click();
  const left = p.getByLabel('Row 1.2: left', { exact: true });
  const rsi = await left.locator('option').evaluateAll((o) => o.find((x) => /^RSI · /.test(x.textContent))?.value);
  await left.selectOption(rsi);
  await p.waitForTimeout(200);
  const clip = { x: 0, y: 36, width: 1440, height: 330 };
  await p.screenshot({ path: 'row-before.png', clip });
  await p.getByRole('button', { name: 'Watch this screen' }).click(); await p.waitForTimeout(500);
  const dlg = p.getByRole('dialog');
  await dlg.screenshot({ path: 'watch-before.png' });
  await apply(p); await p.waitForTimeout(200);
  await dlg.screenshot({ path: 'watch-after.png' });
  await p.keyboard.press('Escape'); await p.waitForTimeout(500);
  await apply(p); await p.evaluate(() => document.activeElement.blur());
  await p.screenshot({ path: 'row-after.png', clip });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

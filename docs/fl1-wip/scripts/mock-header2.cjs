const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/screener', { dpr: 2 });
  const clip = { x: 0, y: 36, width: 1440, height: 46 };
  await p.screenshot({ path: 'v2/hdr-before0.png', clip });
  // a saved screen in this throwaway server's data
  await p.getByLabel('Screen name').fill('Momentum');
  await p.getByRole('button', { name: 'Save screen' }).click(); await p.waitForTimeout(700);
  await p.mouse.click(700, 700); await p.waitForTimeout(6000);
  await p.screenshot({ path: 'v2/hdr-before.png', clip });
  await p.getByLabel('Screen name').fill('Momentum 52w'); await p.mouse.click(700, 700);
  await p.evaluate(() => {
    const btn = (t) => [...document.querySelectorAll('section[aria-label=Screener] header button')].find((x) => x.textContent.trim() === t);
    btn('Rename').remove(); btn('Delete').remove();
    const watch = btn('Watch this screen'); const more = watch.cloneNode(false);
    more.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/></svg>';
    more.style.cssText = 'padding:4px 7px;border-color:transparent;background:var(--color-hover)';
    btn('Save screen').after(more);
    const r = more.getBoundingClientRect(); const m = document.createElement('div');
    m.style.cssText = `position:fixed;top:${r.bottom + 4}px;left:${r.left}px;width:270px;padding:4px;border:1px solid var(--color-border-strong,var(--color-border));border-radius:6px;background:var(--color-surface);box-shadow:0 8px 24px rgb(0 0 0/45%);z-index:99`;
    m.innerHTML = ['Rename to “Momentum 52w”', 'Delete “Momentum”'].map((t, i) => `<div style="padding:6px 8px;border-radius:4px;${i === 0 ? 'background:var(--color-hover)' : ''}">${t}</div>`).join('');
    document.body.append(m);
  });
  await p.waitForTimeout(150);
  await p.screenshot({ path: 'v2/hdr-after.png', clip: { ...clip, height: 124 } });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

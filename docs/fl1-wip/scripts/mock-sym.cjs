const { open } = require('./lib.cjs');
(async () => {
  const { b, p } = await open('#/today', { dpr: 2 });
  await p.waitForSelector('text=Movers'); await p.waitForTimeout(500);
  const quotes = await (await p.request.get('http://127.0.0.1:8021/api/quotes?symbols=' + encodeURIComponent('BTC-USD,MSFT,TEVA.TA,NVDA,XLK,TA35.TA,AAPL,SPY'))).json();
  const symbols = await (await p.request.get('http://127.0.0.1:8021/api/symbols')).json();
  const sparks = Object.fromEntries((quotes.quotes ?? quotes).map((q) => [q.symbol, q.spark]));
  const names = Object.fromEntries((symbols.symbols ?? symbols).map((s) => [s.symbol, [s.display, s.name]]));
  console.log(JSON.stringify(names['BTC-USD']), JSON.stringify(names['TA35.TA']), Object.entries(sparks).map(([k, v]) => k + ':' + (v?.length ?? 0)).join(' '));
  const box = p.locator('text=Movers').locator('xpath=ancestor::*[self::section or self::fieldset or self::div][1]').first();
  const card = await p.evaluateHandle(() => { const row = [...document.querySelectorAll('button')].find((x) => x.textContent.startsWith('BTC-USD')); let e = row; while (e && !/Movers/.test(e.textContent)) e = e.parentElement; return e; });
  const r0 = await card.boundingBox(); const clip = { x: r0.x - 8, y: r0.y - 8, width: r0.width + 16, height: r0.height + 16 };
  await p.screenshot({ path: 'mov-before.png', clip });
  await p.evaluate(([sparks, names]) => {
    for (const row of document.querySelectorAll('li button, ul button')) {
      const first = row.firstElementChild; const sym = first?.textContent;
      if (!(sym in sparks)) continue;
      const [display, name] = names[sym] ?? [sym, ''];
      first.innerHTML = `<span style="font-weight:600">${display}</span> <span style="color:var(--color-text-muted);font-size:var(--text-small)">${name}</span>`;
      const v = sparks[sym] ?? []; if (v.length < 2) continue;
      const lo = Math.min(...v), sp = Math.max(...v) - lo || 1;
      const pts = v.map((y, i) => `${((i / (v.length - 1)) * 48).toFixed(1)},${(15 - ((y - lo) / sp) * 14).toFixed(1)}`).join(' ');
      const s = document.createElement('span'); s.style.cssText = 'align-self:center;color:var(--color-text-muted)';
      s.innerHTML = `<svg width="48" height="16" viewBox="0 0 48 16" style="display:block;overflow:visible"><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linejoin="round"/></svg>`;
      first.after(s); const price = s.nextElementSibling; price.style.cssText = 'min-width:5rem;text-align:end';
    }
  }, [sparks, names]);
  await p.waitForTimeout(100);
  await p.screenshot({ path: 'mov-after.png', clip });
  // The symbol menu, over the TA35 row
  await p.evaluate(() => {
    const row = [...document.querySelectorAll('li button, ul button')].find((x) => x.textContent.startsWith('NVDA NVIDIA')); const r = row.getBoundingClientRect();
    row.style.background = 'var(--color-hover)';
    const items = [['Open on the chart', 'Enter'], ['Open in a new grid cell', ''], ['|'], ['Add to Default', ''], ['Create alert…', ''], ['Add note…', ''], ['|'], ['Copy ticker', 'NVDA']];
    const m = document.createElement('div');
    m.style.cssText = `position:fixed;top:${r.top + 22}px;left:${r.left + 60}px;width:230px;padding:4px;border:1px solid var(--color-border-strong,var(--color-border));border-radius:6px;background:var(--color-surface);box-shadow:0 8px 24px rgb(0 0 0/50%);z-index:99`;
    m.innerHTML = items.map(([t, k], i) => t === '|' ? '<div style="height:1px;background:var(--color-border);margin:4px 0"></div>' : `<div style="display:flex;justify-content:space-between;padding:6px 8px;border-radius:4px;${i === 0 ? 'background:var(--color-hover)' : ''}"><span>${t}</span><span style="color:var(--color-text-muted);font-size:var(--text-small)">${k}</span></div>`).join('');
    document.body.append(m);
  });
  await p.waitForTimeout(100);
  await p.evaluate(() => { for (const e of document.querySelectorAll('p')) if (/Nothing new in/.test(e.textContent)) e.style.visibility = 'hidden'; });
  await p.screenshot({ path: 'mov-menu.png', clip: { ...clip, height: clip.height + 130 } });
  await b.close();
})().catch((e) => { console.error(String(e).slice(0, 800)); process.exit(1); });

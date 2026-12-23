const { chromium } = require('playwright');
const URL = 'http://127.0.0.1:8021';
exports.URL = URL;
exports.open = async (hash = '', opts = {}) => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: opts.w ?? 1440, height: opts.h ?? 900 }, deviceScaleFactor: opts.dpr ?? 1 });
  const p = await ctx.newPage();
  p.setDefaultTimeout(6000);
  p.on('pageerror', (e) => console.log('pageerror', e.message));
  await p.goto(URL + '/' + hash);
  await p.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  return { b, ctx, p };
};

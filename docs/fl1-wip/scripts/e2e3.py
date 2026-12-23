E = '/home/user/trade-nig-view/frontend/e2e/'
p = E + 'multichart.spec.ts'; s = open(p, encoding='utf-8').read()
a = "test('the time span syncs: chart 2 follows chart 1 back in time', async ({ page }) => {\n"
assert s.count(a) == 1
s = s.replace(a, """test('a symbol from the watchlist beside the chart, then in the other chart', async ({ page }) => {
  // FL1 (ADR 0245): the symbol menu, with one chart shown and with two.
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
  const row = (symbol: string) => page.locator(`tr[data-symbol="${symbol}"]`);
  const pick = (name: string) => page.getByRole('menuitem', { name, exact: true }).click();
  await row('NVDA').click({ button: 'right' });
  await pick('Open beside the chart');
  await expect(charts(page)).toHaveCount(2);
  await expect(legend(page, 1)).toContainText('AAPL · 1D');
  await expect(legend(page, 2)).toContainText('NVDA · 1D');
  await expect(chart(page, 2)).toHaveAccessibleName(/\\(active\\)$/);

  await row('MSFT').click({ button: 'right' });
  await pick('Open in chart 1 (AAPL)');
  await expect(legend(page, 1)).toContainText('MSFT · 1D');
  await expect(legend(page, 2)).toContainText('NVDA · 1D');
  await expect(chart(page, 1)).toHaveAccessibleName(/\\(active\\)$/);
});

""" + a)
open(p, 'w', encoding='utf-8').write(s)

"""E2E specs' small changes for FL1; every old text is found exactly once."""
E = '/home/user/trade-nig-view/frontend/e2e/'
def sub(name, pairs):
    p = E + name; s = open(p, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:100])
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)

sub('interface.spec.ts', [("page.getByRole('cell', { name: '+0.38%' })", "page.getByRole('gridcell', { name: '+0.38%' })")])
sub('demo-lk.spec.ts', [("getByRole('checkbox', { name: 'Row 1.1: until' })", "getByRole('checkbox', { name: 'Row 1.1: stays true until' })")])
sub('sectors.spec.ts', [("TEVA.TA against TA35.TA: ", "TEVA.TA against TA35: ")])
sub('today.spec.ts', [("""  const symbol = (await first.locator('span').first().textContent()) ?? '';
""", """  const symbol = (await first.locator('span').first().textContent()) ?? '';
  // One name for a symbol (FL1): SPX and BTC, not the data's tickers.
  await expect(movers.getByRole('button', { name: /^SPX/ })).toBeVisible();
  for (const ticker of ['^GSPC', 'BTC-USD']) await expect(today).not.toContainText(ticker);
""")])
sub('pairs.spec.ts', [("""  // The legs have minute bars: so does the pair.
""", """  // One name everywhere (FL1): the watchlist's row and the symbol's card too.
  const side = page.getByRole('complementary', { name: 'Sidebar' });
  await expect(side.getByRole('region', { name: 'Symbol details' })).toContainText('AAPL/SPY');
  // The legs have minute bars: so does the pair.
""")])
sub('inbox.spec.ts', [("""    await expect(bell).toHaveAccessibleName('Notifications, 2 unread', { timeout: 15_000 });
  }
""", """    await expect(bell).toHaveAccessibleName('Notifications, 2 unread', { timeout: 15_000 });
  }
  // The window's title carries the same number (FL1).
  for (const window of [page, other]) await expect(window).toHaveTitle(/^\\(2\\) .+ · ChartLab$/);
"""), ("""  await expect(theirs).toHaveAccessibleName('Notifications', { timeout: 15_000 });

""", """  await expect(theirs).toHaveAccessibleName('Notifications', { timeout: 15_000 });
  await expect(other).toHaveTitle(/^AAPL .+ · ChartLab$/);

""")])
sub('screener.spec.ts', [("""  await screener.getByRole('button', { name: 'Run screen' }).click();
  const table = screener.getByRole('table', { name: 'Screen results' });
""", """  // The row's remove button stays level with its first field, however narrow the page (FL1).
  const rule = screener.getByRole('group', { name: 'Row 1.1' });
  for (const width of [960, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const field = await rule.getByRole('combobox', { name: 'Row 1.1: left' }).boundingBox();
    const remove = await rule.getByRole('button', { name: /^Remove/ }).boundingBox();
    expect(Math.abs((field?.y ?? 0) - (remove?.y ?? 99)), `at ${String(width)} px`).toBeLessThan(8);
  }
  await screener.getByRole('button', { name: 'Run screen' }).click();
  const table = screener.getByRole('table', { name: 'Screen results' });
""")])

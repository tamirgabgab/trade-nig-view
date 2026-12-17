import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

// XY4: the watchlist's columns from the screener's fields, its sort and the one request.

const rowsOf = (page: Page) =>
  page.getByRole('region', { name: 'Watchlist' }).locator('tr[data-symbol]');

test('XY4: columns picked from the header, one request for the list, sorted and kept', async ({
  page,
}) => {
  await freshStart(page); // the built-in Default list, its quotes' columns
  const asked: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/api/screens/values')) asked.push(request.url());
  });
  const panel = page.getByRole('region', { name: 'Watchlist' });
  await expect(panel.getByRole('columnheader')).toHaveText([
    'Symbol',
    'Last 20 days',
    'Last',
    'Chg',
    'Chg%',
  ]);

  await panel.getByRole('button', { name: 'Watchlist columns' }).click();
  const menu = page.getByRole('menu', { name: 'Watchlist columns' });
  await menu.getByRole('menuitemcheckbox', { name: 'ATR %' }).click();
  await menu.getByRole('menuitemcheckbox', { name: 'Regime' }).click();
  await menu.getByRole('menuitemcheckbox', { name: 'Last 20 days (sparkline)' }).click();
  await page.keyboard.press('Escape');
  await expect(panel.getByRole('columnheader')).toHaveText([
    'Symbol',
    'Last',
    'Chg',
    'Chg%',
    'ATR%',
    'Regime',
  ]);
  // Computed in the background: "…" first, then the values (the screener's, on the last bar).
  const aapl = panel.locator('tr[data-symbol="AAPL"] td');
  await expect(aapl.nth(4)).toHaveText(/^\d+\.\d\d%$/, { timeout: 30_000 });
  await expect(aapl.nth(5)).toHaveText(/^(trend|random|reversion)$/);
  // One request for the whole list each time (a pick, a pending answer), never one per row.
  const listed = await rowsOf(page).count();
  for (const url of asked) {
    expect(new URL(url).searchParams.get('symbols')?.split(',')).toHaveLength(listed);
  }
  expect(new URL(asked.at(-1) ?? '').searchParams.getAll('fields')).toEqual(['atr_pct', 'regime']);

  const before = asked.length;
  await panel.getByRole('button', { name: /^ATR%/ }).click();
  await expect(panel.getByRole('columnheader', { name: /ATR%/ })).toHaveAttribute(
    'aria-sort',
    'ascending',
  );
  const first = rowsOf(page).first();
  await expect(first).toHaveAttribute('draggable', 'false');
  expect(asked.length).toBe(before); // a sort asks nothing again

  await reload(page);
  await expect(panel.getByRole('columnheader', { name: /ATR%/ })).toHaveAttribute(
    'aria-sort',
    'ascending',
  );
  await expect(panel.getByRole('columnheader')).toHaveCount(6);
});

import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// AB4: the e2e universe's Tel Aviv bond fund (HRL-F4.TA, `generate.py`) trades near 4 shekels and
// has no bar on one Tel Aviv day in five. Its watchlist is seeded once at the backend's first start
// (the API tests cover that); `freshStart` removes every saved list, so the test saves it as seeded.
test('a Tel Aviv fund from its watchlist, its unpriced days on the data card', async ({ page }) => {
  await freshStart(page);
  const saved = await page.request.put('/api/watchlists/Tel%20Aviv%20funds', {
    data: { revision: 0, sections: [{ title: 'Tel Aviv funds', symbols: ['HRL-F4.TA'] }] },
  });
  expect(saved.ok()).toBe(true);
  await page.reload();

  await page.getByRole('button', { name: /^Watchlist: / }).click();
  await page.getByRole('menuitemradio', { name: 'Tel Aviv funds' }).click();
  await expect(page.getByRole('button', { name: 'Watchlist: Tel Aviv funds' })).toBeVisible();
  const row = page.locator('tr[data-symbol="HRL-F4.TA"]');
  await expect(row).toContainText('HRL-F4.TA');
  // The last close, in shekels (in agorot it would be 400 and more).
  await expect(row.locator('td[title^="Close "]')).toHaveText(/^4\.\d{4}$/);
  await row.click();
  await expect(page.getByLabel('Price legend')).toContainText('Harel Sal Tel-Bond 60');

  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Data quality' })
    .click();
  const series = page.getByRole('list', { name: 'Cached series' });
  // 850 Tel Aviv sessions (XTAE) from its first bar to its last, 170 of them with no bar.
  await expect(series.getByRole('listitem').filter({ hasText: 'Daily' })).toContainText(
    '170 of 850 open days have no bar (no price, none carried over)',
  );
});

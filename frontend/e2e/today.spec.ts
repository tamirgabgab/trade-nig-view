import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

// UT5 (ADR 0192): Today. The e2e backend is offline, so nothing fires and no paper account runs
// (the backend's tests keep those blocks); the watchlists' movers and the ledger's new rows show,
// and Mark all as seen moves the boundary past them, kept in the settings document.
test('UT5: Today shows the movers and the new ledger rows; Mark all as seen moves the boundary', async ({
  page,
}) => {
  await freshStart(page);
  await seedLedger(page);
  await page.getByRole('button', { name: 'Open today' }).click();
  const today = page.getByRole('region', { name: 'Today' });
  await expect(today.getByRole('heading', { name: 'Today' })).toBeVisible();
  await expect(today.getByText(/^Since/)).toBeVisible();

  const portfolio = today.getByRole('group', { name: /^Portfolio · / });
  await expect(portfolio.getByRole('button', { name: /Added buy AAPL/ }).first()).toBeVisible();
  const movers = today.getByRole('group', { name: /^Movers · / });
  const first = movers.getByRole('listitem').first();
  await expect(first).toBeVisible();
  const symbol = (await first.locator('span').first().textContent()) ?? '';
  // One name for a symbol (FL1): SPX and BTC, not the data's tickers.
  await expect(movers.getByRole('button', { name: /^SPX/ })).toBeVisible();
  for (const ticker of ['^GSPC', 'BTC-USD']) await expect(today).not.toContainText(ticker);

  await today.getByRole('button', { name: 'Mark all as seen' }).click();
  await expect(portfolio.getByRole('button', { name: /Added / })).toHaveCount(0);
  // The boundary is the settings document's: a reload keeps it.
  await page.reload();
  await expect(
    page.getByRole('group', { name: /^Portfolio · / }).getByRole('button', { name: /Added / }),
  ).toHaveCount(0);

  await page
    .getByRole('group', { name: /^Movers · / })
    .getByRole('button', { name: new RegExp(`^${symbol}`) })
    .click();
  await expect(page.getByTestId('chart-canvas')).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`#/chart`));
});

import { expect, test, type Page } from '@playwright/test';

import { dailyRows, freshStart, price } from './fixtures.ts';

/** XY11b: a Tel Aviv share found by Yahoo's search (the answers recorded in e2e/data/tase, its
 *  bars a synthetic e2e/data/daily/ESLT.TA.csv outside the e2e universe), added to the universe
 *  and a watchlist, undone, and removed from the symbol search. */

const SYMBOL = 'ESLT.TA';
const rows = dailyRows(`${SYMBOL}.csv`);
const watchlistRows = (page: Page) =>
  page.getByRole('region', { name: 'Watchlist' }).locator(`tr[data-symbol="${SYMBOL}"]`);

/** No saved watchlist, then the share out of the universe (other specs share this backend). */
async function clean(page: Page): Promise<void> {
  await freshStart(page);
  await page.request.delete(`/api/symbols/added/${SYMBOL}`);
}

test.beforeEach(async ({ page }) => {
  await clean(page);
});

test.afterEach(async ({ page }) => {
  await clean(page);
});

async function findElbit(page: Page) {
  await page.getByRole('button', { name: /^Symbol search/ }).click();
  await page.getByRole('button', { name: 'Find a Tel Aviv security…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Find a Tel Aviv security' });
  await dialog.getByRole('textbox').fill('Elbit');
  await dialog.getByRole('button', { name: 'Search Yahoo' }).click();
  await dialog.getByRole('button', { name: /^ESLT\.TA/ }).click();
  return dialog;
}

test('a share found on Yahoo is added to the universe and the watchlist, then undone', async ({
  page,
}) => {
  const dialog = await findElbit(page);
  const card = dialog.getByRole('region', { name: SYMBOL });
  const first = rows[0]?.date ?? '';
  const last = rows.at(-1);
  await expect(card).toContainText(
    `Daily bars${rows.length.toLocaleString('en-US')}, ${first} to ${last?.date ?? ''}`,
  );
  await expect(card).toContainText('Agorot on Yahoo, shown in shekels with 2 decimals');
  await expect(card).toContainText('Bars dropped0');
  await card.getByRole('button', { name: `Add ${SYMBOL}` }).click();
  await expect(dialog).toBeHidden();

  await expect(page.getByText(`Added ${SYMBOL} to the universe and “Default”`)).toBeVisible();
  const legend = page.getByLabel('Price legend');
  await expect(legend).toContainText('Elbit Systems Ltd. · 1D · TASE');
  await expect(legend.locator('[data-field="C"]')).toContainText(price(last?.close ?? 0));
  await expect(watchlistRows(page)).toHaveCount(1);

  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(watchlistRows(page)).toHaveCount(0);
  await expect
    .poll(
      async () => (await page.request.get('/api/symbols?query=ESLT')).json() as Promise<unknown>,
    )
    .toEqual([]);
});

test('an added share is removed from the symbol search, refused while the chart or a watchlist holds it', async ({
  page,
}) => {
  await (await findElbit(page)).getByRole('button', { name: `Add ${SYMBOL}` }).click();
  await expect(watchlistRows(page)).toHaveCount(1);

  // Open on the chart (Add opened it): refused until another symbol is open.
  await page.getByRole('button', { name: /^Symbol search/ }).click();
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await search.getByRole('combobox').fill('ESLT');
  await search.getByRole('button', { name: `Remove ${SYMBOL}` }).click();
  await expect(
    page.getByText(`${SYMBOL} is open on the chart: open another symbol first`),
  ).toBeVisible();
  await search.getByRole('combobox').fill('AAPL');
  await page.keyboard.press('Enter');
  await expect(search).toBeHidden();

  await page.getByRole('button', { name: /^Symbol search/ }).click();
  await search.getByRole('combobox').fill('ESLT');
  await search.getByRole('button', { name: `Remove ${SYMBOL}` }).click();
  await expect(page.getByText(`${SYMBOL} is used by the watchlist “Default”`)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(search).toBeHidden();

  await watchlistRows(page).click({ button: 'right' });
  await page.getByRole('menuitem', { name: `Remove ${SYMBOL} from the watchlist` }).click();
  await expect(watchlistRows(page)).toHaveCount(0);
  await page.getByRole('button', { name: /^Symbol search/ }).click();
  await search.getByRole('combobox').fill('ESLT');
  await search.getByRole('button', { name: `Remove ${SYMBOL}` }).click();
  await expect(page.getByText(`Removed ${SYMBOL} from the universe`)).toBeVisible();
  await expect
    .poll(
      async () => (await page.request.get('/api/symbols?query=ESLT')).json() as Promise<unknown>,
    )
    .toEqual([]);
});

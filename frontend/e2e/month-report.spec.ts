import { expect, test, type Page } from '@playwright/test';

import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { israelToday, seedLedger } from './ledgerSeed.ts';

/** The monthly report (DH8, ADR 0298) on paper: the fullest one ends by its third page. */

test.use({ timezoneId: 'Asia/Jerusalem' });
test.afterEach(async ({ page }) => {
  await clearLedger(page);
});

/** The month before this one, 'YYYY-MM'. */
function lastMonth(): string {
  const [year = 0, month = 1] = israelToday().split('-').map(Number);
  return new Date(Date.UTC(year, month - 2, 1)).toISOString().slice(0, 7);
}

/** Opens last month's report and puts its sheet on the page. */
async function print(page: Page): Promise<void> {
  await openTab(page, 'Portfolio');
  await page.getByRole('button', { name: 'Monthly report' }).click();
  const dialog = page.getByRole('dialog', { name: 'Monthly report' });
  await expect(dialog.getByLabel('Month')).toHaveValue(lastMonth());
  await page.evaluate(() => {
    window.print = () => {
      document.body.dataset['printed'] = 'yes';
    };
  });
  await dialog.getByRole('button', { name: 'Print', exact: true }).click();
  await expect(page.locator('body')).toHaveAttribute('data-printed', 'yes');
}

test('a report of 120 holdings and 200 transactions is three pages, and says what it left out', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await freshStart(page);
  const id = await seedLedger(page);
  const add = async (data: object) => {
    const got = await page.request.post('/api/ledger/transactions', {
      data: { account_id: id, currency: 'ILS', ...data },
    });
    expect(got.ok(), await got.text()).toBe(true);
  };
  for (let i = 0; i < 120; i += 1)
    await add({
      kind: 'opening_lot',
      symbol: `HOLDING-WITH-A-LONG-NAME-${String(i)}`,
      units: 10,
      amount: 1000 + i,
      day: '2025-03-02',
    });
  for (let i = 0; i < 200; i += 1)
    await add({
      kind: 'deposit',
      amount: 100 + i,
      day: `${lastMonth()}-${String((i % 28) + 1).padStart(2, '0')}`,
    });
  await reload(page);
  await print(page);
  // By its label: beside an open dialog it has no role.
  const sheet = page.locator('article[aria-label="Monthly report"]');
  await expect(
    sheet.getByText(/^And \d+\ssmaller ones, in Portfolio › Decisions\.$/),
  ).toBeAttached();
  await expect(
    sheet.getByText(/^And \d+\slater transactions, in Portfolio › Holdings\.$/),
  ).toBeAttached();
  await expect(
    sheet.getByText(/; and \d+\smore warnings, in Portfolio › Performance\.$/),
  ).toBeAttached();
  // Printing it ends as the browser's own dialog does, and the sheet goes away.
  const pdf = await page.pdf({ preferCSSPageSize: true, printBackground: true });
  expect(pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)).toHaveLength(3);
  await expect(sheet).toHaveCount(0);
});

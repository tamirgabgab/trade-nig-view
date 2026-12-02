import { expect, test, type Page } from '@playwright/test';

import { dailyRows, freshStart, intradayColumn, present, price } from './fixtures.ts';

// E5 (ADR 0070): a coin trades every UTC day. Its daily bars are Yahoo's (volume in dollars), its
// intraday bars Alpaca's (volume in coins; a fixture here), on the UTC clock.
const legend = (page: Page) => page.getByLabel('Price legend');
const field = (page: Page, name: string) => legend(page).locator(`[data-field="${name}"]`);

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('E5: a coin on the chart: daily bars in dollars of volume, 4h bars on the UTC clock', async ({
  page,
}) => {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('btc');
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await expect(search.getByRole('option').first()).toContainText('BTC');
  await page.keyboard.press('Enter');
  await page.mouse.move(0, 0); // the legend shows the last bar, not the one under the pointer
  await expect(legend(page)).toContainText('Bitcoin / US Dollar · 1D · CCC');
  const days = dailyRows('BTC-USD.csv');
  // Every calendar day, weekends too: no gap in the fixture the chart draws.
  expect(days.some((d) => new Date(`${d.date}T00:00:00Z`).getUTCDay() === 6)).toBe(true);
  await expect(field(page, 'C')).toHaveText(price(present(days.at(-1), 'BTC bars').close));
  await expect(legend(page)).toContainText(/Vol\s*[\d.]+B USD/);

  // The last 4h bar is 20:00 to midnight UTC of the last day: four hours, a coin's day has six.
  await page.getByRole('button', { name: '4 hours' }).click();
  await expect(legend(page)).toContainText('Bitcoin / US Dollar · 4h · CCC');
  const opens = intradayColumn('1h', 'BTC-USD.csv', 'open');
  const closes = intradayColumn('1h', 'BTC-USD.csv', 'close');
  await expect(field(page, 'O')).toHaveText(price(present(opens.at(-4), '20:00')));
  await expect(field(page, 'C')).toHaveText(price(present(closes.at(-1), '23:00')));
  await expect(legend(page)).toContainText(/Vol\s*[\d.,]+K? BTC/);
});

test("E5: the coin's tile leads the Markets page", async ({ page }) => {
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Markets' })
    .click();
  const tiles = page
    .getByRole('region', { name: 'Markets' })
    .getByRole('list', { name: 'Indexes' });
  const close = present(dailyRows('BTC-USD.csv').at(-1), 'BTC bars').close;
  await expect(tiles.getByRole('listitem').first().getByRole('button')).toHaveAccessibleName(
    new RegExp(`^BTC 20/11/2026 ${price(close).replace('.', '\\.')} `),
  );
});

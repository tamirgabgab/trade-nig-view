import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('Equity compare: pick a day on the chart, the card, the gain pane and Esc', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show equity compare' }).click();
  const panel = page.getByRole('complementary', { name: 'Watchlist and details' });
  await expect(panel.getByText(/Pick the purchase day on the chart/)).toBeVisible();

  // Esc cancels a pick.
  await panel.getByRole('button', { name: 'Pick on chart' }).click();
  await expect(panel.getByRole('status')).toContainText('Esc cancels');
  await page.keyboard.press('Escape');
  await expect(panel.getByRole('button', { name: 'Pick on chart' })).toBeVisible();

  // A click on a bar in the middle of the chart sets the purchase day.
  await panel.getByRole('button', { name: 'Pick on chart' }).click();
  const canvas = page.getByTestId('chart-canvas');
  const box = await canvas.boundingBox();
  if (box === null) throw new Error('no chart');
  await page.mouse.click(box.x + box.width * 0.6, box.y + box.height * 0.3);
  const card = panel.getByRole('table', { name: 'The three buyers' });
  await expect(card).toBeVisible();
  await expect(card.getByRole('columnheader', { name: 'ESPP' })).toBeVisible();
  await expect(panel.getByText(/Tax track: (before|after) the 24 months/)).toBeVisible();
  await expect(panel.getByText(/Not verified/)).toBeVisible();
  // The gain pane's legend, in the default unit (net %).
  await expect(page.getByRole('list', { name: 'Equity compare pane' })).toContainText(
    'Equity compare · Net %',
  );

  // Per share with a 15 % discount: the ESPP's cost is at most 85 % of the regular buyer's.
  const cost = card.getByRole('row', { name: /^Cost/ }).getByRole('cell');
  const number = async (i: number) =>
    Number((await cost.nth(i).innerText()).replace(/[^0-9.]/g, ''));
  expect(await number(1)).toBeLessThanOrEqual((await number(0)) * 0.85 + 0.01);

  // The money unit and gross: the pane's legend follows.
  await panel.getByRole('radio', { name: '$', exact: true }).click();
  await panel.getByRole('radio', { name: 'Gross', exact: true }).click();
  await expect(page.getByRole('list', { name: 'Equity compare pane' })).toContainText(
    'Equity compare · Gross $',
  );
  await page.mouse.move(0, 0);
  await page.screenshot({ path: test.info().outputPath('equity-compare.png') });
});

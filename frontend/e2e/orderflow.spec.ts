import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

// E10 (ADR 0072). The e2e backend is offline, so its cache is seeded with the order flow of
// AAPL's last three sessions (e2e/data/seed_flow.py), as the backfill queue would store it.
test('E10: the Order Flow indicator draws from the registry alone, and is empty on daily bars', async ({
  page,
}) => {
  await page.getByRole('button', { name: '5 days', exact: true }).click();
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 5m · NASDAQ');
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('order flow');
  await expect(dialog.getByRole('option').first()).toContainText('Order Flow');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await page.mouse.move(0, 0);

  const flow = page.getByRole('list', { name: 'Flow 1 pane' }).getByRole('listitem');
  await expect(flow).toContainText('Flow 1');
  // The last bar is in a stored session: each output has a number.
  await expect(flow.locator('[data-output="buy"]')).toHaveText(/\d/);
  await expect(flow.locator('[data-output="sell"]')).toHaveText(/\d/);
  await expect(flow.locator('[data-output="imbalance"]')).toHaveText(/^[+−]?\d+\.\d+$/);
  await expect(flow.locator('[data-output="unclassified"]')).toHaveText(/^10\.0+$/);
  await page.screenshot({ path: 'test-results/order-flow.png' });

  // Daily bars have no order flow: the same indicator is empty, not zero.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 day' })
    .click();
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
  await expect(flow.locator('[data-output="imbalance"]')).not.toHaveText(/\d/);
});

test('E10: the Backfill table has the order-flow mark, offered only where trades are served', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show data quality' }).click();
  const backfill = page.getByRole('region', { name: 'Backfill', exact: true });
  const table = backfill.getByRole('table', { name: 'Backfill by symbol' });
  await expect(table.getByRole('columnheader', { name: 'Order flow' })).toBeVisible();
  // Offline no provider serves trades and quotes: no symbol can be marked.
  await expect(table.getByRole('checkbox', { name: /Download the order flow of/ })).toHaveCount(0);
});

test('E10: the Order Flow learn page opens', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Order Flow');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /Order Flow/ });
  await expect(drawer.getByRole('heading', { name: 'One trade' })).toBeVisible();
  await expect(drawer).toContainText('A missing value is never drawn as zero');
});

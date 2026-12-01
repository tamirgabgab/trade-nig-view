import { expect, test } from '@playwright/test';

import { freshStart, openDetails } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

// E6 (ADR 0071). The e2e AAPL has 20 sessions of 5m bars: too few for the realized estimator, so
// each tool must say why and show no number; the default estimator keeps answering.
test('E6: the realized volatility says why it has no number, and the default still answers', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show volatility' }).click();
  await openDetails(page);
  const perHorizon = page.getByRole('table', { name: 'Volatility per horizon' });
  await expect(perHorizon).toBeVisible({ timeout: 30_000 });
  const estimator = page.getByRole('combobox', { name: /^Estimator/ });
  await estimator.selectOption('realized_5m');
  await expect(
    page.getByText(/No volatility cone: AAPL: 19 complete sessions of 5m bars/),
  ).toBeVisible();
  await expect(perHorizon).toBeHidden();
  await estimator.selectOption('yang_zhang');
  await expect(perHorizon).toBeVisible();

  await page.getByRole('button', { name: 'Show risk' }).click();
  await openDetails(page);
  const table = page.getByRole('table', { name: 'VaR and ES by method' });
  await expect(table).toBeVisible({ timeout: 30_000 });
  const by = page.getByLabel('Volatility by');
  await expect(by).toHaveValue('yang_zhang');
  await by.selectOption('har_rv');
  await expect(
    page.getByText(/No VaR: AAPL: 19 complete sessions of 5m bars are too few/),
  ).toBeVisible();
  await expect(table).toBeHidden();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/realized-unavailable.png' });
  await by.selectOption('yang_zhang');
  await expect(table).toBeVisible();
});

test('E6: the Realized volatility learn page opens', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Realized volatility');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /Realized volatility/ });
  await expect(drawer.getByRole('heading', { name: 'The HAR-RV forecast' })).toBeVisible();
  await expect(drawer).toContainText('Nothing falls back to another estimator');
});

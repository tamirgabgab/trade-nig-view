import { expect, test } from '@playwright/test';

import { backdrop, toTrend, topTint } from './backdropPixels.ts';
import { freshStart, reload } from './fixtures.ts';

/**
 * Settings › Appearance › Chart background as tiles by kind (ER2, ADR 0224): the four patterns,
 * the arrows between the tiles, and Regime as a background: the indicator's tint at its defaults,
 * off the legend, and one tint, not two, when the indicator is on the chart too.
 */

test('the gallery: the arrows move through the tiles, each pattern drawn and kept', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByRole('tab', { name: 'Appearance' }).click();
  const gallery = page.getByRole('group', { name: 'Chart background' });
  const drawn = page.getByTestId('chart-backdrop');
  const image = () => drawn.evaluate((el) => getComputedStyle(el).backgroundImage);

  await gallery.getByRole('radio', { name: 'Dots' }).check();
  await expect(drawn).toHaveAttribute('data-backdrop', 'dots');
  expect(await image()).toContain('radial-gradient');
  await page.keyboard.press('ArrowRight');
  await expect(gallery.getByRole('radio', { name: 'Blueprint' })).toBeChecked();
  await expect(drawn).toHaveAttribute('data-backdrop', 'blueprint');
  expect(await image()).toContain('linear-gradient');
  await page.keyboard.press('ArrowRight');
  await expect(drawn).toHaveAttribute('data-backdrop', 'grain');
  expect(
    await drawn
      .locator('div')
      .first()
      .evaluate((el) => getComputedStyle(el).maskImage),
  ).toContain('data:image/svg+xml');
  await page.keyboard.press('ArrowRight');
  await expect(drawn).toHaveAttribute('data-backdrop', 'hatch');
  expect(await image()).toContain('repeating-linear-gradient');

  await page.keyboard.press('Escape');
  await reload(page);
  await expect(drawn).toHaveAttribute('data-backdrop', 'hatch');
});

test('Regime: the trend tinted, off the legend, one tint with the indicator on, back when hidden', async ({
  page,
}) => {
  await freshStart(page);
  await backdrop(page, 'regime');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await toTrend(page);
  const chart = page.locator('main');
  await expect.poll(async () => (await topTint(chart)).run).toBeGreaterThan(100);
  const once = (await topTint(chart)).alpha;
  await expect(page.getByText(/^Regime \d+/)).toHaveCount(0);

  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('regime');
  await expect(dialog.getByRole('option').first()).toContainText('Regime');
  // The indicator's own values (its own query): measured once they are drawn.
  const computed = page.waitForResponse(
    (r) =>
      r.url().includes('/indicators/compute') &&
      r.request().postData()?.includes('regime') === true,
  );
  await page.keyboard.press('Enter');
  await computed;
  await page.mouse.move(0, 0);
  await expect(page.getByText(/^Regime \d+/)).toBeVisible();
  await page.waitForTimeout(500);
  expect((await topTint(chart)).run).toBeGreaterThan(100);
  // Two tints of 10 % would be about 19 %: the alpha stays the one tint's.
  expect(Math.abs((await topTint(chart)).alpha - once)).toBeLessThanOrEqual(3);

  // Hidden, the indicator gives the tint back to the background.
  await page.getByRole('button', { name: /^Hide Regime/ }).click();
  await page.mouse.move(0, 0);
  await expect.poll(async () => (await topTint(chart)).run).toBeGreaterThan(100);
  expect(Math.abs((await topTint(chart)).alpha - once)).toBeLessThanOrEqual(3);
});

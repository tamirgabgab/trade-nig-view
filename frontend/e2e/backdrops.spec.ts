import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { BAND, expectTapeInBand, geometry, ticker } from './tapeBand.ts';

/**
 * The Ticker background's band (ER1, ADR 0223): the tape is drawn only under the volume and left
 * of the price scale, on the active chart alone, and the band goes back to the bars after.
 */

for (const width of [1440, 960]) {
  test.describe(`at ${String(width)} px`, () => {
    test.use({ viewport: { width, height: 900 } });

    test('one chart: the tape runs in its band, and the band goes back with another background', async ({
      page,
    }) => {
      await freshStart(page);
      await ticker(page);
      const area = page.locator('main');
      await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
      await expectTapeInBand(area);

      await page.getByRole('button', { name: 'Settings' }).click();
      await page.getByRole('tab', { name: 'Appearance' }).click();
      await expect(
        page.getByText('One tape, on the active chart, under the volume.'),
      ).toBeVisible();
      await page.getByLabel('Chart background').selectOption('solid');
      await page.keyboard.press('Escape');
      // The volume reaches the pane's bottom again.
      await expect.poll(async () => (await geometry(area, BAND)).bandInk).toBeGreaterThan(0.1);
    });

    test('four charts: one tape, on the active chart, and it moves with it', async ({ page }) => {
      await freshStart(page);
      await ticker(page);
      await page.getByRole('button', { name: /^Chart grid: / }).click();
      await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
      const chart = (n: number) =>
        page.getByRole('group', { name: new RegExp(`^Chart ${String(n)}:`) });
      await expect(chart(1)).toHaveAccessibleName(/\(active\)$/);
      await expectTapeInBand(chart(1));
      for (const n of [2, 3, 4]) expect((await geometry(chart(n), BAND)).tape).toBeNull();

      await chart(2).getByTestId('chart-canvas').click();
      await expect(chart(2)).toHaveAccessibleName(/\(active\)$/);
      await expectTapeInBand(chart(2));
      await expect.poll(async () => (await geometry(chart(1), BAND)).tape).toBeNull();
      await expect.poll(async () => (await geometry(chart(1), BAND)).bandInk).toBeGreaterThan(0.1);
    });
  });
}

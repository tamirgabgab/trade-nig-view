import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { BAND, expectTapeInBand, geometry, tapeFrame, ticker } from './backdropPixels.ts';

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
      const first = await tapeFrame(area);
      await expect.poll(() => tapeFrame(area)).not.toBe(first); // it runs

      await page.getByRole('button', { name: 'Settings' }).click();
      await page.getByRole('tab', { name: 'Appearance' }).click();
      await expect(
        page.getByText('One tape, on the active chart, under the volume.'),
      ).toBeVisible();
      await page.getByRole('radio', { name: 'Solid', exact: true }).check();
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

test('a still tape (reduced motion) follows the price pane when an indicator pane opens', async ({
  page,
}) => {
  await freshStart(page);
  await ticker(page, 'reduced');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const area = page.locator('main');
  await expectTapeInBand(area);
  // It stands still: the same frame a second and a half later (ER7, from step 1782). Polled, as
  // the still frame is drawn again when the tape's text arrives; a running tape never passes.
  await expect
    .poll(
      async () => {
        const before = await tapeFrame(area);
        await page.waitForTimeout(1500);
        return (await tapeFrame(area)) === before;
      },
      { timeout: 15_000 },
    )
    .toBe(true);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('rsi');
  await expect(dialog.getByRole('option').first()).toContainText('Relative Strength Index');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('list', { name: 'RSI 14 pane' })).toBeVisible();
  await expect
    .poll(async () => {
      const { plot, tape } = await geometry(area, BAND);
      return tape !== null && tape.bottom <= plot.height + 1 && tape.top >= plot.height - BAND - 1;
    })
    .toBe(true);
});

test('back to one chart from a grid whose active chart holds the band: no error, one tape', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await freshStart(page);
  await ticker(page);
  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
  const second = page.getByRole('group', { name: /^Chart 2:/ });
  await second.getByTestId('chart-canvas').click();
  await expect(second).toHaveAccessibleName(/\(active\)$/);
  await expectTapeInBand(second);
  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'One chart' }).click();
  await expect(second).toBeHidden();
  await expectTapeInBand(page.locator('main'));
  expect(errors).toEqual([]);
});

test('a replay, even paused, has no tape and gives the band back to the bars', async ({ page }) => {
  await freshStart(page);
  await ticker(page);
  const area = page.locator('main');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await expectTapeInBand(area);
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await expect(bar).toBeVisible();
  await expect.poll(async () => (await geometry(area, BAND)).tape).toBeNull();
  await expect.poll(async () => (await geometry(area, BAND)).bandInk).toBeGreaterThan(0.1);
  await bar.getByRole('button', { name: 'Exit replay' }).click();
  await expectTapeInBand(area);
});

test('a still tape stops before a wider price scale (another symbol)', async ({ page }) => {
  await freshStart(page);
  await ticker(page, 'reduced');
  const area = page.locator('main');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await expectTapeInBand(area);
  const before = (await geometry(area, BAND)).plot.right;
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('btc');
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await expect(search.getByRole('option').first()).toContainText('BTC');
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Price legend')).toContainText('Bitcoin / US Dollar');
  await expect
    .poll(async () => {
      const { plot, tape } = await geometry(area, BAND);
      return plot.right < before - 10 && tape !== null && tape.right <= plot.right + 1;
    })
    .toBe(true);
});

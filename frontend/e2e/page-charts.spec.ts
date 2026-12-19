import { readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// The page charts' kit (UT6, ADR 0193) on Markets' Israel over time: the readout on its own line
// above the plot, a drag or Ctrl and the wheel to zoom, Reset zoom, and Download PNG with the
// chart's title and legend on the theme's background.

async function israel(page: Page) {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Markets' })
    .click();
  const history = page.getByRole('region', { name: 'Israel over time' });
  const chart = history.getByRole('img', { name: /^Bank of Israel rate: 0\.25% on / });
  await expect(chart).toBeVisible();
  return { history, chart };
}

test('a drag zooms the time axis, Ctrl and the wheel too, and Reset shows it whole', async ({
  page,
}) => {
  const { history, chart } = await israel(page);
  const reset = history.getByRole('button', { name: 'Reset zoom: Bank of Israel rate' });
  const ticks = () => chart.locator('text').allTextContents();
  const whole = await ticks();
  // The mouse is moved by coordinates: the chart in the viewport first.
  await chart.scrollIntoViewIfNeeded();
  const box = await chart.boundingBox();
  if (box === null) throw new Error('the chart is not drawn');
  const middle = box.y + box.height / 2;
  await page.mouse.move(box.x + box.width * 0.6, middle);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.95, middle, { steps: 5 });
  await page.mouse.up();
  await expect(reset).toBeVisible();
  expect(await ticks()).not.toEqual(whole);
  // The readout still reads the point in effect under the pointer: 0.25% since 2015.
  await expect(history).toContainText(/Bank of Israel rate0\.25% \(\d\d\/\d\d\/\d{4}\)/);
  await reset.click();
  await expect(reset).toBeHidden();
  expect(await ticks()).toEqual(whole);

  // A plain wheel scrolls the page; with Ctrl held it zooms around the pointer.
  await page.mouse.move(box.x + box.width * 0.7, middle);
  await page.mouse.wheel(0, -200);
  await expect(reset).toBeHidden();
  // The page moved under the mouse: the chart back under it.
  await chart.scrollIntoViewIfNeeded();
  const moved = await chart.boundingBox();
  if (moved === null) throw new Error('the chart is not drawn');
  await page.mouse.move(moved.x + moved.width * 0.7, moved.y + moved.height / 2);
  await page.keyboard.down('Control');
  await page.mouse.wheel(0, -200);
  await page.keyboard.up('Control');
  await expect(reset).toBeVisible();
});

for (const theme of ['dark', 'light'] as const) {
  test(`Download PNG saves the chart with its title and legend, ${theme}`, async ({ page }) => {
    const { history, chart } = await israel(page);
    if (theme === 'light') {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('tab', { name: 'Appearance' }).click();
      await dialog.locator('label', { hasText: 'Light' }).click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
      await page.keyboard.press('Escape');
    }
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      history.getByRole('button', { name: 'Download PNG: Bank of Israel rate' }).click(),
    ]);
    expect(download.suggestedFilename()).toMatch(/^Bank_of_Israel_rate_\d{4}-\d{2}-\d{2}\.png$/);
    const png = readFileSync(await download.path());
    expect(png.subarray(1, 4).toString()).toBe('PNG');
    // The chart at its size, with the title's and the legend's lines above it.
    const box = await chart.boundingBox();
    if (box === null) throw new Error('the chart is not drawn');
    expect(Math.abs(png.readUInt32BE(16) - box.width)).toBeLessThanOrEqual(1);
    expect(png.readUInt32BE(20)).toBeGreaterThan(box.height + 40);
    // Its background is the theme's.
    const [corner, background] = await page.evaluate(async (data) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext('2d');
      if (ctx === null) throw new Error('no canvas');
      ctx.drawImage(image, 0, 0);
      const [r, g, b] = ctx.getImageData(1, 1, 1, 1).data;
      // The token as the browser resolves it.
      const probe = document.createElement('div');
      probe.style.color = 'var(--color-bg)';
      document.body.append(probe);
      const resolved = getComputedStyle(probe).color;
      probe.remove();
      return [`rgb(${String(r)}, ${String(g)}, ${String(b)})`, resolved];
    }, png.toString('base64'));
    expect(corner).toBe(background);
  });
}

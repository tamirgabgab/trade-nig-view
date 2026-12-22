import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

const indicators = (page: Page) => page.getByRole('list', { name: 'Indicators on the chart' });
const tool = (page: Page) =>
  page
    .getByRole('toolbar', { name: 'Drawing tools' })
    .getByRole('button', { name: 'Anchored VWAP (click a bar to anchor it)' });

/** AAPL's saved drawings (other specs may leave some on the shared backend). */
async function drawingCount(page: Page): Promise<number> {
  const response = await page.request.get('/api/drawings/AAPL');
  return response.ok() ? ((await response.json()) as { drawings: unknown[] }).drawings.length : 0;
}

async function clickBar(page: Page, x: number): Promise<void> {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await page.mouse.click(box.x + box.width * x, box.y + box.height * 0.3);
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
  // The name is there before the bars, and a click before them anchors nothing.
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('the Anchored VWAP tool anchors at a bar, Pick on chart moves it, Esc cancels', async ({
  page,
}) => {
  // Esc cancels the pick: nothing is added.
  await tool(page).click();
  await expect(tool(page)).toHaveAttribute('aria-pressed', 'true');
  await page.keyboard.press('Escape');
  await expect(tool(page)).toHaveAttribute('aria-pressed', 'false');
  await expect(indicators(page).getByRole('listitem')).toHaveCount(0);

  // A click on a bar adds one anchored there: its legend names the day and shows a value.
  const before = await drawingCount(page);
  await tool(page).click();
  await clickBar(page, 0.5);
  const row = indicators(page).getByRole('listitem');
  await expect(row).toHaveCount(1);
  await expect(row).toContainText(/AVWAP \d\d\/\d\d\/\d{4}/);
  await expect(row.locator('[data-output="vwap"]')).toHaveText(/\d/);
  await expect(tool(page)).toHaveAttribute('aria-pressed', 'false');
  const first = (await row.textContent()) ?? '';
  // No drawing was started by the click.
  expect(await drawingCount(page)).toBe(before);

  // Its settings: the anchor as a day, and Pick on chart moves the same one.
  await row.getByRole('button', { name: /^Edit settings: AVWAP/ }).click();
  const panel = page.getByRole('dialog', { name: /AVWAP/ });
  await expect(panel.getByRole('textbox', { name: 'Anchor' })).toHaveValue(/\d\d\/\d\d\/\d{4}/);
  await panel.getByRole('button', { name: 'Pick on chart' }).click();
  await expect(panel).toBeHidden();
  await clickBar(page, 0.25);
  await expect(row).toHaveCount(1);
  await expect.poll(async () => (await row.textContent()) ?? '').not.toBe(first);
});

import { expect, test, type Page } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';

// WV2 (ADR 0260): the cursors A and B on the chart and in the Data window.

const panel = (page: Page) => page.getByRole('region', { name: 'Cursors' });
const date = (page: Page, name: 'A' | 'B') =>
  panel(page).getByLabel(`Cursor ${name}`, { exact: true });
/** A row's cells (A, B, B − A) as numbers, as far as they are. */
async function row(page: Page, name: string): Promise<number[]> {
  const cells = await panel(page)
    .getByRole('row', { name: new RegExp(`^${name}`) })
    .getByRole('cell')
    .allTextContents();
  return cells.map((text) => Number.parseFloat(text.replace('−', '-').replaceAll(',', '')));
}

/** Where a cursor's line is on the page: the x whose drag the canvas offers, near `x`. */
async function place(page: Page, name: 'A' | 'B', x: number) {
  const canvas = page.getByTestId('chart-canvas');
  await canvas.click({ button: 'right', position: { x, y: 200 } });
  await page.getByRole('menuitem', { name: `Place cursor ${name} here` }).click();
}

test('placed from the menu, dragged, stepped and typed; the table follows', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await place(page, 'A', 300);
  await expect(panel(page)).toBeVisible();
  await place(page, 'B', 600);
  await expect(panel(page)).toContainText(/\d+ bars, \d+ days/);
  const [a = 0, b = 0, by = 0] = await row(page, 'Close');
  expect(by).toBeCloseTo(b - a, 1);
  const [day, other] = [await date(page, 'A').inputValue(), await date(page, 'B').inputValue()];

  // Dragged 100 px to the right; the chart does not pan with it, B stays.
  const canvas = page.getByTestId('chart-canvas');
  const box = await canvas.boundingBox();
  const legend = page.getByLabel('Price legend');
  if (box === null) throw new Error('no canvas');
  await page.mouse.move(box.x + 300, box.y + 260);
  await expect(canvas).toHaveCSS('cursor', 'ew-resize');
  await page.mouse.down();
  await page.mouse.move(box.x + 350, box.y + 262, { steps: 4 });
  await page.mouse.move(box.x + 400, box.y + 262, { steps: 4 });
  await page.mouse.up();
  await expect(date(page, 'A')).not.toHaveValue(day);
  const dragged = await date(page, 'A').inputValue();
  await expect(date(page, 'B')).toHaveValue(other);
  await expect(legend).toBeVisible();

  await panel(page).getByRole('button', { name: 'Cursor A one bar back' }).click();
  await expect(date(page, 'A')).not.toHaveValue(dragged);
  await date(page, 'A').fill(day);
  await date(page, 'A').press('Enter');
  expect(await row(page, 'Close')).toEqual([a, b, by]);

  await panel(page).getByRole('button', { name: 'Remove the cursors' }).click();
  await expect(panel(page)).toBeHidden();
  await page.mouse.move(box.x + 300, box.y + 260);
  await expect(canvas).not.toHaveCSS('cursor', 'ew-resize');
});

test('stays on its date on another symbol and interval, and off a replay that has not got there', async ({
  page,
}) => {
  await freshStart(page);
  await openTab(page, 'Data window');
  await page.getByRole('button', { name: 'Place cursors A and B' }).click();
  const [a, b] = [await date(page, 'A').inputValue(), await date(page, 'B').inputValue()];
  const close = await row(page, 'Close');
  await openTab(page, 'Watchlist');
  await page.locator('tr[data-symbol="MSFT"]').click();
  await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
  await openTab(page, 'Data window');
  await expect.poll(() => row(page, 'Close')).not.toEqual(close);
  await expect(date(page, 'A')).toHaveValue(a);
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 week', exact: true })
    .click();
  await expect(panel(page)).toContainText(/, \d+ days/);
  await expect(date(page, 'B')).toHaveValue(b);
  await expect(panel(page)).toContainText(/\d+ bars, \d+ days/);

  // A replay from two years before: neither has come yet, and both are back after it.
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const replay = page.getByRole('toolbar', { name: 'Bar replay' });
  await replay.getByRole('button', { name: /^Start date/ }).click();
  const calendar = page.getByRole('dialog', { name: 'Start date' });
  await calendar
    .getByRole('combobox', { name: 'Year' })
    .selectOption(String(Number(a.slice(-4)) - 2));
  await calendar
    .getByRole('button', { name: /^\d\d\/\d\d\/\d{4}$/, disabled: false })
    .first()
    .click();
  await expect(panel(page)).toContainText('A is outside the bars shown.');
  await expect(panel(page)).toContainText('B is outside the bars shown.');
  await expect(panel(page).getByRole('table')).toBeHidden();
  await replay.getByRole('button', { name: 'Exit replay' }).click();
  await expect(panel(page)).toContainText(/\d+ bars, \d+ days/);
  await expect(date(page, 'B')).toHaveValue(b);
});

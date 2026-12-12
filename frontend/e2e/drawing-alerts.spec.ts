import { expect, test, type Page } from '@playwright/test';

import { clearDrawings, freshStart } from './fixtures.ts';

/** The alerts the e2e backend holds. */
async function alerts(page: Page) {
  const response = await page.request.get('/api/alerts');
  return ((await response.json()) as { alerts: { id: string; rule: { seen?: string } }[] }).alerts;
}

test.beforeEach(async ({ page }) => {
  await clearDrawings(page); // another test may have left one
  for (const a of await alerts(page)) await page.request.delete(`/api/alerts/${a.id}`);
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

// LP5 (ADR 0154). The e2e data ends before today, so the line reaches past the last bar.
test('LP5: an alert on a trend line follows the line, and deleting the line asks about it', async ({
  page,
}) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => ({ x: box.x + x, y: box.y + y });
  const end = box.width - 90;

  // Pan the bars left: the empty space after the last bar takes the line's end.
  await page.mouse.move(at(end, 120).x, at(end, 120).y);
  await page.mouse.down();
  await page.mouse.move(at(end - 400, 120).x, at(end - 400, 120).y, { steps: 8 });
  await page.mouse.up();
  await page.keyboard.press('Alt+t');
  await page.mouse.click(at(300, 300).x, at(300, 300).y);
  await page.mouse.move(at(end, 200).x, at(end, 200).y, { steps: 4 });
  await page.mouse.click(at(end, 200).x, at(end, 200).y);
  const toolbar = page.getByRole('toolbar', { name: 'Trend line toolbar' });
  await toolbar.getByRole('button', { name: 'Add alert' }).click();

  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await expect(dialog.getByLabel('Watch')).toHaveValue('drawing');
  await expect(dialog).toContainText('The line is at');
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: /Created alert: Trend line, AAPL \w+: crossing/ }),
  ).toBeVisible();
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  const list = page.getByRole('region', { name: 'Your alerts' });
  await expect(list).toContainText(/Trend line, AAPL \w+: crossing/);

  // Moving the line moves the alert's level: the server arms it on the new anchors.
  const seen = (await alerts(page))[0]?.rule.seen;
  const mid = at((300 + end) / 2, 250);
  await page.mouse.move(mid.x, mid.y);
  await page.mouse.down();
  await page.mouse.move(mid.x, mid.y - 40, { steps: 4 });
  await page.mouse.up();
  await expect.poll(async () => (await alerts(page))[0]?.rule.seen).not.toBe(seen);

  // Del asks about the alert; Delete both removes the two.
  await page.keyboard.press('Delete');
  const ask = page.getByRole('alertdialog', { name: 'Delete Trend line and its alert?' });
  await expect(ask.getByRole('button', { name: 'Delete Trend line only' })).toBeVisible();
  await ask.getByRole('button', { name: 'Delete both' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Removed Trend line and 1 alert' }),
  ).toBeVisible();
  await expect.poll(async () => (await alerts(page)).length).toBe(0);
  await expect(list.getByRole('button', { name: 'Create alert' })).toBeVisible();
});

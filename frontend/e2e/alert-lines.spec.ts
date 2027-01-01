import { expect, test, type Page } from '@playwright/test';

import { chartInk } from './backdropPixels.ts';
import { clearDrawings, freshStart, present } from './fixtures.ts';

// QW3 (ADR 0251): the active price alerts as lines on the chart. The e2e data does not move, so
// none fires here (the backend's tests fire them, a moved one too).
interface Saved {
  id: string;
  title: string;
  active: boolean;
  rule: { level: number };
}

/** The alerts the e2e backend holds. */
async function alerts(page: Page): Promise<Saved[]> {
  return ((await (await page.request.get('/api/alerts')).json()) as { alerts: Saved[] }).alerts;
}
const level = async (page: Page) => (await alerts(page))[0]?.rule.level;

/** Right-click at `y` px of the chart; the menu's item that starts with `name`. */
async function menuItem(page: Page, y: number, name: string) {
  await page.getByTestId('chart-canvas').click({ button: 'right', position: { x: 300, y } });
  return page.getByRole('menuitem', { name: new RegExp(`^${name}`) });
}

/** An alert made at `y` px by the menu and the form; its level. */
async function createAt(page: Page, y: number): Promise<number> {
  const create = await menuItem(page, y, 'Create alert at');
  const price = present((await create.textContent())?.match(/[\d.]+$/)?.[0], 'a price');
  await create.click();
  const form = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await expect(form.getByLabel('Level')).toHaveValue(price);
  await form.getByRole('button', { name: 'Create alert' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Created alert' })).toBeVisible();
  return Number(price);
}

/** Drag from `from` to `to` px of the chart, holding the button until `release`. */
async function drag(page: Page, from: number, to: number) {
  const box = present(
    (await page.getByTestId('chart-canvas').boundingBox()) ?? undefined,
    'the chart',
  );
  await page.mouse.move(box.x + 300, box.y + from);
  await page.mouse.down();
  await page.mouse.move(box.x + 300, box.y + to, { steps: 5 });
}

test.beforeEach(async ({ page }) => {
  await clearDrawings(page); // another test may have left one
  for (const a of await alerts(page)) await page.request.delete(`/api/alerts/${a.id}`);
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  // The navigator comes a moment after the bars and makes the chart shorter: the lines move then.
  await expect(page.getByRole('slider', { name: 'Visible bars' })).toBeVisible();
});

test.afterEach(async ({ page }) => {
  for (const a of await alerts(page)) await page.request.delete(`/api/alerts/${a.id}`);
});

test('an alert is made by a right click, and its line dragged to another level', async ({
  page,
}) => {
  const color = await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue('--color-warning').trim(),
  );
  const ink = async () => present((await chartInk(page, [color]))[0], 'a count');
  expect(await ink()).toBe(0);
  const first = await createAt(page, 150);
  await expect.poll(ink).toBeGreaterThan(100);
  await page.screenshot({ path: 'test-results/alert-lines.png' });

  // Dragged down: saved once let go, in the same alert, with Undo.
  await drag(page, 150, 210);
  expect(await level(page)).toBe(first);
  await page.mouse.up();
  const toast = page.getByRole('status').filter({ hasText: 'Moved alert: AAPL crossing' });
  await expect(toast).toBeVisible();
  const moved = present(await level(page), 'a level');
  expect(moved).toBeLessThan(first);
  expect((await alerts(page))[0]?.title).toBe(`AAPL crossing ${String(moved)}`);
  await toast.getByRole('button', { name: 'Undo' }).click();
  await expect.poll(() => level(page)).toBe(first);

  // Esc puts it back; a slip of the hand moves nothing.
  await drag(page, 150, 210);
  await page.keyboard.press('Escape');
  await page.mouse.up();
  await drag(page, 150, 152);
  await page.mouse.up();
  expect(await level(page)).toBe(first);

  // Locked drawings lock the lines too: the drag pans nothing off the level.
  await page.getByRole('button', { name: 'Lock all drawings' }).click();
  await drag(page, 150, 210);
  await page.mouse.up();
  expect(await level(page)).toBe(first);
});

test('the line’s own menu edits, pauses and deletes its alert', async ({ page }) => {
  const first = await createAt(page, 150);
  await (await menuItem(page, 150, 'Edit alert at')).click();
  const form = page.getByRole('dialog', { name: 'Edit alert on AAPL' });
  await expect(form.getByLabel('Watch')).toHaveCount(0);
  await form.getByLabel('Condition').selectOption('Crossing up');
  await form.getByRole('button', { name: 'Save alert' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Changed alert' })).toBeVisible();
  expect(await alerts(page)).toEqual([
    expect.objectContaining({
      title: `AAPL crossing up ${String(first)}`,
      rule: { kind: 'price', direction: 'crossing_up', level: first },
    }),
  ]);

  await (await menuItem(page, 150, 'Pause alert at')).click();
  const paused = page.getByRole('status').filter({ hasText: 'Paused alert' });
  await expect(paused).toBeVisible();
  // The page reads the alerts again after the server has changed them: the line goes, and after
  // Undo it comes back, then.
  await expect(async () => {
    await page.keyboard.press('Escape');
    await expect(await menuItem(page, 150, 'Create alert at')).toBeVisible({ timeout: 500 });
  }).toPass();
  await page.keyboard.press('Escape');
  await paused.getByRole('button', { name: 'Undo' }).click();
  await expect.poll(async () => (await alerts(page))[0]?.active).toBe(true);

  await expect(async () => {
    await page.keyboard.press('Escape');
    await (await menuItem(page, 150, 'Delete alert at')).click({ timeout: 500 });
  }).toPass();
  await expect(page.getByRole('status').filter({ hasText: 'Deleted alert' })).toBeVisible();
  expect(await alerts(page)).toEqual([]);
});

test('no lines in Bar Replay or with the switch off', async ({ page }) => {
  await createAt(page, 150);
  await expect(await menuItem(page, 150, 'Edit alert at')).toBeVisible();
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: 'Start at a random bar' }).click();
  await expect(await menuItem(page, 150, 'Reset chart view')).toBeVisible();
  await expect(page.getByRole('menuitem', { name: /alert at/ })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await bar.getByRole('button', { name: 'Exit replay' }).click();
  await expect(await menuItem(page, 150, 'Edit alert at')).toBeVisible();
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Chart' }).click();
  await settings.getByRole('checkbox', { name: 'Alert lines' }).uncheck();
  await page.keyboard.press('Escape');
  await expect(await menuItem(page, 150, 'Create alert at')).toBeVisible();
  await expect(page.getByRole('menuitem', { name: /^Edit alert/ })).toHaveCount(0);
});

import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// The navigator under the chart (UT8): the loaded bars, the visible window as a box.

const strip = (page: Page) => page.getByTestId('chart-navigator');
const box = (page: Page) => page.getByRole('slider', { name: 'Visible bars' });
const latest = (page: Page) => page.getByRole('button', { name: 'Scroll to the latest bar' });

/** The box's left edge and width as shares of the strip. */
async function place(page: Page): Promise<{ left: number; width: number }> {
  const [s, b] = await Promise.all([strip(page).boundingBox(), box(page).boundingBox()]);
  if (s === null || b === null) throw new Error('no navigator');
  return { left: (b.x - s.x) / s.width, width: b.width / s.width };
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(box(page)).toBeVisible();
});

test("the box is the chart's window: a drag moves the chart, the chart's scroll moves the box", async ({
  page,
}) => {
  // The chart opens on its latest bars: the box sits at the strip's right end.
  const start = await place(page);
  expect(start.width).toBeLessThan(0.9);
  expect(start.left + start.width).toBeGreaterThan(0.95);
  await expect(latest(page)).toBeHidden();

  // Drag the box to the left: the chart goes back in time.
  const b = await box(page).boundingBox();
  if (b === null) throw new Error('no box');
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2 - 300, b.y + b.height / 2, { steps: 6 });
  // The dates of the box's edges show while it is dragged.
  await expect(box(page).getByText(/^\d{2}\/\d{2}\/\d{4} – \d{2}\/\d{2}\/\d{4}$/)).toBeVisible();
  await page.mouse.up();
  await expect(latest(page)).toBeVisible();
  const moved = await place(page);
  expect(moved.left).toBeLessThan(start.left - 0.1);
  expect(moved.width).toBeCloseTo(start.width, 1);

  // The chart's own way back: the box returns to the right end.
  await latest(page).click();
  await expect.poll(async () => (await place(page)).left).toBeCloseTo(start.left, 1);

  // The keys on the box: ← moves it back, End to the latest.
  await box(page).focus();
  await page.keyboard.press('ArrowLeft');
  await expect(latest(page)).toBeVisible();
  await page.keyboard.press('End');
  await expect(latest(page)).toBeHidden();
});

test('a click beside the box jumps there, and an edge drag zooms', async ({ page }) => {
  const start = await place(page);
  const s = await strip(page).boundingBox();
  if (s === null) throw new Error('no strip');
  await page.mouse.click(s.x + s.width * 0.2, s.y + s.height / 2);
  // The box follows the chart's next frame, not the click.
  const middle = async () => {
    const { left, width } = await place(page);
    return left + width / 2;
  };
  await expect.poll(middle).toBeCloseTo(0.2, 1);

  // Drag the box's left edge further left: a wider window.
  const b = await box(page).boundingBox();
  if (b === null) throw new Error('no box');
  await page.mouse.move(b.x + 1, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x - 60, b.y + b.height / 2, { steps: 4 });
  await page.mouse.up();
  await expect.poll(async () => (await place(page)).width).toBeGreaterThan(start.width);
});

test("a replay's strip ends at its cursor: no bar after it", async ({ page }) => {
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: /^Start date/ }).click();
  const calendar = page.getByRole('dialog', { name: 'Start date' });
  await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2024');
  await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jan');
  await calendar.getByRole('button', { name: '02/01/2024' }).click();
  await expect(box(page)).toHaveAttribute('aria-valuetext', / to 02\/01\/2024$/);
  // The replay bar rises above the strip instead of covering it.
  const barBox = await bar.boundingBox();
  const stripBox = await strip(page).boundingBox();
  expect(barBox !== null && stripBox !== null && barBox.y + barBox.height <= stripBox.y).toBe(true);
  await page.getByTestId('chart-canvas').click({ position: { x: 20, y: 20 } });
  await page.keyboard.press('Shift+ArrowRight');
  await expect(box(page)).toHaveAttribute('aria-valuetext', / to 03\/01\/2024$/);
});

test("a grid's small charts have none, and Settings › Chart turns it off", async ({ page }) => {
  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
  await expect(page.getByRole('group', { name: /^Chart \d: / })).toHaveCount(4);
  await expect(strip(page)).toHaveCount(0);
  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'One chart' }).click();
  await expect(strip(page)).toHaveCount(1);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Chart' }).click();
  await dialog.getByRole('checkbox', { name: 'Navigator under the chart' }).uncheck();
  await expect(strip(page)).toHaveCount(0);
});

test('a drag held at the left edge loads older bars and carries on without a jump', async ({
  page,
}) => {
  // AAPL has 6,500 daily bars; the first response holds the newest 5,000.
  const firstDate = async () => {
    const text = (await box(page).getAttribute('aria-valuetext')) ?? '';
    const [d, m, y] = text.slice(0, 10).split('/').map(Number);
    return Date.UTC(y ?? 0, (m ?? 1) - 1, d ?? 1);
  };
  const [s, b] = await Promise.all([strip(page).boundingBox(), box(page).boundingBox()]);
  if (s === null || b === null) throw new Error('no navigator');
  const y = s.y + s.height / 2;
  const older = page.waitForResponse((r) => r.url().includes('before='), { timeout: 20_000 });
  await page.mouse.move(b.x + b.width / 2, y);
  await page.mouse.down();
  await page.mouse.move(s.x + 2, y, { steps: 8 });
  await older;
  await expect(page.getByRole('status').filter({ hasText: 'Loading older bars' })).toBeHidden();
  const before = await firstDate();
  // Still held: the next moves go on from the window as it was, not 1,500 bars back.
  await page.mouse.move(s.x + 12, y);
  await page.mouse.move(s.x + 32, y);
  await page.mouse.up();
  expect(await firstDate()).toBeGreaterThanOrEqual(before);
});

test('a narrow box still moves by a drag in its middle', async ({ page }) => {
  const canvas = await page.getByTestId('chart-canvas').boundingBox();
  if (canvas === null) throw new Error('chart canvas not visible');
  await page.mouse.move(canvas.x + canvas.width / 2, canvas.y + canvas.height / 2);
  for (let i = 0; i < 20; i++) await page.mouse.wheel(0, -600);
  const [s, b] = await Promise.all([strip(page).boundingBox(), box(page).boundingBox()]);
  if (s === null || b === null) throw new Error('no navigator');
  expect(b.width).toBeLessThan(8);
  const y = s.y + s.height / 2;
  await page.mouse.move(b.x + b.width / 2, y);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2 - 200, y, { steps: 4 });
  await page.mouse.up();
  const after = await box(page).boundingBox();
  expect(after?.x).toBeLessThan(b.x - 150);
  expect(Math.abs((after?.width ?? 0) - b.width)).toBeLessThan(1);
});

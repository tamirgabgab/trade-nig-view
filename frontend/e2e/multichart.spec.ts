import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

// Several charts at once (G9): the grid menu, the active chart, the sync and the saved layout.

const charts = (page: Page) => page.getByRole('group', { name: /^Chart \d: / });
const chart = (page: Page, n: number) =>
  page.getByRole('group', { name: new RegExp(`^Chart ${String(n)}: `) });
const legend = (page: Page, n: number) => chart(page, n).getByLabel('Price legend');
const close = (page: Page, n: number) => legend(page, n).locator('[data-field="C"]');
const gridButton = (page: Page) => page.getByRole('button', { name: /^Chart grid: / });

async function pickGrid(page: Page, label: string): Promise<void> {
  await gridButton(page).click();
  await page.getByRole('menuitemradio', { name: label }).click();
}

async function toggleSync(page: Page, label: string): Promise<void> {
  await gridButton(page).click();
  await page.getByRole('menuitemcheckbox', { name: label }).click();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('two and four charts: each its own, the active one acts, Alt+1 to Alt+4', async ({ page }) => {
  // One chart: no grid groups (the single chart is as before).
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D');
  await expect(charts(page)).toHaveCount(0);

  await pickGrid(page, 'Four charts');
  await expect(gridButton(page)).toHaveAccessibleName('Chart grid: Four charts');
  await expect(charts(page)).toHaveCount(4);
  // A chart shown for the first time copies the active one's symbol and interval.
  for (const n of [1, 2, 3, 4]) await expect(legend(page, n)).toContainText('Apple Inc. · 1D');
  await expect(chart(page, 1)).toHaveAccessibleName(/\(active\)$/);

  // A click in chart 2 makes it the active one: the toolbar acts on it alone.
  await chart(page, 2)
    .getByTestId('chart-canvas')
    .click({ position: { x: 200, y: 150 } });
  await expect(chart(page, 2)).toHaveAccessibleName(/\(active\)$/);
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 week' })
    .click();
  await expect(legend(page, 2)).toContainText('Apple Inc. · 1W');
  await expect(legend(page, 1)).toContainText('Apple Inc. · 1D');

  // Alt+1 goes back to chart 1, and the toolbar shows its interval again.
  await page.keyboard.press('Alt+1');
  await expect(chart(page, 1)).toHaveAccessibleName(/\(active\)$/);
  await expect(
    page.getByRole('group', { name: 'Interval' }).getByRole('button', { name: '1 day' }),
  ).toHaveAttribute('aria-pressed', 'true');

  // Two side by side: charts 3 and 4 are hidden, kept for later; chart 2 keeps its interval.
  await pickGrid(page, 'Two charts side by side');
  await expect(charts(page)).toHaveCount(2);
  await expect(legend(page, 2)).toContainText('Apple Inc. · 1W');

  // No page scroll down to the narrow width (the grid button takes room in the top bar).
  for (const width of [1100, 1000, 960]) {
    await page.setViewportSize({ width, height: 800 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `overflow at ${String(width)} px`).toBeLessThanOrEqual(0);
  }
});

test('the crosshair and the symbol sync by time; turned off, they do not', async ({ page }) => {
  await pickGrid(page, 'Two charts side by side');
  await expect(charts(page)).toHaveCount(2);
  await expect(close(page, 2)).not.toBeEmpty();
  const latest = await close(page, 2).textContent();

  // The pointer on a bar of chart 1: chart 2 (same symbol and interval) shows that bar.
  const box = await chart(page, 1).getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('chart 1 has no box');
  await page.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.4, { steps: 4 });
  await expect(close(page, 2)).not.toHaveText(latest ?? '');
  await expect(close(page, 2)).toHaveText((await close(page, 1).textContent()) ?? '');
  await page.mouse.move(box.x + box.width * 0.4, 5); // off the charts: back to the last bar
  await expect(close(page, 2)).toHaveText(latest ?? '');

  await toggleSync(page, 'Sync crosshair');
  await page.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.4, { steps: 4 });
  await expect(close(page, 1)).not.toHaveText(latest ?? '');
  await expect(close(page, 2)).toHaveText(latest ?? '');

  // Symbol sync: the active chart's symbol goes to the other one.
  await toggleSync(page, 'Sync symbol');
  await page
    .getByTestId('chart-canvas')
    .first()
    .click({ position: { x: 200, y: 150 } });
  await page.keyboard.type('NVDA');
  await page.keyboard.press('Enter');
  await expect(legend(page, 1)).toContainText('NVIDIA Corporation · 1D');
  await expect(legend(page, 2)).toContainText('NVIDIA Corporation · 1D');
});

test('the time span syncs: chart 2 follows chart 1 back in time', async ({ page }) => {
  await pickGrid(page, 'Two charts stacked');
  await expect(charts(page)).toHaveCount(2);
  await expect(close(page, 2)).not.toBeEmpty();
  const latest = (n: number) =>
    chart(page, n).getByRole('button', { name: 'Scroll to the latest bar' });
  await expect(latest(2)).toBeHidden();

  // Drag chart 1 to the right (older bars): chart 2 leaves its latest bar too.
  const box = await chart(page, 1).getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('chart 1 has no box');
  await page.mouse.move(box.x + 200, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + 900, box.y + box.height / 2, { steps: 8 });
  await page.mouse.up();
  await expect(latest(1)).toBeVisible();
  await expect(latest(2)).toBeVisible();
  await latest(2).click();
  await expect(latest(1)).toBeHidden();
});

test('a layout keeps the grid, every chart and the active one across a reload', async ({
  page,
}) => {
  await pickGrid(page, 'Two charts side by side');
  await chart(page, 2)
    .getByTestId('chart-canvas')
    .click({ position: { x: 200, y: 150 } });
  await page.keyboard.type('MSFT');
  await page.keyboard.press('Enter');
  await expect(legend(page, 2)).toContainText('Microsoft Corporation · 1D');
  const layoutButton = page.getByRole('button', { name: /^Layout: / });
  // Saved a moment after the change.
  await expect
    .poll(async () => {
      const response = await page.request.get('/api/layouts/Unnamed');
      if (!response.ok()) return null;
      const saved = (await response.json()) as {
        grid: string;
        active: number;
        charts: { symbol: string }[];
      };
      return [saved.grid, saved.active, ...saved.charts.map((c) => c.symbol)];
    })
    .toEqual(['1x2', 1, 'AAPL', 'MSFT']);
  await expect(layoutButton).toHaveAttribute('aria-label', 'Layout: Unnamed, Saved');

  // A fresh browser (no local state) opens the layout from the backend.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(charts(page)).toHaveCount(2);
  await expect(legend(page, 1)).toContainText('Apple Inc. · 1D');
  await expect(legend(page, 2)).toContainText('Microsoft Corporation · 1D');
  await expect(chart(page, 2)).toHaveAccessibleName(/\(active\)$/);
});

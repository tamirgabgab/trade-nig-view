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
  for (const n of [1, 2, 3, 4]) await expect(legend(page, n)).toContainText('AAPL · 1D');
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
  await expect(legend(page, 2)).toContainText('AAPL · 1W');
  await expect(legend(page, 1)).toContainText('AAPL · 1D');

  // Alt+1 goes back to chart 1, and the toolbar shows its interval again.
  await page.keyboard.press('Alt+1');
  await expect(chart(page, 1)).toHaveAccessibleName(/\(active\)$/);
  await expect(
    page.getByRole('group', { name: 'Interval' }).getByRole('button', { name: '1 day' }),
  ).toHaveAttribute('aria-pressed', 'true');

  // Two side by side: charts 3 and 4 are hidden, kept for later; chart 2 keeps its interval.
  await pickGrid(page, 'Two charts side by side');
  await expect(charts(page)).toHaveCount(2);
  await expect(legend(page, 2)).toContainText('AAPL · 1W');

  // No page scroll down to the narrow width: what the bar leaves out is in its More menu (UX11).
  for (const width of [1280, 1100, 1000, 960, 850]) {
    await page.setViewportSize({ width, height: 800 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `overflow at ${String(width)} px`).toBeLessThanOrEqual(0);
  }
});

test('a small chart: one legend line, its indicators folded; More holds what the bar leaves out', async ({
  page,
}) => {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('SMA');
  // Enter picks the first option: wait for the filtered list (it lags on a busy machine).
  await expect(
    page.getByRole('dialog', { name: 'Indicators' }).getByRole('option').first(),
  ).toContainText('Simple Moving Average');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog', { name: 'Indicators' })).toBeHidden();
  // One chart alone keeps its full legend.
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await pickGrid(page, 'Four charts');
  await expect(charts(page)).toHaveCount(4);
  const first = legend(page, 1);
  await expect(first).toContainText(/^AAPL · 1D.*C[\d.,]+[+−]?[\d.,]+ \([+−]?[\d.,]+%\)/);
  await expect(first).not.toContainText('NASDAQ');
  await expect(first).not.toContainText('Vol');
  await expect(first.locator('[data-field="O"]')).toHaveCount(0);
  // One line high.
  expect((await first.boundingBox())?.height).toBeLessThan(48);

  // The indicator lines fold into one button, per chart.
  const fold = first.getByRole('button', { name: '1 indicator' });
  await expect(fold).toHaveAttribute('aria-expanded', 'false');
  await expect(first.getByText(/^SMA/)).toHaveCount(0);
  await fold.click();
  await expect(fold).toHaveAttribute('aria-expanded', 'true');
  await expect(first.getByText(/^SMA/)).toBeVisible();

  // The pointer on a bar: its O H L C.
  const box = await chart(page, 1).getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('chart 1 has no box');
  await page.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.5, { steps: 4 });
  await expect(first.locator('[data-field="O"]')).toBeVisible();
  await page.mouse.move(box.x + box.width * 0.4, 5);
  await expect(first.locator('[data-field="O"]')).toHaveCount(0);

  // Under 1440 px Undo leaves the bar for More; under 1000 px Compare and the layout too.
  const more = page.getByRole('button', { name: 'More', exact: true });
  await more.click();
  const menu = page.getByRole('menu', { name: 'More' });
  await expect(menu.getByRole('menuitem', { name: /^Undo/ })).toBeVisible();
  await expect(menu.getByRole('menuitem', { name: /^Save layout/ })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(more).toBeFocused();
  await page.setViewportSize({ width: 850, height: 800 });
  await expect(page.getByRole('button', { name: /^Layout: / })).toBeHidden();
  await more.click();
  await expect(menu.getByRole('menuitem', { name: /^Save layout/ })).toBeVisible();
  await menu.getByRole('menuitem', { name: 'Compare with another symbol' }).click();
  await expect(page.getByRole('dialog', { name: 'Compare with' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.setViewportSize({ width: 1440, height: 800 });
  await expect(more).toHaveCount(0);
});

test('the line between the charts drags; a double click halves the grid again', async ({
  page,
}) => {
  await pickGrid(page, 'Two charts side by side');
  await expect(charts(page)).toHaveCount(2);
  const width = async (n: number) => (await chart(page, n).boundingBox())?.width ?? 0;
  const half = await width(1);
  const line = page.getByRole('separator', { name: 'Resize the chart columns' });
  const box = await line.boundingBox();
  if (box === null) throw new Error('the line has no box');
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x - 150, box.y + box.height / 2, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => width(1)).toBeLessThan(half - 100);
  expect(await width(2)).toBeGreaterThan(half + 100);
  await line.dblclick();
  await expect.poll(() => width(1)).toBeCloseTo(half, 0);
});

test('at 1024 to 1099 px the side panel is docked, 280 px wide, beside the chart', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1050, height: 800 });
  const panel = page.locator('#side-panel');
  await expect(panel).toBeVisible();
  const side = await panel.boundingBox();
  const canvas = await page.getByTestId('chart-canvas').boundingBox();
  if (side === null || canvas === null) throw new Error('no box');
  expect(side.width).toBeCloseTo(280, 0);
  // Beside the chart, not over it.
  expect(canvas.x + canvas.width).toBeLessThanOrEqual(side.x + 1);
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
  await expect(legend(page, 1)).toContainText('NVDA · 1D');
  await expect(legend(page, 2)).toContainText('NVDA · 1D');
});

test('a symbol from the watchlist beside the chart, then in the other chart', async ({ page }) => {
  // FL1 (ADR 0245): the symbol menu, with one chart shown and with two.
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
  const row = (symbol: string) => page.locator(`tr[data-symbol="${symbol}"]`);
  const pick = (name: string) => page.getByRole('menuitem', { name, exact: true }).click();
  await row('NVDA').click({ button: 'right' });
  await pick('Open beside the chart');
  await expect(charts(page)).toHaveCount(2);
  await expect(legend(page, 1)).toContainText('AAPL · 1D');
  await expect(legend(page, 2)).toContainText('NVDA · 1D');
  await expect(chart(page, 2)).toHaveAccessibleName(/\(active\)$/);

  await row('MSFT').click({ button: 'right' });
  await pick('Open in chart 1 (AAPL)');
  await expect(legend(page, 1)).toContainText('MSFT · 1D');
  await expect(legend(page, 2)).toContainText('NVDA · 1D');
  await expect(chart(page, 1)).toHaveAccessibleName(/\(active\)$/);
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

test('opened again, the charts share one span whatever came since on each (QW7-9)', async ({
  page,
}) => {
  await pickGrid(page, 'Two charts stacked');
  await chart(page, 2)
    .getByTestId('chart-canvas')
    .click({ position: { x: 200, y: 100 } });
  await page.keyboard.type('MSFT');
  await page.keyboard.press('Enter');
  await expect(legend(page, 2)).toContainText('MSFT · 1D');
  await page.keyboard.press('Alt+1');
  await expect(chart(page, 1)).toHaveAccessibleName(/\(active\)$/);
  const latest = (n: number) =>
    chart(page, n).getByRole('button', { name: 'Scroll to the latest bar' });
  await expect(close(page, 1)).not.toBeEmpty();
  await expect(close(page, 2)).not.toBeEmpty();
  const box = await chart(page, 1).getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('chart 1 has no box');
  await page.mouse.move(box.x + 200, box.y + box.height / 2);
  await page.mouse.down();
  const saved = page.waitForResponse(
    (r) => r.request().method() === 'PUT' && r.url().includes('/api/layouts/'),
  );
  await page.mouse.move(box.x + 900, box.y + box.height / 2, { steps: 8 });
  await page.mouse.up();
  await expect(latest(2)).toBeVisible();
  await saved;

  // As if chart 2's market had traded since and chart 1's had not: its last bar seen was its
  // newest. Its bars arrive after chart 1's, so nothing of chart 1's moves it afterwards.
  await page.route('**/api/layouts/Unnamed', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    const response = await route.fetch();
    const doc = (await response.json()) as { charts: { visible_range: { ahead?: number } }[] };
    const second = doc.charts[1];
    if (second === undefined) throw new Error('no chart 2 in the layout');
    second.visible_range.ahead = 5;
    return route.fulfill({ response, json: doc });
  });
  await page.route(/\/api\/bars\?.*symbol=MSFT/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    return route.fallback();
  });
  await reload(page);
  await expect(charts(page)).toHaveCount(2);
  await expect(latest(1)).toBeVisible();
  await expect(close(page, 2)).not.toBeEmpty();
  await expect(latest(2)).toBeVisible();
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
  await expect(legend(page, 2)).toContainText('MSFT · 1D');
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
  await expect(legend(page, 1)).toContainText('AAPL · 1D');
  await expect(legend(page, 2)).toContainText('MSFT · 1D');
  await expect(chart(page, 2)).toHaveAccessibleName(/\(active\)$/);
});

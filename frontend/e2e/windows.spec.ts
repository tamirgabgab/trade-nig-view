import { expect, test, type Page } from '@playwright/test';

import { clearDrawings, freshStart } from './fixtures.ts';

// DH7 (ADR 0297): the app's windows on one browser. The main one leads; a chart window follows it,
// and a page's window sends it the symbols clicked there. Real windows, over a real channel.

const legend = (window: Page) => window.getByLabel('Price legend');
const follow = (window: Page) => window.getByRole('button', { name: 'Follow the main window' });
const close = (window: Page) => legend(window).locator('[data-field="C"]');

async function pick(window: Page, symbol: string): Promise<void> {
  await window.getByRole('button', { name: /^Symbol search/ }).click();
  await window.keyboard.type(symbol);
  await window
    .getByRole('option', { name: new RegExp(`^${symbol}\\b`) })
    .first()
    .click();
}

async function open(page: Page, address: string): Promise<Page> {
  const window = await page.context().newPage();
  await window.goto(address);
  return window;
}

async function option(second: Page, name: string): Promise<void> {
  await second.getByRole('button', { name: 'What follows' }).click();
  await second.getByRole('menuitemcheckbox', { name }).click();
  await second.keyboard.press('Escape');
  await second.mouse.move(5, 5); // each window here has a mouse: off the chart, as when it is in the other
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(legend(page)).toContainText('Apple Inc.');
});

test.afterEach(async ({ context }) => {
  // Another window's page may be closed by the test: one of its own.
  await clearDrawings(await context.newPage(), 'AAPL');
});

test('the interval and the crosshair follow when asked, and not before', async ({ page }) => {
  const second = await open(page, '/?window=follow#/chart');
  await expect(legend(second)).toContainText('Apple Inc.');
  const latest = (await close(second).textContent()) ?? '';
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('the chart has no box');
  const hover = async () => {
    await page.mouse.move(box.x + 5, 5);
    await page.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.4, { steps: 4 });
    await expect(close(page)).not.toHaveText(latest);
  };
  await page.getByRole('button', { name: '1 week', exact: true }).click();
  await expect(legend(page)).toContainText('1W');
  await hover();
  await expect(legend(second)).toContainText('1D');
  await expect(close(second)).toHaveText(latest);

  /** Both windows show the same bar. */
  const same = () =>
    expect
      .poll(async () => (await close(second).textContent()) === (await close(page).textContent()))
      .toBe(true);
  await option(second, 'Its interval too');
  await expect(legend(second)).toContainText('1W');
  await option(second, 'Its crosshair too');
  await hover();
  await same();
  await expect(close(second)).not.toHaveText(latest);
  await page.mouse.move(box.x + 5, 5); // off the chart: the last bar again
  await same();
  // Both are kept for the next time.
  await second.reload();
  await second.getByRole('button', { name: 'What follows' }).click();
  await expect(second.getByRole('menuitemcheckbox', { name: 'Its crosshair too' })).toBeChecked();
});

test('the main window closed and opened again; a replay here makes the next symbol wait', async ({
  page,
}) => {
  const second = await open(page, '/?window=follow#/chart');
  await expect(follow(second)).toHaveText(/^Following/);
  await second.getByRole('button', { name: 'Replay', exact: true }).click();
  await pick(page, 'NVDA');
  await expect(follow(second)).toHaveText(/^NVDA waits/);
  await expect(legend(second)).toContainText('Apple Inc.');
  await second.getByRole('button', { name: 'Exit replay' }).click();
  await expect(legend(second)).toContainText('NVIDIA');

  await page.goto('about:blank');
  await expect(follow(second)).toHaveText(/^No main window/);
  await expect(legend(second)).toContainText('NVIDIA');
  await page.goto('/#/chart');
  await expect(follow(second)).toHaveText(/^Following/);
  await pick(page, 'MSFT');
  await expect(legend(second)).toContainText('Microsoft');
});

test('the look of each window is its own, and the main one’s layout is not touched', async ({
  page,
}) => {
  const second = await open(page, '/?window=follow#/chart');
  await expect(legend(second)).toContainText('Apple Inc.');
  await second.keyboard.press('Control+k');
  await second.keyboard.type('add ema');
  await second.keyboard.press('Enter');
  await expect(second.getByLabel('Indicators on the chart')).toContainText('EMA');
  const layouts = async () => {
    const got = await page.request.get('/api/layouts/Second%20window');
    if (!got.ok()) return null;
    const { charts } = (await got.json()) as { charts: { indicators: { id: string }[] }[] };
    return JSON.stringify(charts[0]?.indicators.map((i) => i.id));
  };
  await expect.poll(layouts).toEqual('["ema"]');
  await page.reload();
  await expect(legend(page)).toContainText('Apple Inc.');
  await expect(page.getByRole('main').getByText(/^EMA/)).toHaveCount(0);
  await second.reload();
  await expect(second.getByLabel('Indicators on the chart')).toContainText('EMA');
});

test('a page’s window charts a symbol itself when no main window is open', async ({ page }) => {
  const markets = await open(page, '/?window=page#/markets');
  await page.close();
  const region = markets.getByRole('region', { name: 'Markets' });
  await region.getByRole('button', { name: /^NVDA/ }).first().click();
  await expect(legend(markets)).toContainText('NVIDIA');
});

test('a drawing made in one window is in the other at once, and the next edit there builds on it', async ({
  page,
}) => {
  const second = await open(page, '/?window=follow#/chart');
  await expect(legend(second)).toContainText('Apple Inc.');
  const draw = async (window: Page, at: number) => {
    const box = await window.getByTestId('chart-canvas').boundingBox();
    if (box === null) throw new Error('the chart has no box');
    await window.keyboard.press('Alt+h'); // a horizontal line: one click
    await window.mouse.click(box.x + box.width * 0.4, box.y + box.height * at);
  };
  const saved = async () => {
    const got = await page.request.get('/api/drawings/AAPL');
    return ((await got.json()) as { drawings: unknown[] }).drawings.length;
  };
  const before = await saved();
  await draw(page, 0.3);
  await expect.poll(saved).toBe(before + 1);
  await second.waitForTimeout(500); // the other window reads it
  await draw(second, 0.6);
  await expect.poll(saved).toBe(before + 2);
  await expect(second.getByText('changed in another window')).toHaveCount(0);
  await page.waitForTimeout(500);
  await draw(page, 0.45);
  await expect.poll(saved).toBe(before + 3);
  // Undo in the second window takes its own line back, and the main window's two stay.
  await second.waitForTimeout(500);
  await second.keyboard.press('Control+z');
  await expect.poll(saved).toBe(before + 2);
  await page.waitForTimeout(500);
  await page.keyboard.press('Control+z');
  await expect.poll(saved).toBe(before + 1);
});

test('a symbol sent to the main window waits for its open dialog; its tab opens there', async ({
  page,
}) => {
  const markets = await open(page, '/?window=page#/markets');
  const region = markets.getByRole('region', { name: 'Markets' });
  await page.keyboard.press('Alt+a');
  await expect(page.getByRole('dialog', { name: /alert/i })).toBeVisible();
  await region.getByRole('button', { name: /^NVDA/ }).first().click();
  await expect(page.getByText(/^NVDA waits:/)).toBeVisible();
  await expect(legend(page)).toContainText('Apple Inc.');
  await page.keyboard.press('Escape');
  await expect(legend(page)).toContainText('NVIDIA');
  await expect(region).toBeVisible();
});

import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

const legend = (page: Page) => page.getByLabel('Price legend');
const layoutButton = (page: Page) => page.getByRole('button', { name: /^Layout: / });

async function drawings(page: Page, symbol: string) {
  const response = await page.request.get(`/api/drawings/${symbol}`);
  return ((await response.json()) as { drawings: { id: string }[] }).drawings;
}

async function addIndicator(page: Page, query: string) {
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type(query);
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(legend(page).locator('[data-field="C"]')).toBeVisible();
});

test.afterEach(async ({ page }) => {
  // Leave NVDA without drawings for the other tests.
  const doc = (await (await page.request.get('/api/drawings/NVDA')).json()) as { revision: number };
  await page.request.put('/api/drawings/NVDA', { data: { revision: doc.revision, drawings: [] } });
});

test("a reload opens this browser's chart before the stored layout is read (ER5)", async ({
  page,
}) => {
  await page.getByRole('row', { name: /^NVDA/ }).click();
  await page.getByRole('button', { name: '1 week' }).click();
  await expect(legend(page)).toContainText('NVIDIA Corporation · 1W');
  // The stored layout never arrives: what opens can only be the copy in localStorage.
  await page.route('**/api/layouts/**', (route) => route.abort());
  await reload(page);
  await expect(legend(page)).toContainText('NVIDIA Corporation · 1W');
});

test('a reload keeps the free space right of the last bar (QW7-9)', async ({ page }) => {
  await expect(page.getByRole('slider', { name: 'Visible bars' })).toBeVisible();
  // The stored layout is read: its view, arriving later, would undo the pull below.
  await expect(layoutButton(page)).toHaveAccessibleName(/, saved$/i);
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const close = legend(page).locator('[data-field="C"]');
  const last = await close.innerText();
  // Off the bars the legend is the last bar's; on an older bar it is that bar's.
  const spaceAt = async (fromRight: number) => {
    await page.mouse.move(box.x + box.width - fromRight, box.y + 200);
    await page.waitForTimeout(150); // one frame of the crosshair
    return (await close.innerText()) === last;
  };
  expect(await spaceAt(250)).toBe(false);
  // Pull the chart 300 px to the left: that much room is free now.
  const saved = page.waitForResponse(
    (r) => r.request().method() === 'PUT' && r.url().includes('/api/layouts/'),
  );
  await page.mouse.move(box.x + 500, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 200, box.y + 200, { steps: 6 });
  await page.mouse.up();
  await saved;
  await expect.poll(() => spaceAt(250)).toBe(true); // a slow runner draws it later

  await reload(page);
  await expect(page.getByRole('slider', { name: 'Visible bars' })).toBeVisible();
  await expect.poll(() => spaceAt(250)).toBe(true);
  await expect(page.getByRole('button', { name: 'Scroll to the latest bar' })).toBeHidden();
});

test('a symbol clicked in a page’s own window keeps what the main window added meanwhile (FL1)', async ({
  page,
  context,
}) => {
  const stored = async () => {
    const layout = (await (await page.request.get('/api/layouts/Unnamed')).json()) as {
      charts?: { symbol: string; indicators: { id: string }[] }[]; // none before the first save
    };
    const chart = layout.charts?.[0];
    return `${String(chart?.symbol)}: ${chart?.indicators.map((i) => i.id).join(' ') ?? ''}`;
  };
  const other = await context.newPage();
  const saves: string[] = [];
  other.on('request', (r) => {
    if (r.method() === 'PUT' && r.url().includes('/api/layouts/')) saves.push(r.url());
  });
  const read = other.waitForResponse('**/api/layouts/Unnamed');
  await other.goto('/#/markets');
  await read;
  const mover = other
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'NVDA', exact: true });
  await expect(mover).toBeVisible();

  await addIndicator(page, 'rsi');
  await expect.poll(stored).toMatch(/^AAPL: .*rsi/);
  expect(saves).toEqual([]); // nothing was chosen in it
  await mover.click();
  await expect(legend(other)).toContainText('NVIDIA Corporation');
  await expect(other.getByText('RSI 14', { exact: false }).first()).toBeVisible();
  await expect.poll(stored).toMatch(/^NVDA: .*rsi/);

  // Back on its page, and again.
  await other.getByRole('button', { name: 'Markets', exact: true }).click();
  await addIndicator(page, 'ema');
  await expect.poll(stored).toMatch(/^AAPL: .*ema/); // the main window's own chart
  await other
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'AAPL', exact: true })
    .click();
  await mover.waitFor({ state: 'hidden' });
  await expect(other.getByRole('list', { name: 'Indicators on the chart' })).toContainText('EMA 9');
  await expect.poll(stored).toMatch(/^AAPL: .*ema/);
  await other.close();
});

test('a configured workspace survives a reload; undo and redo; layouts and watchlists', async ({
  page,
}) => {
  // Symbol, interval, two indicators, three horizontal lines.
  await page.getByRole('row', { name: /^NVDA/ }).click();
  await page.getByRole('button', { name: '1 week' }).click();
  await expect(legend(page)).toContainText('NVIDIA Corporation · 1W');
  await addIndicator(page, 'ema');
  await addIndicator(page, 'rsi');
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  for (const y of [150, 250, 350]) {
    await page.keyboard.press('Alt+h');
    await page.mouse.click(box.x + 300, box.y + y);
  }
  await expect.poll(async () => (await drawings(page, 'NVDA')).length).toBe(3);
  await expect(layoutButton(page)).toHaveAttribute('aria-label', 'Layout: Unnamed, Saved');

  await reload(page);
  await expect(legend(page)).toContainText('NVIDIA Corporation · 1W');
  await expect(page.getByRole('list', { name: 'Indicators on the chart' })).toContainText('EMA 9');
  await expect(page.getByText('RSI 14', { exact: false }).first()).toBeVisible();
  // The bars are in (the navigator comes with them): a line has nothing to stand on before.
  await expect(page.getByRole('slider', { name: 'Visible bars' })).toBeVisible();
  // The three lines are loaded: before that the chart ignores a drawing click (slow on Windows).
  await page.getByRole('button', { name: 'Remove objects' }).click();
  await expect(page.getByRole('menuitem', { name: 'Remove 3 drawings…' })).toBeVisible();
  await page.keyboard.press('Escape');

  // One history: undo the last line, then the interval switch; redo both.
  await page.mouse.click(box.x + 10, box.y + 10);
  await page.keyboard.press('Alt+h');
  await page.mouse.click(box.x + 300, box.y + 450);
  await expect.poll(async () => (await drawings(page, 'NVDA')).length).toBe(4);
  await page.keyboard.press('Control+z');
  await expect.poll(async () => (await drawings(page, 'NVDA')).length).toBe(3);
  await page.keyboard.press('Control+y');
  await expect.poll(async () => (await drawings(page, 'NVDA')).length).toBe(4);

  // Rename the layout, make a copy, change it, open the first again.
  await layoutButton(page).click();
  await page.getByRole('menuitem', { name: 'Rename…' }).click();
  await page.getByLabel('Layout name').fill('Swing');
  await page.getByRole('button', { name: 'Rename layout' }).click();
  await expect(layoutButton(page)).toHaveAttribute('aria-label', /^Layout: Swing, /);
  await layoutButton(page).click();
  await page.getByRole('menuitem', { name: 'Make a copy…' }).click();
  await page.getByRole('button', { name: 'Save copy' }).click();
  await expect(layoutButton(page)).toHaveAttribute('aria-label', /^Layout: Swing copy/);
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 day' })
    .click();
  await expect(legend(page)).toContainText('· 1D ·');
  await expect(layoutButton(page)).toHaveAttribute('aria-label', 'Layout: Swing copy, Saved');
  await layoutButton(page).click();
  await page.getByRole('menuitem', { name: 'Open layout…' }).click();
  await page.getByRole('button', { name: /^Swing NVDA · 1W/ }).click();
  await expect(legend(page)).toContainText('NVIDIA Corporation · 1W');

  // A new watchlist with one symbol, still there after a reload.
  await page.getByRole('button', { name: /^Watchlist: / }).click();
  await page.getByRole('menuitem', { name: 'Create a new list…' }).click();
  await page.getByLabel('List name').fill('Tech');
  await page.getByRole('button', { name: 'Create list' }).click();
  await page.getByRole('button', { name: 'Add symbol to the watchlist' }).click();
  await page.keyboard.type('NVDA');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('row', { name: /^NVDA/ })).toBeVisible();
  await reload(page);
  await expect(page.getByRole('button', { name: 'Watchlist: Tech' })).toBeVisible();
  await expect(page.locator('tr[data-symbol]')).toHaveCount(1);
});

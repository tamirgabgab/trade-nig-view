import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

/** DH2 (ADR 0292): a page opened first does not load the chart under it; the chart comes with its
 *  first visit, or with the first thing on a page that needs its bars, and then stays. */

/** Opens `address` as a window opened on it, and gives the paths it asks of the server. */
async function openAt(page: Page, address: string): Promise<string[]> {
  await page.goto('about:blank');
  const asked: string[] = [];
  page.on('request', (r) => {
    const { pathname } = new URL(r.url());
    if (pathname.startsWith('/api/')) asked.push(pathname);
  });
  await page.goto(`/${address}`);
  await page.waitForLoadState('networkidle');
  return asked;
}
const ofBars = (asked: string[]) => asked.filter((path) => path.startsWith('/api/bars'));

const PAGES = 'calendar planner portfolio screener today markets board wall sectors agents'.split(
  ' ',
);
const charts = (page: Page) => page.locator('#chart-main canvas');

async function runCommand(page: Page, name: string): Promise<void> {
  await page.keyboard.press('Control+k');
  await page.keyboard.type(name);
  await page.getByRole('option', { name }).first().click();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('no page loads the chart’s bars under it', async ({ page }) => {
  test.setTimeout(90_000);
  for (const view of PAGES) {
    expect(ofBars(await openAt(page, `#/${view}`)), view).toEqual([]);
    await expect(charts(page), view).toHaveCount(0);
  }
});

test('the chart comes with its first visit, and then stays as it was left', async ({ page }) => {
  const asked = await openAt(page, '#/calendar');
  // A learn page is read over a page, with no chart.
  await runCommand(page, 'Learn: Simple Moving Average');
  await expect(page.getByRole('complementary', { name: 'Simple Moving Average' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(charts(page)).toHaveCount(0);

  await page.keyboard.press('Alt+Shift+1');
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d\d/);
  await expect(page.getByRole('toolbar', { name: 'Sidebar widgets' })).toBeVisible();
  await page.waitForLoadState('networkidle');
  await charts(page)
    .first()
    .evaluate((canvas) => {
      canvas.dataset['same'] = 'yes';
    });
  const once = ofBars(asked).length;
  expect(once).toBeGreaterThan(0);

  await runCommand(page, 'Open calendar');
  await expect(page.getByRole('region', { name: 'Calendar', exact: true })).toBeVisible();
  await runCommand(page, 'Go to chart');
  await expect(charts(page).first()).toHaveAttribute('data-same', 'yes');
  expect(ofBars(asked)).toHaveLength(once);
});

test('what needs the chart’s bars on a page loads them', async ({ page }) => {
  await openAt(page, '#/calendar');
  const download = page.waitForEvent('download');
  await runCommand(page, 'Download CSV: bars');
  expect((await download).suggestedFilename()).toMatch(/^AAPL.*\.csv$/);

  await openAt(page, '#/calendar');
  await runCommand(page, 'Create alert…');
  const alert = page.getByRole('dialog', { name: /Create alert/ });
  await expect(alert.getByRole('spinbutton', { name: 'Level' })).toHaveValue(/^\d+\.\d\d$/);
  await page.keyboard.press('Escape');

  await openAt(page, '#/calendar');
  await runCommand(page, 'Draw an earlier period');
  const period = page.getByRole('dialog', { name: /earlier period/ });
  await expect(period.getByRole('combobox', { name: 'Period' })).toHaveValue('2025');

  await openAt(page, '#/calendar');
  await runCommand(page, 'Place the cursors');
  await expect(page.getByText(/^A$/).first()).toBeVisible();
});

/** The saved layout: AAPL with a tall RSI, left on June 2024. */
async function saveLayout(page: Page): Promise<void> {
  const chart = {
    symbol: 'AAPL',
    interval: '1D',
    chart_type: 'candles',
    scale_mode: 'normal',
    indicators: [{ uid: 'rsi-1', id: 'rsi', params: {}, pane_stretch: 2.5 }],
    visible_range: { from: '2024-06-03', to: '2024-06-28' },
  };
  // The window just left may still be saving its own.
  await expect(async () => {
    const now = await page.request.get('/api/layouts/Unnamed');
    const { revision = 0 } = (await now.json()) as { revision?: number };
    const put = await page.request.put('/api/layouts/Unnamed', {
      data: { revision, charts: [chart] },
    });
    expect(put.ok(), await put.text()).toBe(true);
  }).toPass();
}
interface Saved {
  symbol: string;
  indicators: { id: string; pane_stretch: number | null }[];
  visible_range: { from: string; to: string } | null;
}
/** The first chart as Ctrl+S saves it. */
async function saveNow(page: Page): Promise<Saved> {
  const put = page.waitForResponse(
    (r) => r.request().method() === 'PUT' && r.url().includes('/api/layouts/'),
  );
  await page.keyboard.press('Control+s');
  const { charts } = (await (await put).json()) as { charts: Saved[] };
  const [chart] = charts;
  if (chart === undefined) throw new Error('no chart in the layout');
  return chart;
}
const height = (chart: Saved, id: string) =>
  chart.indicators.find((i) => i.id === id)?.pane_stretch ?? 0;

test.describe('a chart not loaded yet, with a layout', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('about:blank'); // its own save does not follow this one
    await saveLayout(page);
  });

  test('the bars’ CSV waits for its indicators too', async ({ page }) => {
    await openAt(page, '#/calendar');
    const download = page.waitForEvent('download');
    await runCommand(page, 'Download CSV: bars');
    expect((await download).suggestedFilename()).toMatch(/^AAPL.*\.csv$/);
  });

  test('a range picked on a page wins over the view the layout was left on', async ({ page }) => {
    await openAt(page, '#/calendar');
    await runCommand(page, 'Show 1 year');
    await page.keyboard.press('Alt+Shift+1');
    await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d\d/);
    await expect
      .poll(async () => (await saveNow(page)).visible_range?.from.slice(0, 4))
      .toBe('2025');
    expect(height(await saveNow(page), 'rsi')).toBeCloseTo(2.5);
  });

  test('a symbol opened from a page keeps the heights of the panes', async ({ page }) => {
    await openAt(page, '#/symbol/JPM');
    await page.getByRole('button', { name: 'Open JPM on the chart' }).click();
    await expect(page.getByLabel('Price legend')).toContainText('JPMorgan');
    await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d\d/);
    await page.waitForLoadState('networkidle');
    const saved = await saveNow(page);
    expect(saved.symbol).toBe('JPM');
    expect(height(saved, 'rsi')).toBeCloseTo(2.5);
  });

  test('a template applied on a page brings its panes’ heights', async ({ page }) => {
    const list = (await (await page.request.get('/api/indicators')).json()) as {
      id: string;
      version: number;
      params: { name: string; default: unknown }[];
    }[];
    const macd = list.find((i) => i.id === 'macd');
    const params = Object.fromEntries((macd?.params ?? []).map((p) => [p.name, p.default]));
    const item = { id: 'macd', version: macd?.version ?? 0, params, pane_stretch: 3 };
    const put = await page.request.put('/api/templates/Tall', {
      data: { revision: 0, items: [item] },
    });
    expect(put.ok(), await put.text()).toBe(true);
    await openAt(page, '#/calendar');
    await runCommand(page, 'Apply template: Tall (Add)');
    await page.keyboard.press('Alt+Shift+1');
    await expect.poll(async () => height(await saveNow(page), 'macd')).toBeCloseTo(3);
    const saved = await saveNow(page);
    expect(height(saved, 'rsi')).toBeCloseTo(2.5);
  });

  test('its drawings are read on a page, where the chat may add to them', async ({ page }) => {
    expect(await openAt(page, '#/calendar')).toContain('/api/drawings/AAPL');
  });
});

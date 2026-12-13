import { expect, test, type Page } from '@playwright/test';

import { adjusted, dailyRows, freshStart, price } from './fixtures.ts';

/** LP8 (ADR 0160): an indicator from a longer interval on the chart's bars. */

/** Reference EMA (SMA seed, alpha = 2/(n+1)), independent of the backend implementation. */
function ema(values: readonly number[], n: number): number {
  let level = values.slice(0, n).reduce((a, b) => a + b, 0) / n;
  for (const value of values.slice(n)) level += (2 / (n + 1)) * (value - level);
  return level;
}

const indicators = (page: Page) => page.getByRole('list', { name: 'Indicators on the chart' });
const NEW_YORK = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' });
const sessionDay = (seconds: number) => NEW_YORK.format(new Date(seconds * 1000));

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
});

/** The chart on 1h with an EMA 20 computed on daily bars. */
async function dailyEmaOnHours(page: Page) {
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 hour' })
    .click();
  await expect(page.getByLabel('Price legend')).toContainText('· 1h ·');
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('ema');
  await expect(dialog.getByRole('option').first()).toContainText('Exponential Moving Average');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  const row = indicators(page).getByRole('listitem').first();
  await row.getByRole('button', { name: 'Edit settings: EMA 9' }).click();
  const panel = page.getByRole('dialog', { name: /EMA/ });
  await panel.getByRole('spinbutton', { name: 'Length' }).fill('20');
  await panel.getByRole('combobox', { name: 'Interval' }).selectOption('1D');
  await expect(row).toContainText('EMA 20 (1D)');
  await panel.getByRole('button', { name: 'Close', exact: true }).click();
  await page.mouse.move(0, 0);
  return row;
}

test('a daily EMA 20 on a 1h chart: the hand-computed value, changing once a session', async ({
  page,
}) => {
  const row = await dailyEmaOnHours(page);
  // The newest hour is Friday 2026-11-20's: it shows the EMA of the days closed before it.
  const closes = dailyRows('AAPL.csv')
    .filter((r) => r.date < '2026-11-20')
    .map((r) => adjusted(r).close);
  await expect(row.locator('[data-output="ma"]')).toHaveText(price(ema(closes, 20)));

  // The series the chart draws: one value per session, stepping only where a session starts.
  const response = await page.request.post('/api/indicators/compute', {
    data: {
      symbol: 'AAPL',
      interval: '1h',
      id: 'ema',
      params: { length: 20 },
      indicator_interval: '1D',
    },
  });
  expect(response.ok()).toBe(true);
  const body = (await response.json()) as { time: number[]; outputs: { ma: (number | null)[] } };
  const values = body.outputs.ma;
  const steps = values.flatMap((v, k) => (k > 0 && v !== values[k - 1] ? [k] : []));
  expect(steps.length).toBeGreaterThan(5);
  for (const k of steps) {
    expect(sessionDay(body.time[k] ?? 0)).not.toBe(sessionDay(body.time[k - 1] ?? 0));
  }

  // Back on a daily chart the hourly-bar setting is kept, drawn on the days as any EMA 20.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 day' })
    .click();
  await expect(row).toContainText('EMA 20 (1D)');
  const all = dailyRows('AAPL.csv').map((r) => adjusted(r).close);
  await expect(row.locator('[data-output="ma"]')).toHaveText(price(ema(all, 20)));
  // On a weekly chart it cannot be drawn: the legend says why.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 week' })
    .click();
  await expect(row).toContainText('Needs a chart shorter than 1D');
});

test('an alert made from the daily EMA watches the daily EMA', async ({ page }) => {
  await dailyEmaOnHours(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Alt+A');
  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await dialog.getByRole('combobox', { name: 'Watch' }).selectOption('EMA 20 (1D)');
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await expect(dialog).toBeHidden();
  const alerts = (await (await page.request.get('/api/alerts')).json()) as {
    alerts: {
      id: string;
      rule: { interval?: string; indicators?: { id: string; interval: string }[] };
    }[];
  };
  const alert = alerts.alerts.find((a) => a.rule.indicators?.length);
  expect(alert?.rule.interval).toBe('1h');
  expect(alert?.rule.indicators?.[0]).toMatchObject({ id: 'ema', interval: '1D' });
  // The e2e backend is shared: the alert goes, as alerts.spec.ts's does (scan.spec.ts expects none).
  const deleted = await page.request.delete(`/api/alerts/${alert?.id ?? ''}`);
  expect(deleted.ok()).toBe(true);
});

test('a Swing strategy may read 4h: listed as context, and its backtest runs on it', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('radiogroup', { name: 'Trader profile' })
    .getByRole('radio', { name: 'Swing' })
    .click();
  await tab.getByRole('button', { name: 'About the Swing profile' }).click();
  await expect(page.getByText('4h, 1D, 1W, 1M (once its bar has closed)')).toBeVisible();

  const strategy = {
    kind: 'rules',
    profile: 'swing',
    indicators: [{ id: 'sma', params: { length: 2 }, interval: '4h' }],
    long: {
      entry: [[{ left: { price: 'close' }, op: 'gt', right: { indicator: 0, output: 'ma' } }]],
      exit: [[{ left: { price: 'close' }, op: 'lt', right: { indicator: 0, output: 'ma' } }]],
    },
  };
  const response = await page.request.post('/api/backtest', { data: { symbol: 'AAPL', strategy } });
  expect(response.ok()).toBe(true);
  const body = (await response.json()) as { interval: string; strategy: { trades: number } };
  expect(body.interval).toBe('1h');
  expect(body.strategy.trades).toBeGreaterThan(0);
});

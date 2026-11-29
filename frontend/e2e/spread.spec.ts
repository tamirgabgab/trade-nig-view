import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// The e2e backend is offline (no Alpaca): the symbols, the 5s bars and the spread are mocked.
const OPEN = Date.parse('2026-11-24T14:30:00Z') / 1000; // 09:30 New York
const STEP = 5;
const BARS = Array.from({ length: 120 }, (_, i) => ({
  time: OPEN + STEP * i,
  open: 100,
  high: 100.05,
  low: 99.95,
  close: 100,
  volume: 1000,
}));

test('the spread pane on 5s bars loads the newest chunk first and shows cents and bps', async ({
  page,
}) => {
  await page.route('**/api/symbols', async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as Record<string, unknown>[];
    const json = body.map((s) => (s['symbol'] === 'AAPL' ? { ...s, has_seconds: true } : s));
    await route.fulfill({ response, json });
  });
  await page.route(
    (url) => url.pathname === '/api/bars' && url.searchParams.get('interval') === '5s',
    async (route) => {
      await route.fulfill({
        json: {
          symbol: 'AAPL',
          interval: '5s',
          adjusted: true,
          transform: 'none',
          timezone: 'America/New_York',
          source: 'alpaca',
          stale: false,
          has_more_before: false,
          warnings: [],
          history_start: OPEN,
          provider_window_days: null,
          regular_hours: null,
          provisional_from: null,
          bars: BARS,
        },
      });
    },
  );
  const asked: number[] = [];
  await page.route('**/api/spread?*', async (route) => {
    const start = Number(new URL(route.request().url()).searchParams.get('start'));
    asked.push(start - OPEN);
    const cents = start === OPEN ? 2 : 3; // 2 c in the first five minutes, then 3 c
    const bars = Array.from({ length: 300 / STEP }, (_, i) => ({
      time: start + STEP * i,
      cents,
      bps: cents,
    }));
    await route.fulfill({ json: { symbol: 'AAPL', interval: '5s', bars } });
  });
  await freshStart(page);

  const spr = page.getByRole('button', { name: 'Bid-ask spread pane' });
  await expect(spr).toBeDisabled(); // daily bars
  await page.getByRole('button', { name: 'Minute intervals' }).click();
  await page.getByRole('menuitemradio', { name: /^5 seconds/ }).click();
  await expect(spr).toBeEnabled();
  await spr.click();
  await expect(spr).toHaveAttribute('aria-pressed', 'true');

  const pane = page.getByRole('list', { name: 'Spread pane' });
  await page.mouse.move(0, 0);
  await expect(pane).toContainText('3.00 c · 3.00 bps'); // the last bar, in the second chunk
  await expect(pane).not.toContainText('loading');
  expect(asked).toEqual([300, 0]);

  // Off again: the pane and its legend go.
  await spr.click();
  await expect(pane).toHaveCount(0);
});

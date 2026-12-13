import { expect, test, type Download } from '@playwright/test';

import { adjusted, dailyRows, freshStart } from './fixtures.ts';

/** LP10 (ADR 0163): the chart's bars as a CSV file, at full precision, against the fixture. */

/** Reference EMA (SMA seed, alpha = 2/(n+1)), independent of the backend implementation. */
function ema(values: readonly number[], n: number): number {
  let level = values.slice(0, n).reduce((a, b) => a + b, 0) / n;
  for (const value of values.slice(n)) level += (2 / (n + 1)) * (value - level);
  return level;
}

async function bytes(download: Download): Promise<Buffer> {
  const chunks: Buffer[] = [];
  for await (const chunk of await download.createReadStream()) chunks.push(chunk as Buffer);
  return Buffer.concat(chunks);
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
});

test("the chart's menu downloads every loaded bar and the visible EMA as the fixture has them", async ({
  page,
}) => {
  // An EMA 9 (the default) on the chart: its column is in the file.
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('ema');
  await expect(dialog.getByRole('option').first()).toContainText('Exponential Moving Average');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('list', { name: 'Indicators on the chart' })).toContainText('EMA 9');

  await page.getByTestId('chart-canvas').click({ button: 'right', position: { x: 300, y: 200 } });
  const menu = page.getByRole('menu', { name: 'Chart' });
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    menu.getByRole('menuitem', { name: 'Download CSV: bars', exact: true }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^AAPL_1D_bars_\d{4}-\d{2}-\d{2}\.csv$/);
  const file = await bytes(download);
  expect([...file.subarray(0, 3)]).toEqual([0xef, 0xbb, 0xbf]); // Excel reads it as UTF-8
  const lines = file.subarray(3).toString('utf8').split('\r\n');
  expect(lines.at(-1)).toBe(''); // every line ends with CRLF
  const [header, ...rows] = lines.slice(0, -1).map((line) => line.split(','));
  expect(header).toEqual([
    'time',
    'open',
    'high',
    'low',
    'close',
    'volume',
    'EMA 9 · EMA',
    'adjusted',
    'transform',
    'exchange_tz',
  ]);

  // The chart loads the newest 5000 daily bars: each one is the fixture's row, adjusted as the
  // backend does (every price times adj_close / close), compared exactly.
  const all = dailyRows('AAPL.csv');
  const loaded = all.slice(-5000);
  expect(rows).toHaveLength(loaded.length);
  rows.forEach((row, i) => {
    const want = loaded[i];
    if (want === undefined) throw new Error(`no fixture row ${String(i)}`);
    const a = adjusted(want);
    expect(row[0]).toBe(want.date);
    expect(row.slice(1, 6).map(Number)).toEqual([a.open, a.high, a.low, a.close, want.volume]);
    expect(row.slice(7)).toEqual(['true', 'none', 'America/New_York']);
  });
  // The EMA's last value: the reference on every close (its seed long forgotten), to 1e-9.
  const closes = all.map((r) => adjusted(r).close);
  expect(Number(rows.at(-1)?.[6])).toBeCloseTo(ema(closes, 9), 9);
});

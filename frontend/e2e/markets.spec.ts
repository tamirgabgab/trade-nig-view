import { expect, test, type Locator } from '@playwright/test';

import { dailyRows, freshStart } from './fixtures.ts';

// The market overview (G5, ADR 0084) on the e2e universe: SPX (with SPY) and TA35 as the index
// tiles; XLK over AAPL, NVDA and MSFT, XLF over JPM (the US), Tel Aviv 35 over TEVA.TA. Every
// series ends on 2026-11-20. Offline nothing is live: the day is the last bar's.

const US = ['AAPL', 'NVDA', 'MSFT', 'JPM'];
const percent = (x: number, digits = 1) => `${x > 0 ? '+' : ''}${(x * 100).toFixed(digits)}%`;

function dayChange(file: string): number {
  const rows = dailyRows(file);
  const [before, last] = rows.slice(-2);
  if (before === undefined || last === undefined) throw new Error(`${file} too short`);
  return last.close / before.close - 1;
}

/** The last volume over the mean of the 20 sessions before it. */
function volumeRatio(file: string): number {
  const volumes = dailyRows(file).map((r) => r.volume);
  const before = volumes.slice(-21, -1);
  return (volumes.at(-1) ?? 0) / (before.reduce((a, b) => a + b, 0) / before.length);
}

/** The total return over a week: from the close on or before 2026-11-13. */
function week(file: string): number {
  const rows = dailyRows(file);
  const last = rows.at(-1);
  const back = rows.findLast((r) => r.date <= '2026-11-13');
  if (last === undefined || back === undefined) throw new Error(`${file} too short`);
  return last.adjClose / back.adjClose - 1;
}

const ranked = (values: [string, number][], sign: 1 | -1) =>
  values
    .filter(([, v]) => v * sign > 0)
    .sort((a, b) => (b[1] - a[1]) * sign)
    .map(([s]) => s);

const symbols = (card: Locator) => card.getByRole('table').getByRole('rowheader');

test('the market overview: index tiles, the map and the movers by the day or a period (G5)', async ({
  page,
}) => {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Markets' })
    .click();
  const markets = page.getByRole('region', { name: 'Markets' });

  // The tiles: the coin first (E5), then the universe's indexes, the US one with its ETF.
  const tiles = markets.getByRole('list', { name: 'Indexes' });
  await expect(tiles.getByRole('listitem')).toHaveCount(3);
  const spx = percent(dayChange('_GSPC.csv'), 2);
  await expect(tiles.getByRole('button', { name: /^SPX / })).toHaveAccessibleName(
    new RegExp(`^SPX 20/11/2026 [\\d,.]+ \\${spx}: `),
  );
  await expect(tiles.getByRole('button', { name: /^SPY / })).toContainText(
    percent(dayChange('SPY.csv'), 2),
  );

  // The map and the movers start on the day.
  const map = markets.getByRole('group', { name: "The sectors' members by their day's change" });
  await expect(
    map.getByRole('group', { name: 'Information Technology' }).getByRole('button', {
      name: /Chart it$/,
    }),
  ).toHaveCount(3);
  const movers = markets.getByRole('region', { name: 'Movers' });
  const days = US.map((s): [string, number] => [s, dayChange(`${s}.csv`)]);
  await expect(symbols(movers)).toHaveText(ranked(days, 1));
  await movers.getByRole('button', { name: 'Down' }).click();
  await expect(symbols(movers)).toHaveText(ranked(days, -1));
  await movers.getByRole('button', { name: 'Volume' }).click();
  const volumes = US.map((s): [string, number] => [s, volumeRatio(`${s}.csv`)]);
  await expect(symbols(movers)).toHaveText(ranked(volumes, 1));
  // Tel Aviv is ranked on its own.
  await movers.getByRole('button', { name: 'Tel Aviv' }).click();
  await movers.getByRole('button', { name: 'Up' }).click();
  await expect(symbols(movers)).toHaveText(['TEVA.TA']);
  await movers.getByRole('button', { name: 'Down' }).click();
  await expect(movers).toContainText('No stock fell on 20/11/2026.');

  // A week: the map and the movers follow the period.
  await markets.getByRole('combobox', { name: 'Period' }).selectOption('1W');
  await expect(
    markets.getByRole('group', { name: "The sectors' members by their 1W total return" }),
  ).toBeVisible();
  await movers.getByRole('button', { name: 'US' }).click();
  const weeks = US.map((s): [string, number] => [s, week(`${s}.csv`)]);
  await expect(symbols(movers)).toHaveText(ranked(weeks, -1));
  await expect(markets.getByRole('note')).toContainText('Survivorship');

  // Breadth counts the day of each market.
  const breadth = markets.getByRole('region', { name: 'Breadth' });
  const us = breadth.getByRole('row', { name: /^US / });
  await expect(us.getByRole('cell').nth(0)).toHaveText(String(ranked(days, 1).length));
  await expect(us.getByRole('cell').nth(1)).toHaveText(String(ranked(days, -1).length));

  // The Bank of Israel's rate is of its last decision, against the rate before it.
  const israel = markets.getByRole('region', { name: 'Israel', exact: true });
  await expect(israel).toContainText('0.25% since 01/01/2015');
  await expect(israel).toContainText('-3.75 pt from 4.00% (01/01/2005)');

  // Israel over time (M2): the real rate is the rate deflated by the inflation of the last CPI known,
  // August's (the E2E CPI ends there), known from 16 September; the CPI grows 0.2 % a month, so
  // 100 (1.0025 / 1.002^12 - 1).
  const history = markets.getByRole('region', { name: 'Israel over time' });
  await expect(
    history.getByRole('img', {
      name: 'Real rate: -2.13% on 16/09/2026',
    }),
  ).toBeVisible();
  // Since 1994 the rate starts at 10 %: the pointer at the left edge reads it.
  await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/markets/macro/history')),
    history.getByRole('combobox', { name: 'Range' }).selectOption('Since 1994'),
  ]);
  const rate = history.getByRole('img', { name: /^Bank of Israel rate: 0\.25% on / });
  await rate.hover({ position: { x: 2, y: 40 } });
  await expect(history).toContainText('10.00% (27/01/1994)');

  // A sector's title opens Research.
  await markets.getByRole('button', { name: 'Financials', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Research' })).toBeVisible();
});

test('a news row opens its stock with the News tab; a mover charts its stock', async ({ page }) => {
  await freshStart(page);
  const views = page.getByRole('navigation', { name: 'Views' });
  await views.getByRole('button', { name: 'Markets' }).click();
  const markets = page.getByRole('region', { name: 'Markets' });
  const news = markets.getByRole('region', { name: 'News' });
  await expect(news).toContainText('20/11/2026');
  await news.getByRole('button', { name: 'AAPL' }).click();
  await expect(markets).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Headline', exact: true })).toBeVisible();

  await views.getByRole('button', { name: 'Markets' }).click();
  await page
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'NVDA', exact: true })
    .click();
  await expect(page.getByLabel('Price legend')).toContainText('NVIDIA');
});

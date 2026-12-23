import { expect, test, type Page } from '@playwright/test';

import { dailyRows, freshStart, openTab, present, price } from './fixtures.ts';

// The free screener (LP9, ADR 0161) on the e2e fixtures: each symbol's last closed daily bar is
// 20/11/2026. Every watchlist and screen made here is deleted at the end: the e2e backend is shared.

const SOURCE = ['AAPL', 'MSFT', 'NVDA', 'JPM', 'SPY'];
const file = (symbol: string) => `${symbol}.csv`;

/** The day's change of a fixture's last bar, in %, from its adjusted closes. */
function change(symbol: string): number {
  const rows = dailyRows(file(symbol));
  const last = present(rows.at(-1), `${symbol}'s last row`);
  const before = present(rows.at(-2), `${symbol}'s row before`);
  return 100 * (last.adjClose / before.adjClose - 1);
}

async function putWatchlist(page: Page, name: string, symbols: string[]) {
  const saved = await page.request.put(`/api/watchlists/${encodeURIComponent(name)}`, {
    data: { revision: 0, sections: [{ title: 'All', symbols }] },
  });
  expect(saved.ok()).toBe(true);
}

async function cleanUp(page: Page) {
  for (const kind of ['screens', 'watchlists'] as const) {
    const docs = (
      (await (await page.request.get(`/api/${kind}`)).json()) as Record<
        string,
        { name: string; revision: number }[]
      >
    )[kind];
    for (const doc of docs ?? []) {
      if (doc.revision > 0) {
        await page.request.delete(
          `/api/${kind}/${encodeURIComponent(doc.name)}?revision=${String(doc.revision)}`,
        );
      }
    }
  }
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await putWatchlist(page, 'Screen source', SOURCE);
  await putWatchlist(page, 'Screen target', ['XLK']);
  // The watchlist the app shows (its persisted choice): where "Add to" goes.
  await page.evaluate(() => {
    localStorage.setItem(
      'chartlab.watchlist',
      JSON.stringify({ state: { active: 'Screen target' }, version: 1 }),
    );
  });
  await page.reload();
});

test.afterEach(async ({ page }) => {
  await cleanUp(page);
});

test('a screen from its rows to its results, saved, back after a reload, added to a watchlist', async ({
  page,
}) => {
  await openTab(page, 'Screener');
  await expect(page).toHaveURL(/#\/screener$/);
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('combobox', { name: 'Screen source' }).selectOption('Screen source');
  // The first row is ready: the day's change above 0%.
  await expect(screener.getByRole('combobox', { name: 'Row 1.1: left' })).toHaveValue(
    'field:change_pct',
  );
  // The row's remove button stays level with its first field, however narrow the page (FL1).
  const rule = screener.getByRole('group', { name: 'Row 1.1' });
  for (const width of [960, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const field = await rule.getByRole('combobox', { name: 'Row 1.1: left' }).boundingBox();
    const remove = await rule.getByRole('button', { name: /^Remove/ }).boundingBox();
    expect(Math.abs((field?.y ?? 0) - (remove?.y ?? 99)), `at ${String(width)} px`).toBeLessThan(8);
  }
  await screener.getByRole('button', { name: 'Run screen' }).click();
  const table = screener.getByRole('table', { name: 'Screen results' });
  await expect(table).toBeVisible();

  const expected = SOURCE.filter((s) => change(s) > 0);
  expect(expected.length).toBeGreaterThan(0);
  expect(expected.length).toBeLessThan(SOURCE.length);
  await expect(table.getByRole('rowheader')).toHaveText(expected);
  await expect(
    screener.getByText(
      `${String(expected.length)} of ${String(SOURCE.length)} symbols pass; ${String(SOURCE.length - expected.length)} do not; 0 left out.`,
      { exact: false },
    ),
  ).toBeVisible();
  const first = present(expected[0], 'a passing symbol');
  const row = table.getByRole('row', { name: new RegExp(`^${first} `) });
  await expect(row).toContainText('20/11/2026');
  await expect(row).toContainText(`${change(first).toFixed(2)}%`);

  // Saved, and back after a reload with its result.
  await screener.getByRole('textbox', { name: 'Screen name' }).fill('E2E movers');
  await screener.getByRole('button', { name: 'Save screen' }).click();
  await expect(page.getByText('Saved E2E movers.')).toBeVisible();
  await screener.getByRole('button', { name: 'Run screen' }).click(); // stored with the screen
  await expect(page.getByRole('button', { name: /^Stop/ })).toHaveCount(0);
  await page.reload();
  const again = page.getByRole('region', { name: 'Screener' });
  await again.getByRole('combobox', { name: 'Saved screens' }).selectOption('E2E movers');
  await expect(again.getByRole('combobox', { name: 'Screen source' })).toHaveValue('Screen source');
  await expect(
    again.getByRole('table', { name: 'Screen results' }).getByRole('rowheader'),
  ).toHaveText(expected);

  // Add to the watchlist the app shows.
  await again.getByRole('button', { name: 'Add to Screen target' }).click();
  await expect(
    page.getByText(`Added ${String(expected.length)} symbols to Screen target.`),
  ).toBeVisible();
  await expect
    .poll(async () => {
      const lists = (await (await page.request.get('/api/watchlists')).json()) as {
        watchlists: { name: string; sections: { symbols: string[] }[] }[];
      };
      return lists.watchlists.find((w) => w.name === 'Screen target')?.sections[0]?.symbols;
    })
    .toEqual(['XLK', ...expected]);

  // A click opens the chart on the symbol (the last one: not the chart's default AAPL).
  const opened = present(expected.at(-1), 'a passing symbol');
  const close = present(dailyRows(file(opened)).at(-1), `${opened}'s last row`).adjClose;
  await again
    .getByRole('table', { name: 'Screen results' })
    .getByRole('button', { name: opened, exact: true })
    .click();
  await expect(page).toHaveURL(/#\/chart/);
  await expect(page.getByLabel('Price legend')).toContainText(`C${price(close)}`);
});

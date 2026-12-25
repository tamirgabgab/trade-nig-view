import { expect, test, type Page } from '@playwright/test';

import { adjusted, dailyRows, freshStart, openTab } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * The wall of charts (WV4, ADR 0267): every list opens it, only the cards on the screen ask for
 * their charts, in one request, and a card's numbers are the bars'. The steps a person would watch
 * are the demo's (demo-wv.spec.ts).
 */

const wall = (page: Page) => page.getByRole('list', { name: /^Charts: / });
const names = (page: Page) => wall(page).locator('strong').allInnerTexts();

test('a card’s change is the bars’, and each list opens its own wall', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  await page.reload(); // written past the page

  // The watchlist's: AAPL's change over 1Y from the fixture itself, dividends reinvested.
  await page.getByRole('button', { name: 'Wall', exact: true }).click();
  await expect(page).toHaveURL(/#\/wall$/);
  await page.getByRole('radio', { name: '1Y' }).click();
  const rows = dailyRows('AAPL.csv');
  const last = rows.at(-1);
  if (last === undefined) throw new Error('no bars');
  const from = `${String(Number(last.date.slice(0, 4)) - 1)}${last.date.slice(4)}`;
  const base = rows.filter((r) => r.date <= from).at(-1);
  if (base === undefined) throw new Error('less than a year of bars');
  const change = (adjusted(last).close / adjusted(base).close - 1) * 100;
  const aapl = wall(page).getByRole('listitem').filter({ hasText: 'Apple Inc.' });
  const sign = change < 0 ? '−' : '+';
  await expect(aapl).toContainText(`1Y ${sign}${Math.abs(change).toFixed(2)}%`);
  await expect(aapl.locator('svg path')).not.toHaveCount(0);

  // The holdings': the symbols held, each with its average cost.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Portfolio');
  await page
    .getByRole('region', { name: 'Portfolio' })
    .getByRole('button', { name: 'Wall', exact: true })
    .click();
  await expect(page.getByRole('combobox', { name: 'List' })).toHaveValue(/Holdings: /);
  await expect(wall(page).getByRole('listitem')).toHaveCount(2);
  await expect(wall(page).getByText(/your average cost/)).not.toHaveCount(0);

  // The movers', as its card shows them, and more of them.
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  const movers = page.getByRole('region', { name: 'Movers' });
  await movers.getByText('Down').first().click();
  const first = await movers.getByRole('rowheader').first().innerText();
  await movers.getByRole('button', { name: 'Wall' }).click();
  await expect(wall(page)).toBeVisible();
  expect((await names(page))[0]).toBe(first.trim());

  // A screen's result, and the rows picked in it.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('button', { name: 'Run screen' }).click();
  const result = screener.getByRole('table', { name: 'Screen results' }).getByRole('rowheader');
  await expect(result).not.toHaveCount(0);
  const found = await result.count();
  await screener.getByRole('button', { name: 'Wall' }).click();
  await expect(wall(page).getByRole('listitem')).toHaveCount(found);
  await page.goBack();
  await result.first().click({ modifiers: ['Control'] });
  await page
    .getByRole('toolbar', { name: 'Selected symbols' })
    .getByRole('button', { name: 'Wall' })
    .click();
  await expect(wall(page).getByRole('listitem')).toHaveCount(1);
});

test('a long list asks for the charts on the screen alone, and again only for new ones', async ({
  page,
}) => {
  const asked: string[][] = [];
  const day = 86_400_000;
  await page.route('**/api/wall?*', async (route) => {
    const url = new URL(route.request().url());
    const symbols = (url.searchParams.get('symbols') ?? '').split(',');
    const points = url.searchParams.get('points') === 'true';
    if (points) asked.push(symbols);
    await route.fulfill({
      json: symbols.map((symbol, i) => ({
        symbol,
        base: 100,
        change: i / 1000,
        since: null,
        low: 90,
        high: 130,
        closes: points ? Array.from({ length: 126 }, (_, k) => 100 + (k % 30)) : [],
        candles: [],
        pending: false,
        error: null,
      })),
    });
  });
  await page.route('**/api/quotes?*', async (route) => {
    const symbols = new URL(route.request().url()).searchParams.get('symbols') ?? '';
    await route.fulfill({
      json: symbols.split(',').map((symbol) => ({
        symbol,
        time: new Date(Date.now() - day).toISOString().slice(0, 10),
        last: 110,
        change: 1,
        change_pct: 0.9,
        stale: false,
        error: null,
        pending: false,
        spark: [],
      })),
    });
  });
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.addInitScript(() => {
    localStorage.setItem(
      'chartlab.wall',
      JSON.stringify({
        version: 1,
        state: {
          source: {
            kind: 'symbols',
            name: 'Long',
            symbols: Array.from({ length: 200 }, (_, i) => `S${String(i).padStart(3, '0')}`),
          },
          size: 'small',
        },
      }),
    );
  });
  await page.goto('/#/wall');
  const cards = wall(page).getByRole('listitem');
  await expect(cards).toHaveCount(200);

  // About thirty cards on the screen (the sizes' promise), one request, and no other drawn.
  const drawn = wall(page).locator('svg');
  await expect(drawn.first()).toBeVisible();
  const box = await page.locator('[data-wall-scroll]').boundingBox();
  if (box === null) throw new Error('no page');
  const inside = await cards.evaluateAll(
    (all, bottom) => all.filter((c) => c.getBoundingClientRect().bottom <= bottom + 1).length,
    box.y + box.height,
  );
  expect(inside).toBeGreaterThanOrEqual(30);
  expect(asked).toHaveLength(1);
  expect(asked[0]?.length).toBeGreaterThanOrEqual(inside);
  expect(asked[0]?.length).toBeLessThan(80);

  // To the end: the last card is asked for and drawn, and the first is not drawn any more.
  await cards.last().scrollIntoViewIfNeeded();
  await expect(cards.last().locator('svg')).toBeVisible();
  await expect(cards.first().locator('svg')).toHaveCount(0);
  const requests = asked.length;
  await cards.first().scrollIntoViewIfNeeded();
  await expect(cards.first().locator('svg')).toBeVisible();
  expect(new Set(asked.flat()).size).toBe(asked.flat().length); // none asked for twice
  // Back at the top, a sort by a number the page has asks for no chart it had.
  await page.getByRole('combobox', { name: 'Sort' }).selectOption('Name');
  await expect(cards.first().locator('svg')).toBeVisible();
  expect(asked.length).toBeLessThanOrEqual(requests + 1);
});

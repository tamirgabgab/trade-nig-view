import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

/** LP7: a pair typed in the symbol search (its legend's close against the legs' closes worked out
 *  by hand), the Indexed to 100 scale with Compare, and the Baseline chart type. */

const legend = (page: Page) => page.getByLabel('Price legend');
const PAIRS = ['SYN:AAPL_SPY'];

interface Bars {
  bars: { time: string; close: number }[];
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(legend(page).locator('[data-field="C"]')).toBeVisible();
});

test.afterEach(async ({ page }) => {
  for (const symbol of PAIRS) {
    const found = await page.request.get(`/api/synthetic/${encodeURIComponent(symbol)}`);
    if (found.ok()) {
      const { revision } = (await found.json()) as { revision: number };
      await page.request.delete(
        `/api/synthetic/${encodeURIComponent(symbol)}?revision=${String(revision)}`,
      );
    }
  }
});

/** The last close both legs have, adjusted as the chart is, worked out from their own bars. */
async function lastRatio(page: Page): Promise<number> {
  const get = async (symbol: string) =>
    ((await (await page.request.get(`/api/bars?symbol=${symbol}&interval=1D`)).json()) as Bars)
      .bars;
  const [a, b] = await Promise.all([get('AAPL'), get('SPY')]);
  const closes = new Map(b.map((bar) => [bar.time, bar.close]));
  const last = a.filter((bar) => closes.has(bar.time)).at(-1);
  if (last === undefined) throw new Error('AAPL and SPY share no day');
  return last.close / (closes.get(last.time) ?? Number.NaN);
}

test('AAPL/SPY in the symbol search opens the pair as a line, its close the ratio', async ({
  page,
}) => {
  await page.keyboard.press('a');
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await page.keyboard.type('APL/SPY');
  await expect(search.getByRole('option').first()).toContainText('(a new pair)');
  await page.keyboard.press('Enter');
  await expect(search).toBeHidden();

  await expect(legend(page)).toContainText(' · 1D · Pair');
  await expect(legend(page).getByRole('img', { name: 'Synthetic' })).toBeVisible();
  await expect(legend(page)).toContainText('Pair: drawn as a line');
  await expect(page.getByRole('button', { name: 'Chart type: Line' })).toBeVisible();
  // A ratio's price shows its 4 digits (the pair's tick).
  const ratio = await lastRatio(page);
  await expect(legend(page).locator('[data-field="C"]')).toContainText(ratio.toFixed(4));
  // One name everywhere (FL1): the symbol's card too.
  await expect(page.getByRole('region', { name: 'Symbol details' })).toContainText('AAPL/SPY');
  // The legs have minute bars: so does the pair.
  await expect(page.getByRole('button', { name: 'Minute intervals' })).toBeEnabled();

  // Typed again: the saved pair, listed once, not a new one.
  await page.keyboard.press('a');
  await page.keyboard.type('APL/SPY');
  await expect(search.getByRole('option').first()).toContainText('AAPL/SPY');
  await expect(search.getByRole('option').filter({ hasText: '(a new pair)' })).toHaveCount(0);
  await page.keyboard.press('Escape');
});

test('Indexed to 100 stays on when a symbol is compared', async ({ page }) => {
  const indexed = page.getByRole('button', { name: 'Indexed to 100 scale' });
  await indexed.click();
  await expect(indexed).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Compare with another symbol' }).click();
  const compare = page.getByRole('dialog', { name: 'Compare with' });
  await page.keyboard.type('SPY');
  await compare.getByRole('option', { name: /^SPY/ }).first().click();
  await expect(page.getByLabel('Compared symbols')).toContainText('SPY');
  await expect(indexed).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Percent scale' })).toHaveAttribute(
    'aria-pressed',
    'false',
  );
});

test('Baseline draws the close around the first visible bar', async ({ page }) => {
  await page.getByRole('button', { name: /^Chart type/ }).click();
  await page.getByRole('menuitemradio', { name: 'Baseline' }).click();
  await expect(page.getByRole('button', { name: 'Chart type: Baseline' })).toBeVisible();
  await expect(legend(page).locator('[data-field="C"]')).toBeVisible();
  await page.getByRole('button', { name: 'Chart type: Baseline' }).click();
  await expect(page.getByRole('menuitemradio', { name: 'Source: Close' })).toHaveAttribute(
    'aria-checked',
    'true',
  );
  await page.keyboard.press('Escape');
});

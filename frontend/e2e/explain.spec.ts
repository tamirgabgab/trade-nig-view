import { expect, test, type Locator, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

// WV8 (ADR 0273): where a number comes from. The window's number is the one clicked, on every
// screen that explains one, and each step down leads to a source.
const ALT = { modifiers: ['Alt'] as 'Alt'[] };
const box = (page: Page) => page.getByRole('dialog', { name: /^Where .* comes from$/ });
const result = (page: Page) => box(page).locator('[data-result]');
const plain = (text: string | null) => (text ?? '').replace(/[()\s]/g, '');

/** Each of `area`'s `count` explained numbers opens a window of the same number. */
async function expectSame(page: Page, area: Locator, count: number): Promise<void> {
  const numbers = area.locator('[data-explained]');
  await expect(numbers).toHaveCount(count); // all of them are in
  for (let i = 0; i < count; i++) {
    const text = plain(await numbers.nth(i).textContent());
    await numbers.nth(i).click(ALT);
    await expect(result(page)).toBeVisible();
    expect(plain(await result(page).textContent()), `number ${String(i)}`).toBe(text);
    await page.keyboard.press('Escape');
    await expect(box(page)).toHaveCount(0);
  }
}

test('the Portfolio’s, Today’s and a symbol’s numbers are the ones their windows explain', async ({
  page,
}) => {
  await freshStart(page);
  await seedLedger(page);
  await page.goto('/#/portfolio/holdings');
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  // The headline's 7, two holdings of 8, the one with no bars and the total's 6.
  await expectSame(page, portfolio, 7 + 2 * 8 + 3 + 6);

  await page.goto('/#/today');
  await expectSame(page, page.getByTitle('Open the portfolio'), 4);
  await expect(page).toHaveURL(/#\/today/); // Alt+click is not the row's click

  await page.goto('/#/symbol/AAPL');
  // Its price, change and percent, and the holding's one row.
  await expectSame(page, page.getByRole('region', { name: 'Symbol', exact: true }), 3 + 6);
});

test('a watchlist’s price is explained without charting it, down to its two closes', async ({
  page,
}) => {
  await freshStart(page);
  const list = page.getByRole('complementary');
  const spy = list.getByRole('row', { name: /SPY/ });
  await expectSame(page, spy, 3);
  await expect(page).toHaveTitle(/AAPL/); // the row's own click charts its symbol
  await spy.locator('[data-explained]').nth(1).click(ALT);
  await expect(box(page).getByText('= Last close − The close before it')).toBeVisible();
  await expect(box(page).getByRole('listitem')).toHaveCount(2);
});

test('Explain mode by keys on a narrow screen: Tab, Enter, a step down, Back and Esc', async ({
  page,
}) => {
  await freshStart(page);
  await seedLedger(page);
  await page.setViewportSize({ width: 375, height: 700 });
  await page.goto('/#/portfolio/holdings');
  const value = page
    .getByRole('region', { name: 'Portfolio', exact: true })
    .locator('[data-explained]')
    .first();
  await expect(value).toBeVisible();
  const wide = () => page.evaluate(() => document.documentElement.scrollWidth);
  const before = await wide();
  await page.keyboard.press('Alt+w');
  await expect(page.getByText('Explain mode', { exact: false }).first()).toBeVisible();
  await value.focus();
  await page.keyboard.press('Enter');
  await box(page)
    .getByRole('button', { name: /^TEVA\.TA/ })
    .click();
  await expect(box(page).getByText('= Units × Close')).toBeVisible();
  const area = await box(page).boundingBox();
  expect(area?.x).toBeGreaterThanOrEqual(0);
  expect((area?.x ?? 0) + (area?.width ?? 999)).toBeLessThanOrEqual(375);
  expect(await wide()).toBe(before);
  await page.screenshot({ path: test.info().outputPath('narrow.png') });
  await box(page).getByRole('button', { name: 'Back' }).click();
  await expect(box(page).getByRole('button', { name: /^TEVA\.TA/ })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(box(page)).toHaveCount(0);
  await expect(value).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(value).not.toHaveAttribute('role', 'button');
});

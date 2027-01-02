import { expect, test, type Locator, type Page } from '@playwright/test';

import { clearLedger, expectAccessible, freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/** QW6 (docs/QW_PLAN.md, ADR 0256): the quick look, the pages' market strip and the interval typed. */

const card = (page: Page) => page.getByRole('region', { name: /^Quick look: / });
const strip = (page: Page) => page.getByRole('list', { name: 'Market strip' }).getByRole('button');

const box = async (at: Locator) => {
  const found = await at.boundingBox();
  if (found === null) throw new Error('not on the screen');
  return found;
};

/** Rest the mouse on `row` and expect its card, in the window and not over the row. */
async function rests(page: Page, row: Locator, name: string): Promise<void> {
  await row.hover();
  await expect(card(page)).toHaveAccessibleName(`Quick look: ${name}`);
  await expect(card(page).locator('polyline')).toBeVisible();
  const [a, b] = [await box(card(page)), await box(row)];
  const apart =
    a.x >= b.x + b.width || b.x >= a.x + a.width || a.y >= b.y + b.height || b.y >= a.y + a.height;
  expect(apart, `the card of ${name} covers its row`).toBe(true);
  const window = page.viewportSize() ?? { width: 0, height: 0 };
  expect(Math.min(a.x, a.y)).toBeGreaterThanOrEqual(0);
  expect(a.x + a.width).toBeLessThanOrEqual(window.width);
  expect(a.y + a.height).toBeLessThanOrEqual(window.height);
}

test('a rest on a row opens its card, and a row passed over asks for nothing', async ({ page }) => {
  const asked: string[] = [];
  page.on('request', (request) => {
    // The three months of closes: the card's own request.
    if (/\/api\/bars\?.*limit=92/.test(request.url())) asked.push(request.url());
  });
  await freshStart(page);
  await page.request.put('/api/symbol-notes/NVDA', { data: { note: 'Trim above $900' } });
  await page.goto('/');
  const row = (symbol: string) => page.locator(`tr[data-symbol="${symbol}"]`);
  await expect(row('NVDA')).toContainText('%');
  await page.waitForLoadState('networkidle'); // the list has stopped moving

  for (const symbol of ['^GSPC', 'SPY', 'AAPL', 'MSFT']) await row(symbol).hover();
  expect(asked).toEqual([]);
  await rests(page, row('NVDA'), 'NVDA');
  await expect(card(page)).toContainText('NVIDIA Corporation');
  await expect(card(page)).toContainText('Trim above $900');
  // The browser's own tooltip is away while the card is open.
  await expect(row('NVDA')).not.toHaveAttribute('title');
  await page.mouse.move(400, 400);
  await expect(card(page)).toHaveCount(0);
  await expect(row('NVDA')).toHaveAttribute('title', /NVIDIA/);

  // By the keyboard, on the focused row; Esc or the same key closes it. The answer is held.
  await row('NVDA').focus();
  await page.keyboard.press('Alt+q');
  await expect(card(page)).toBeVisible();
  await expectAccessible(page, 'quick look');
  await page.keyboard.press('Escape');
  await expect(card(page)).toHaveCount(0);
  await page.keyboard.press('Alt+q');
  await expect(card(page)).toBeVisible();
  await page.keyboard.press('Alt+q');
  await expect(card(page)).toHaveCount(0);
  expect(asked).toHaveLength(1);

  // Hide amounts hides the note's too.
  await row('NVDA').focus();
  await page.keyboard.press('Alt+Shift+M');
  await page.keyboard.press('Alt+q');
  await expect(card(page)).toContainText('Trim above ••••');
  await page.request.delete('/api/symbol-notes/NVDA');
});

test('the card opens beside, under or over the row in the pages’ lists', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  try {
    await page.goto('/#/markets');
    const markets = page.getByRole('region', { name: 'Markets', exact: true });
    const mover = markets
      .getByRole('table', { name: /up on the day/i })
      .getByRole('row', { name: /NVDA/ });
    await expect(mover).toBeVisible();
    await page.waitForLoadState('networkidle');
    await rests(page, mover, 'NVDA');
    await rests(page, strip(page).first(), 'SPX');
    await rests(page, markets.getByRole('group', { name: /members by/ }).getByText('JPM'), 'JPM');

    await page.goto('/#/portfolio');
    const held = page.getByRole('table', { name: 'Holdings' }).getByRole('row', { name: /^AAPL/ });
    await rests(page, held, 'AAPL');
    // Off in Settings: only the key opens it.
    await page.getByRole('button', { name: 'Settings', exact: true }).click();
    const settings = page.getByRole('dialog', { name: 'Settings' });
    await settings.getByRole('tab', { name: 'General' }).click();
    await settings.getByLabel('Quick look after a rest on a symbol’s row').uncheck();
    await page.keyboard.press('Escape');
    await held.hover();
    await page.waitForTimeout(800);
    await expect(card(page)).toHaveCount(0);
    await held.getByRole('button', { name: 'AAPL', exact: true }).focus();
    await page.keyboard.press('Alt+q');
    await expect(card(page)).toBeVisible();
  } finally {
    await clearLedger(page);
  }
});

test('the market strip: up to four symbols of yours, as many as the bar has room for', async ({
  page,
}) => {
  await freshStart(page);
  await page.goto('/#/markets');
  // The E2E universe has no USDILS: a symbol the app lacks is not shown.
  await expect(strip(page)).toHaveText([/^SPX [\d,.]+ [+−]?[\d.]+%$/, /^BTC /]);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'General' }).click();
  await settings.getByLabel('Symbol 3').fill('NVDA');
  await settings.getByLabel('Symbol 4').fill('MSFT');
  await page.keyboard.press('Escape');
  await page.setViewportSize({ width: 1440, height: 800 });
  await expect(strip(page)).toHaveText([/^SPX/, /^BTC/, /^NVDA/, /^MSFT/]);

  // The bar never overflows, and a symbol is there whole or not at all.
  const header = page.getByRole('toolbar', { name: 'App toolbar' });
  const list = page.getByRole('list', { name: 'Market strip' });
  const fit: number[] = [];
  for (const width of [1920, 1280, 1120, 960, 850]) {
    await page.setViewportSize({ width, height: 800 });
    await page.waitForTimeout(100);
    expect(await header.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true);
    expect(await list.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true);
    fit.push(await strip(page).filter({ visible: true }).count());
  }
  expect(fit[0]).toBe(4);
  // At 1280 as many as the app's own list has; Today and Portfolio took the fourth's room (DP1).
  expect(fit[1]).toBe(3);
  expect(fit.at(-1)).toBeLessThan(4);
  expect(fit).toEqual([...fit].sort((x, y) => y - x));

  await page.setViewportSize({ width: 1280, height: 800 });
  await strip(page).nth(1).click();
  await expect(page.getByLabel('Price legend')).toContainText('Bitcoin');
  await expect(strip(page)).toHaveCount(0); // the chart's bar has its tools

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByLabel('Show it in the pages’ top bar').uncheck();
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  await expect(page.getByRole('list', { name: 'Market strip' })).toHaveCount(0);
});

test('a comma, 15 and Enter: the interval is typed; one that does not exist is said', async ({
  page,
}) => {
  await freshStart(page);
  await page.goto('/');
  const legend = page.getByLabel('Price legend');
  await expect(legend).toContainText('1D');
  await page.keyboard.press(',');
  const field = page.getByRole('textbox', { name: 'Interval of the chart' });
  await expect(field).toBeFocused();
  await page.keyboard.type('7');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alert')).toHaveText('There is no “7” interval.');
  await field.fill('60');
  await page.keyboard.press('Enter');
  await expect(field).toHaveCount(0);
  await expect(legend).toContainText('1h');
  // The digits keep opening the symbol search.
  await page.keyboard.press('1');
  await expect(page.getByRole('dialog', { name: 'Symbol search' })).toBeVisible();
});

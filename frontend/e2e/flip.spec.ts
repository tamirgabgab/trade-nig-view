import { expect, test, type Page } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';

// FL1 (ADR 0245): going through the watchlist from the keyboard. The default list on the e2e data,
// as it is on screen: SPX, SPY, AAPL, NVDA, MSFT, BTC. The chart opens on AAPL.

const legend = (page: Page) => page.getByLabel('Price legend');
const list = (page: Page) => page.getByRole('grid', { name: 'Default' });
/** The marked row's symbol: where the keys are, which the chart reaches a moment later. */
const marked = (page: Page) => list(page).locator('tr[aria-current="true"]');
const at = (page: Page, symbol: string) =>
  expect(marked(page)).toHaveAttribute('data-symbol', symbol);

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(legend(page)).toContainText('Apple Inc.');
  await at(page, 'AAPL');
});

test('Space goes on from the chart, the chart follows, and one undo goes back to the start', async ({
  page,
}) => {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Space');
  await at(page, 'NVDA');
  await expect(legend(page)).toContainText('NVIDIA');

  // Several presses: the mark is at the end of the list, and stays there.
  for (let i = 0; i < 4; i++) await page.keyboard.press('Space');
  await at(page, 'BTC-USD');
  await expect(legend(page)).toContainText('Bitcoin');
  await page.keyboard.press('Shift+Space');
  await at(page, 'MSFT');
  await expect(legend(page)).toContainText('Microsoft');

  // A toolbar's button keeps the focus after a click: Space is the button's, Alt+arrows the list's.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 day' })
    .click();
  await page.keyboard.press('Space');
  await at(page, 'MSFT');
  await page.keyboard.press('Alt+ArrowUp');
  await at(page, 'NVDA');
  await expect(legend(page)).toContainText('NVIDIA');
  await page.keyboard.press('Alt+ArrowDown');
  await expect(legend(page)).toContainText('Microsoft');

  // The whole run is one step, and none of its symbols entered the search's Recent.
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Control+z');
  await expect(legend(page)).toContainText('Apple Inc.');
  await page.getByRole('button', { name: /^Symbol search: / }).click();
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await expect(search.getByRole('option').first()).toBeVisible();
  const recent = search.getByRole('group', { name: 'Recent' });
  for (const symbol of ['NVDA', 'MSFT', 'BTC']) {
    await expect(recent.getByRole('option', { name: new RegExp(`^${symbol} `) })).toHaveCount(0);
  }
});

test('the arrows, Home and End move in the list, which is one Tab stop', async ({ page }) => {
  await list(page).locator('tr[data-symbol="AAPL"]').click();
  await expect(list(page).locator('tr[data-symbol][tabindex="0"]')).toHaveCount(1);
  for (const [key, symbol] of [
    ['ArrowDown', 'NVDA'],
    ['End', 'BTC-USD'],
    ['Home', '^GSPC'],
    ['ArrowUp', '^GSPC'],
  ] as const) {
    await page.keyboard.press(key);
    await at(page, symbol);
    await expect(marked(page)).toBeFocused();
  }
  await expect(legend(page)).toContainText('S&P 500');
});

test('quiet in a field, a dialog and a replay, with the list closed, and where Space pages a panel', async ({
  page,
}) => {
  // A dialog's field types the space.
  await page.keyboard.press('Control+k');
  await page.keyboard.press('Space');
  await page.keyboard.press('Alt+ArrowDown');
  await page.keyboard.press('Escape');
  await at(page, 'AAPL');

  // A replay: another symbol would end it.
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: 'Start at a random bar' }).click();
  await page.keyboard.press('Alt+ArrowDown');
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Space');
  await at(page, 'AAPL');
  await expect(bar).toBeVisible();
  await page.getByRole('button', { name: 'Exit replay' }).click();

  // A click on the text of a panel that scrolls: Space pages it, as in any page.
  await openTab(page, 'Forecast');
  await page.getByRole('button', { name: 'Open below' }).click();
  await page
    .getByRole('menu', { name: 'Open below' })
    .getByRole('menuitemcheckbox', { name: 'Watchlist' })
    .click();
  const panel = page.locator('section[aria-labelledby="sidebar-title"]');
  await panel.locator('summary', { hasText: 'Details' }).click({ timeout: 30_000 });
  await expect(list(page)).toBeVisible();
  const scrolled = () =>
    panel.evaluate((el) => {
      let e: Element | null = el;
      while (e !== null && !(e.scrollHeight > e.clientHeight + 1 && e.scrollTop > 0)) {
        e = e.parentElement;
      }
      return e?.scrollTop ?? 0;
    });
  await panel.getByRole('region', { name: 'Headline' }).getByText(/\w/).first().click();
  await page.keyboard.press('Space');
  await expect.poll(scrolled).toBeGreaterThan(0);
  await at(page, 'AAPL');

  // The list not on screen: nothing to go through.
  await page.getByRole('button', { name: 'Close Watchlist' }).click();
  await expect(list(page)).toHaveCount(0);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Space');
  await page.keyboard.press('Alt+ArrowDown');
  await page.waitForTimeout(400);
  await expect(legend(page)).toContainText('Apple Inc.');
});

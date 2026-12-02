/**
 * axe-core (WCAG 2.1 A and AA) on every screen of the app (Review 3, V6). Two allowances, each a
 * pattern axe cannot see through:
 * - label-content-name-mismatch on an abbreviation: the interval and range buttons show "1h", "D",
 *   "5D", "min" and are named in words ("1 hour", "1 day"); a screen reader says the words, and the
 *   tooltip shows them to the eye.
 * - scrollable-region-focusable on a search list: its options are reached with the arrow keys from
 *   the combobox (aria-activedescendant), which scrolls the active one into view.
 */
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

import { freshStart, openDetails } from './fixtures.ts';

test.use({ viewport: { width: 1440, height: 900 } });

async function expectAccessible(page: Page, screen: string): Promise<void> {
  // A hover tooltip covers what is under it, which axe would report as low contrast.
  await page.mouse.move(1, 899);
  await page.waitForTimeout(300); // the tooltip's fade-out
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  const found: string[] = [];
  for (const v of violations) {
    for (const n of v.nodes) {
      const target = n.target.join(' ');
      if (!(await allowed(page, v.id, target))) found.push(`${v.id}: ${target}`);
    }
  }
  expect(found, screen).toEqual([]);
}

function allowed(page: Page, rule: string, selector: string): Promise<boolean> {
  return page.locator(selector).evaluate((el, id) => {
    if (id === 'label-content-name-mismatch') {
      // Without the aria-hidden tooltip and the ▾ of a menu: three characters at most.
      const copy = el.cloneNode(true) as Element;
      for (const hidden of copy.querySelectorAll('[aria-hidden="true"]')) hidden.remove();
      return copy.textContent.replace('▾', '').trim().length <= 3;
    }
    if (id === 'scrollable-region-focusable') {
      const list = el.querySelector('[role="listbox"]');
      return list !== null && document.querySelector(`[aria-controls="${list.id}"]`) !== null;
    }
    return false;
  }, rule);
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('the chart and every sidebar tab', async ({ page }) => {
  test.setTimeout(120_000);
  await expectAccessible(page, 'chart');
  const names = await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button')
    .evaluateAll((buttons) =>
      buttons.map((b) => b.getAttribute('aria-label') ?? '').filter((n) => n.startsWith('Show ')),
    );
  expect(names.length).toBeGreaterThan(8);
  for (const name of names) {
    await page.getByRole('button', { name }).click();
    await page.waitForTimeout(500);
    await expectAccessible(page, name);
  }
});

test('the verdict cards and the details under them (G2)', async ({ page }) => {
  test.setTimeout(180_000);
  for (const name of ['Show regime', 'Show forecast', 'Show risk', 'Show volatility']) {
    await page.getByRole('button', { name }).click();
    await expect(page.getByRole('region', { name: 'Headline' })).toBeVisible({ timeout: 30_000 });
    await expectAccessible(page, `${name}: the card`);
    await openDetails(page);
    await expectAccessible(page, `${name}: the details`);
  }
  // A Trade plan drawing opens its tab: entry, then the target up and later, then the stop.
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await page.getByRole('button', { name: 'Forecasting and measurement tools: all tools' }).click();
  await page.getByRole('menuitemradio', { name: 'Trade plan', exact: true }).click();
  for (const [dx, dy] of [
    [300, 300],
    [420, 220],
    [420, 350],
  ] as const) {
    await page.mouse.move(box.x + dx, box.y + dy, { steps: 4 });
    await page.mouse.click(box.x + dx, box.y + dy);
  }
  await expect(page.getByRole('region', { name: 'Headline' })).toContainText('expected', {
    timeout: 30_000,
  });
  await expectAccessible(page, 'Trade plan: the card');
  await openDetails(page);
  await expectAccessible(page, 'Trade plan: the details');
});

test('the dialogs', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByTestId('chart-canvas').click();
  for (const [key, screen] of [
    ['a', 'symbol search'],
    ['/', 'indicators'],
    ['?', 'shortcuts'],
    ['Control+k', 'command palette'],
  ] as const) {
    await page.keyboard.press(key);
    await expect(page.getByRole('dialog')).toBeVisible();
    if (screen === 'indicators') {
      // The preview of the highlighted indicator, drawn on the chart's bars (ADR 0076).
      await expect(page.getByRole('region', { name: 'Preview' }).getByRole('img')).toBeVisible();
    }
    await expectAccessible(page, screen);
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);
  }
  await page.getByRole('button', { name: 'Settings' }).click();
  const settings = page.getByRole('dialog');
  for (const tab of await settings.getByRole('tab').all()) {
    await tab.click();
    await expectAccessible(page, `settings: ${(await tab.textContent()) ?? ''}`);
  }
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Simple Moving Average');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: /Simple Moving Average/ }).first()).toBeVisible();
  await expectAccessible(page, 'learn drawer');
});

test('the planner', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(planner.getByRole('button', { name: 'Run', exact: true })).toBeEnabled({
    timeout: 30_000,
  });
  await expectAccessible(page, 'planner: market');
  for (const tab of ['Apartment', 'Compare', 'Withdraw']) {
    await planner.getByRole('tab', { name: tab }).click();
    await expectAccessible(page, `planner: ${tab}`);
  }
});

test('the research pages', async ({ page }) => {
  await page.getByRole('button', { name: 'Research', exact: true }).click();
  const research = page.getByRole('region', { name: 'Research' });
  const table = research.getByRole('table', { name: 'Returns by sector' });
  await table.getByRole('button', { name: /Information Technology/ }).click();
  await expect(table.getByRole('row', { name: /AAPL/ })).toBeVisible();
  await expectAccessible(page, 'research: returns');
  await research.getByRole('tab', { name: 'Map' }).click();
  await expect(research.getByRole('button', { name: /^AAPL / })).toBeVisible();
  await expectAccessible(page, 'research: map');
  await research.getByRole('tab', { name: 'Relative strength' }).click();
  await expect(research.getByRole('img', { name: /against/ })).toBeVisible();
  await expectAccessible(page, 'research: relative strength');
  await research.getByRole('tab', { name: 'Correlation' }).click();
  await research.getByRole('combobox', { name: 'Set' }).selectOption('Information Technology');
  await research.getByRole('button', { name: /^XLK and AAPL:/ }).click();
  await expect(research.getByRole('img', { name: /^The correlation of/ })).toBeVisible();
  await expectAccessible(page, 'research: correlation');
  await research.getByRole('tab', { name: 'Rotation' }).click();
  await expect(research.getByRole('img', { name: /^Rotation against/ })).toBeVisible();
  await expectAccessible(page, 'research: rotation');
  await research.getByRole('tab', { name: 'Breadth' }).click();
  await expect(research.getByRole('img', { name: /^Advance\/decline line/ })).toBeVisible();
  await expectAccessible(page, 'research: breadth');
});

test('the markets page', async ({ page }) => {
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  const markets = page.getByRole('region', { name: 'Markets' });
  await expect(markets.getByRole('region', { name: 'Israel' })).toContainText('since');
  await expectAccessible(page, 'markets');
  await markets
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'Volume' })
    .click();
  await markets.getByRole('combobox', { name: 'Period' }).selectOption('1Y');
  await expectAccessible(page, 'markets: a year, by volume');
});

test('a backtest, its results and a practice session', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const strategy = page.getByRole('region', { name: 'Strategy' });
  await strategy
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await strategy.getByRole('button', { name: 'Run backtest' }).click();
  await expect(strategy.getByRole('table', { name: 'Backtest results' })).toBeVisible({
    timeout: 30_000,
  });
  await expectAccessible(page, 'backtest results');
  // G3: the key numbers, the scale and the Calendar with its days (a run under two years).
  await strategy.getByLabel('From', { exact: true }).fill('02/06/2025');
  await strategy.getByLabel('From', { exact: true }).press('Enter');
  await strategy.getByRole('button', { name: 'Run backtest' }).click();
  const results = page.getByRole('region', { name: 'Results panel' });
  await results.getByRole('tab', { name: 'Calendar' }).click();
  await expect(results.getByRole('img', { name: /^Daily returns 2025/ })).toBeVisible({
    timeout: 30_000,
  });
  await expectAccessible(page, 'backtest calendar');
  // ADR 0079: the date field's calendar (the symbol's trading days) and its message for a typo.
  await strategy.getByRole('button', { name: 'Choose From on a calendar' }).click();
  await expect(page.getByRole('dialog', { name: /From/ })).toBeVisible();
  await expectAccessible(page, 'date field calendar');
  await page.keyboard.press('Escape');
  await strategy.getByLabel('From', { exact: true }).fill('31/02/2025');
  await strategy.getByLabel('From', { exact: true }).press('Enter');
  await expect(strategy.getByRole('alert')).toHaveText('Not a date: type it as DD/MM/YYYY.');
  await expectAccessible(page, 'date field error');
  await strategy.getByLabel('From', { exact: true }).press('Escape');

  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: 'Start at a random bar' }).click();
  await bar.getByRole('button', { name: 'Practice' }).click();
  await bar.getByRole('button', { name: 'Buy' }).click();
  await bar.getByRole('button', { name: 'Next bar' }).click();
  await expectAccessible(page, 'practice');
  await bar.getByRole('button', { name: 'End practice' }).click();
  await expect(page.getByRole('table', { name: 'Practice sessions' })).toContainText('AAPL', {
    timeout: 30_000,
  });
  await expectAccessible(page, 'practice results');
});

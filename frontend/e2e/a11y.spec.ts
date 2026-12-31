/** axe-core (WCAG 2.1 A and AA) on every screen of the app (Review 3, V6; `expectAccessible`). */
import { expect, test } from '@playwright/test';

import { drawnDesk, eachStep } from './deskScan.ts';
import {
  clearDrawings,
  expectAccessible,
  freshStart,
  openDetails,
  openLearnPage,
  openTab,
} from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

test.use({ viewport: { width: 1440, height: 900 } });

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('the chart and every sidebar tab', async ({ page }) => {
  test.setTimeout(120_000);
  await expectAccessible(page, 'chart');
  // Every tab: the rail's pinned ones and those under More tabs (UT2).
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  const pinned = await rail
    .getByRole('button', { name: /^Show / })
    .evaluateAll((buttons) =>
      buttons
        .map((b) => (b.getAttribute('aria-label') ?? '').replace(/^Show /, ''))
        .filter((n) => n !== 'names'),
    );
  await rail.getByRole('button', { name: 'More tabs' }).click();
  const more = await page
    .getByRole('menu', { name: 'More tabs' })
    .getByRole('menuitemcheckbox')
    .allTextContents();
  await page.keyboard.press('Escape');
  const names = [...pinned, ...more];
  expect(names.length).toBeGreaterThan(15);
  for (const name of names) {
    await openTab(page, name);
    await page.waitForTimeout(500);
    await expectAccessible(page, name);
  }
});

test('the Desk with a drawn plan, every step open (DT14)', async ({ page }) => {
  test.setTimeout(180_000);
  const steps = await drawnDesk(page);
  await eachStep(steps, async (title) => {
    await page.waitForTimeout(500);
    await expectAccessible(page, `Desk: ${title}`);
  });
  await clearDrawings(page);
});

test('the verdict cards and the details under them (G2)', async ({ page }) => {
  test.setTimeout(180_000);
  for (const name of ['Regime', 'Forecast', 'Risk', 'Volatility']) {
    await openTab(page, name);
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
  await clearDrawings(page); // the server keeps it for the next test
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
  await openLearnPage(page, 'Simple Moving Average');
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
  await planner.getByRole('tab', { name: 'Hindsight' }).click();
  await planner.getByLabel('Tickers to add').fill('AAPL');
  await planner.getByLabel('Tickers to add').press('Enter');
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  await planner.getByRole('table', { name: 'The final numbers' }).waitFor({ timeout: 30_000 });
  await expectAccessible(page, 'planner: Hindsight');
  await planner.getByRole('tab', { name: 'Mortgage' }).click();
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  await planner.getByRole('table', { name: 'The three ways' }).waitFor();
  await expectAccessible(page, 'planner: Mortgage');
  for (const tab of ['Apartment', 'Compare', 'Withdraw']) {
    await planner.getByRole('tab', { name: tab }).click();
    await expectAccessible(page, `planner: ${tab}`);
  }
});

test('the research pages', async ({ page }) => {
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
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
  await expect(markets.getByRole('region', { name: 'Israel', exact: true })).toContainText('since');
  await expectAccessible(page, 'markets');
  await markets
    .getByRole('region', { name: 'Movers' })
    .getByRole('radio', { name: 'Volume' })
    .click();
  await markets.getByRole('combobox', { name: 'Period' }).selectOption('1Y');
  await expectAccessible(page, 'markets: a year, by volume');
  // FL1: a symbol's menu.
  await markets
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'AAPL', exact: true })
    .click({ button: 'right' });
  await expect(page.getByRole('menu', { name: 'Symbol' })).toBeVisible();
  await expectAccessible(page, 'markets: the symbol menu');
});

test('the wall of charts, with one picked (WV4)', async ({ page }) => {
  await page.getByRole('button', { name: 'Wall', exact: true }).click();
  const wall = page.getByRole('region', { name: 'Wall', exact: true });
  await expect(wall.locator('path[data-dir]').first()).toBeAttached();
  await wall.getByRole('checkbox', { name: 'Select AAPL' }).check();
  await wall.getByRole('button', { name: 'Same scale' }).click();
  await expectAccessible(page, 'the wall');
});

test('the Status page and the monthly report’s window (DH8)', async ({ page }) => {
  await page.getByRole('button', { name: 'Open the status of the background services' }).click();
  await expect(page.getByRole('group', { name: 'When asked for' })).toBeVisible();
  await expectAccessible(page, 'the status');
  await seedLedger(page);
  await page.reload();
  await page.getByRole('button', { name: 'Page: Status' }).click();
  await page.getByRole('menuitemradio', { name: 'Portfolio' }).click();
  await page.getByRole('button', { name: 'Monthly report' }).click();
  const dialog = page.getByRole('dialog', { name: 'Monthly report' });
  await expect(dialog.getByRole('button', { name: 'Print', exact: true })).toBeEnabled();
  await expectAccessible(page, 'the monthly report');
});

// FL1 (ADR 0245): the pages of the rail with the parts this round changed.
test('Today, a rule row, a term’s definition, the changed settings and the holdings', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await seedLedger(page);
  await page.getByRole('button', { name: 'Open today' }).click();
  await expect(page.getByRole('group', { name: /^Movers · / })).toBeVisible();
  await expectAccessible(page, 'today');

  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('combobox', { name: 'Row 1.1: operator' }).selectOption('<');
  await screener.getByRole('checkbox', { name: 'Row 1.1: stays true until' }).check();
  await screener.getByRole('button', { name: 'Run screen' }).click();
  await expect(screener.getByRole('table', { name: 'Screen results' })).toBeVisible();
  await expectAccessible(page, 'screener: a rule row and its results');

  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Portfolio');
  await expect(page.getByRole('table', { name: /^Holdings/ })).toBeVisible();
  await expectAccessible(page, 'portfolio: the holdings');
  // WV8: where a number comes from, in Explain mode: the numbers are buttons, the window is open.
  await page.keyboard.press('Alt+w');
  await page
    .getByRole('button', { name: /^₪[\d,.]+$/ })
    .first()
    .click();
  await expect(page.locator('[data-result]')).toBeVisible();
  await expectAccessible(page, 'where a number comes from');
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  // WV5: the squares of the days, and the way to the value.
  await page.getByRole('tab', { name: 'Performance' }).click();
  await expect(page.getByRole('region', { name: 'Day by day' })).toBeVisible();
  await expectAccessible(page, 'portfolio: the days');
  await page.getByRole('tab', { name: 'Decisions' }).click();
  await expect(page.getByRole('region', { name: 'Where the value comes from' })).toBeVisible();
  await expectAccessible(page, 'portfolio: the way to the value');
  // WV6: the page of a day with a sale in it.
  await page.goto('/#/day/2026-01-07');
  await expect(page.getByRole('table', { name: 'What moved it' })).toBeVisible();
  await expect(page.getByRole('group', { name: 'Your note' })).toBeVisible();
  await expectAccessible(page, 'the page of a day');
  // WV7: the page of a symbol held.
  await page.goto('/#/symbol/AAPL');
  await expect(page.getByRole('table', { name: 'What you hold' })).toBeVisible();
  await expect(page.getByRole('group', { name: /^What you did · / })).toBeVisible();
  await expectAccessible(page, 'the page of a symbol');

  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const sectors = page.getByRole('region', { name: 'Sectors', exact: true });
  await sectors.getByRole('tab', { name: 'Residuals' }).click();
  await sectors.getByRole('link', { name: 'Half-life' }).focus();
  await expect(page.getByRole('tooltip').filter({ hasText: /half/i })).toBeVisible();
  await expectAccessible(page, 'a term’s definition');

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Appearance' }).click();
  await settings.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await settings.getByRole('checkbox', { name: 'Changed only' }).check();
  await expect(settings.getByRole('button', { name: 'Reset Density' })).toBeVisible();
  await expectAccessible(page, 'settings: changed only');
});

test('a backtest, its results and a practice session', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const strategy = page.getByRole('region', { name: 'Strategy' });
  await strategy
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await strategy.getByRole('button', { name: 'Run backtest' }).click();
  await expect(strategy.getByText(/Done: its numbers are in the results/)).toBeVisible({
    timeout: 30_000,
  });
  await expectAccessible(page, 'backtest results');
  // UX8: the sections' anchors and the profile's "i" open.
  await strategy
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name: 'Leaderboard' })
    .click();
  await strategy.getByRole('button', { name: 'About the Position profile' }).click();
  await expectAccessible(page, 'strategy sections and the profile facts');
  await page.keyboard.press('Escape');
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

test('a non-default interface (DEF3): paper, blue/orange gains, bold text and focus, comfortable', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Appearance' }).click();
  await settings.locator('label', { hasText: 'Paper' }).click();
  for (const [name, value] of [
    ['Gain and loss colors', 'blue_orange'],
    ['Gain and loss text', 'bold'],
    ['Focus ring', 'bold'],
    ['Density', 'comfortable'],
  ] as const) {
    await settings.getByRole('combobox', { name }).selectOption(value);
  }
  await expectAccessible(page, 'settings: appearance, non-default');
  await settings.getByRole('tab', { name: 'General' }).click();
  await expectAccessible(page, 'settings: general');
  await page.keyboard.press('Escape');
  await expectAccessible(page, 'chart, non-default');
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Markets' })).toBeVisible();
  await expectAccessible(page, 'markets, non-default');
});

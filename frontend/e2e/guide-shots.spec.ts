import { join } from 'node:path';

import { test, type Page } from '@playwright/test';

import { freshStart, openDetails } from './fixtures.ts';
import { measure, undo } from './guideWalk.ts';

/**
 * The user guide's screenshots (docs/guide/img), taken on the E2E data at 1280 px and twice the
 * pixels, in the default dark theme. Only `scripts/guide-shots` runs them (GUIDE_SHOTS=1); CI
 * checks that every picture a chapter names exists (backend/tests/unit/test_guide.py), not its
 * pixels, since fonts differ between machines.
 */
const IMG = join(import.meta.dirname, '..', '..', 'docs', 'guide', 'img');

test.skip(!process.env['GUIDE_SHOTS'], 'run by scripts/guide-shots only');
test.use({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 });

async function chartWithIndicators(page: Page) {
  await freshStart(page);
  const canvas = page.getByTestId('chart-canvas');
  await canvas.waitFor();
  for (const query of ['sma', 'rsi']) {
    await canvas.click();
    await page.keyboard.press('/');
    await page.keyboard.type(query);
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('option').first().waitFor();
    await page.keyboard.press('Enter');
  }
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
}

const shot = (name: string) => ({
  path: join(IMG, `${name}.png`),
  animations: 'disabled' as const,
});

test('the chart', async ({ page }) => {
  await chartWithIndicators(page);
  await page.screenshot(shot('overview'));
  await page.getByRole('toolbar', { name: 'App toolbar' }).screenshot(shot('top-toolbar'));
  await page.getByRole('navigation', { name: 'Drawing tools' }).screenshot(shot('drawing-toolbar'));
  await page
    .getByRole('contentinfo', { name: 'Chart range and scale' })
    .screenshot(shot('bottom-bar'));
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('sidebar'));

  await page.getByRole('button', { name: 'Open chart settings' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('chart-settings'));
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
  await page.waitForTimeout(1500);
  await page.screenshot(shot('several-charts'));
});

test('indicators and analysis', async ({ page }) => {
  await chartWithIndicators(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await dialog.getByRole('region', { name: 'Preview' }).waitFor();
  await page.waitForTimeout(1500);
  await dialog.screenshot(shot('indicators-dialog'));
  await page.keyboard.press('Escape');

  await measure(
    page,
    'Statistics',
    [
      [0.35, 0.3],
      [0.65, 0.3],
    ],
    true,
  );
  await page.getByRole('region', { name: 'Returns' }).waitFor();
  await page.waitForTimeout(500);
  await page.screenshot(shot('statistics'));
  await undo(page);

  await measure(page, 'Trade plan', [
    [0.45, 0.4],
    [0.6, 0.25],
    [0.6, 0.5],
  ]);
  await page
    .getByRole('region', { name: 'Headline' })
    .filter({ hasText: 'expected' })
    .waitFor({ timeout: 30_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('trade-plan'));
  await undo(page);

  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await page.getByRole('button', { name: 'Show risk' }).click();
  await openDetails(page);
  await page.waitForTimeout(500);
  await sidebar.screenshot(shot('risk'));
});

test('data', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page.getByRole('button', { name: 'Show data quality' }).click();
  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await sidebar.getByRole('region', { name: 'Backfill' }).waitFor();
  await page.mouse.move(0, 0); // the rail button's tooltip would cover the table
  await page.waitForTimeout(1000);
  await sidebar.screenshot(shot('data-quality'));
  // The heading, the status line and the table: the note under it runs into the bottom bar.
  const region = sidebar.getByRole('region', { name: 'Backfill' });
  const box = await region.boundingBox();
  const table = await region.getByRole('table').boundingBox();
  if (box === null || table === null) throw new Error('no backfill table');
  await page.screenshot({
    ...shot('backfill'),
    clip: { ...box, height: table.y + table.height - box.y + 8 },
  });
});

test('strategies', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await panel.getByRole('tab', { name: 'Overview' }).waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('strategy-backtest'));

  await tab
    .getByRole('region', { name: 'Evaluate' })
    .getByRole('button', { name: 'Walk-forward' })
    .click();
  await panel.getByRole('table', { name: 'Windows' }).waitFor({ timeout: 90_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('strategy-evaluate'));

  await tab
    .getByRole('region', { name: 'Watchlist' })
    .getByRole('button', { name: 'Run on watchlist' })
    .click();
  await panel.getByRole('table', { name: 'Symbols' }).waitFor({ timeout: 90_000 });
  await panel.getByRole('tab', { name: 'Sectors' }).click();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('watchlist-sectors'));
});

test('leaderboard', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const board = page.getByRole('region', { name: 'Leaderboard' });
  await board.getByLabel('Profile').selectOption('long_term');
  await board.getByLabel('Symbols').fill('AAPL, NVDA');
  await board.getByLabel('In sample, years').fill('5');
  await board.getByLabel('Out of sample, years').fill('2');
  await board.getByLabel('Out of sample, years').blur();
  await board.getByRole('button', { name: 'Run' }).click();
  await board.getByText('is seen only by the chosen model').waitFor({ timeout: 180_000 });
  await board.getByRole('table', { name: 'Leaderboard rows' }).scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('leaderboard'));
});

test('markets and research', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  const views = page.getByRole('navigation', { name: 'Views' });
  await views.getByRole('button', { name: 'Markets' }).click();
  const markets = page.getByRole('region', { name: 'Markets', exact: true });
  await markets.getByRole('table', { name: 'Breadth by market' }).waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('markets'));

  await views.getByRole('button', { name: 'Research' }).click();
  const research = page.getByRole('region', { name: 'Research', exact: true });
  await research.getByRole('tab', { name: 'Rotation' }).click();
  await research.getByRole('table', { name: 'Rotation by symbol' }).waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-rotation'));
});

test('planner', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await planner.getByLabel('Value path', { exact: true }).selectOption('historical');
  await planner.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await planner.getByRole('button', { name: 'Compare', exact: true }).click();
  await planner
    .getByRole('button', { name: 'Download CSV: net worth' })
    .waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('planner-compare'));
});

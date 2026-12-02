import { join } from 'node:path';

import { test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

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

/** Picks a tool of the measurement group and draws it through `points` (fractions of the chart). */
async function measure(page: Page, tool: string, points: [number, number][], drag = false) {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => [box.x + box.width * x, box.y + box.height * y] as const;
  await page.getByRole('button', { name: 'Forecasting and measurement tools: all tools' }).click();
  await page.getByRole('menuitemradio', { name: tool, exact: true }).click();
  const [first, ...rest] = points;
  if (first === undefined) return;
  if (drag) {
    await page.mouse.move(...at(...first));
    await page.mouse.down();
    for (const p of rest) await page.mouse.move(...at(...p), { steps: 6 });
    await page.mouse.up();
  } else {
    for (const p of points) {
      await page.mouse.move(...at(...p), { steps: 4 });
      await page.mouse.click(...at(...p));
    }
  }
  await page.keyboard.press('Escape');
  await page.mouse.move(0, 0);
}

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
  await page
    .getByRole('toolbar', { name: 'App toolbar' })
    .getByRole('button', { name: 'Undo', exact: true })
    .click();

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
  await page
    .getByRole('toolbar', { name: 'App toolbar' })
    .getByRole('button', { name: 'Undo', exact: true })
    .click();

  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await page.getByRole('button', { name: 'Show risk' }).click();
  await page.locator('summary', { hasText: 'Details' }).click({ timeout: 30_000 });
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
  await sidebar.getByRole('region', { name: 'Backfill' }).screenshot(shot('backfill'));
});

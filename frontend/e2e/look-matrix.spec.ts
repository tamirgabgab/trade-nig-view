import { join } from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import type { components } from '../src/api/schema.ts';
import { clearLedger, freshStart } from './fixtures.ts';
import { seedSales } from './ledgerSeed.ts';

/**
 * The look matrix (ER0, ADR 0220): every theme with every chart background, every view in Dark
 * and Light, ER6's pages over their backgrounds and Terminal mode on Amber terminal, and QW7's
 * Portfolio with a ledger and My colors on every theme, at 1440 × 900 on the E2E data, into
 * data/look-matrix/<label>/ (not in git), so a phase has its before and after side by side. Only `scripts/look-matrix` runs it
 * (LOOK_MATRIX=<label>). Animated backgrounds are shot as their still frame (Motion: Reduced).
 */
const LABEL = process.env['LOOK_MATRIX'] ?? '';
const OUT = join(import.meta.dirname, '..', '..', 'data', 'look-matrix', LABEL);

test.skip(!LABEL, 'run by scripts/look-matrix only');
test.use({ viewport: { width: 1440, height: 900 } });

type Appearance = components['schemas']['Appearance'];
const THEMES = [
  'dark',
  'light',
  'midnight',
  'graphite',
  'amber',
  'paper',
  'contrast',
  'black',
] as const;
const BACKDROPS = [
  'solid',
  'gradient',
  'topo',
  'ghost',
  'image',
  'candles',
  'ticker',
  'aurora',
  'dots',
  'blueprint',
  'grain',
  'hatch',
  'regime',
] as const;
// A theme or a background added to the settings model (ER2, ER3) fails the typecheck until it
// is listed here.
export const allListed: [
  Exclude<Appearance['theme'], (typeof THEMES)[number]>,
  Exclude<Appearance['backdrop'], (typeof BACKDROPS)[number]>,
] extends [never, never]
  ? true
  : never = true;
const VIEWS = [
  'chart',
  'markets',
  'research',
  'planner',
  'agents',
  'calendar',
  'screener',
  'board',
  'portfolio',
  'today',
  'wall',
  'day',
] as const;

// The Image background's picture: a still diagonal of two colours with a few circles.
const IMAGE =
  'data:image/svg+xml;base64,' +
  Buffer.from(
    '<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900">' +
      '<defs><linearGradient id="g" x2="1" y2="1"><stop offset="0" stop-color="#1e3a8a"/>' +
      '<stop offset="1" stop-color="#9a3412"/></linearGradient></defs>' +
      '<rect width="1600" height="900" fill="url(#g)"/>' +
      '<circle cx="400" cy="300" r="180" fill="#fde68a" opacity=".5"/>' +
      '<circle cx="1200" cy="600" r="260" fill="#a7f3d0" opacity=".4"/></svg>',
  ).toString('base64');

/** The whole look set at once, never merged with the cell before (a merge carried a background
 *  over in the review's first screenshots). */
async function look(
  page: Page,
  theme: Appearance['theme'],
  backdrop: Appearance['backdrop'],
  extra: Partial<Appearance> = {},
) {
  const doc = (await (await page.request.get('/api/settings')).json()) as {
    revision: number;
    settings: { appearance: Appearance };
  };
  doc.settings.appearance = {
    ...doc.settings.appearance,
    theme,
    backdrop,
    accent: 'theme',
    motion: 'reduced',
    page_backdrop: false,
    terminal_mode: false,
    ...extra,
  };
  const saved = await page.request.put('/api/settings', {
    data: { revision: doc.revision, settings: doc.settings },
  });
  expect(saved.ok()).toBe(true);
  await page.evaluate((image) => {
    localStorage.setItem(
      'chartlab.backdropImage',
      JSON.stringify({ state: { image }, version: 1 }),
    );
  }, IMAGE);
}

async function open(page: Page, view: (typeof VIEWS)[number], theme: Appearance['theme']) {
  await page.goto(`/#/${view}`);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
  if (view === 'chart') {
    await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  } else {
    await expect(page.getByRole('heading').first()).toBeVisible();
  }
  // A page still reading shows a skeleton (G0) or a busy region.
  await expect(page.locator('[data-late], [aria-busy="true"]')).toHaveCount(0);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(600); // the last paint of the chart and the backdrop
}

for (const theme of THEMES) {
  test(`chart backgrounds: ${theme}`, async ({ page }) => {
    test.setTimeout(180_000);
    await freshStart(page);
    for (const backdrop of BACKDROPS) {
      await look(page, theme, backdrop);
      await open(page, 'chart', theme);
      const drawn = page.getByTestId('chart-backdrop').first();
      await expect(drawn).toHaveAttribute('data-backdrop', backdrop);
      // Ghost waits for the weekly bars, Image for the stored picture: shot once drawn.
      if (backdrop === 'ghost') await expect(drawn.locator('path')).toHaveCount(1);
      if (backdrop === 'image')
        await expect(drawn.locator('[style*="background-image"]')).toHaveCount(1);
      await page.screenshot({ path: join(OUT, 'chart', `${theme}-${backdrop}.png`) });
    }
  });
}

for (const theme of ['dark', 'light'] as const) {
  test(`views: ${theme}`, async ({ page }) => {
    test.setTimeout(180_000);
    await freshStart(page);
    await look(page, theme, 'solid');
    for (const view of VIEWS) {
      await open(page, view, theme);
      await page.screenshot({ path: join(OUT, 'views', `${theme}-${view}.png`) });
    }
  });
}

// ER6: the still backgrounds that may lie behind Today's and Markets' cards too.
const PAGE_BACKDROPS = [
  'gradient',
  'topo',
  'dots',
  'blueprint',
  'grain',
  'hatch',
  'image',
] as const;

for (const theme of ['dark', 'light'] as const) {
  test(`page backgrounds: ${theme} (ER6)`, async ({ page }) => {
    test.setTimeout(180_000);
    await freshStart(page);
    for (const backdrop of PAGE_BACKDROPS) {
      await look(page, theme, backdrop, { page_backdrop: true });
      for (const view of ['markets', 'today'] as const) {
        await open(page, view, theme);
        await expect(page.getByTestId('page-backdrop')).toHaveAttribute('data-backdrop', backdrop);
        await page.screenshot({ path: join(OUT, 'pages', `${theme}-${view}-${backdrop}.png`) });
      }
    }
  });
}

test('Terminal mode on Amber terminal (ER6)', async ({ page }) => {
  await freshStart(page);
  await look(page, 'amber', 'solid', { terminal_mode: true });
  for (const view of ['chart', 'markets'] as const) {
    await open(page, view, 'amber');
    await expect(page.locator('html')).toHaveAttribute('data-terminal', '');
    await page.screenshot({ path: join(OUT, 'views', `amber-terminal-${view}.png`) });
  }
});

/** Portfolio on the seeded ledger, its numbers in. */
async function portfolio(page: Page, theme: Appearance['theme']) {
  await open(page, 'portfolio', theme);
  await expect(page.getByRole('table', { name: 'Holdings', exact: true })).toBeVisible();
  await expect(page.locator('[data-late], [aria-busy="true"]')).toHaveCount(0);
}

for (const theme of ['dark', 'light'] as const) {
  test(`Portfolio with a ledger: ${theme} (QW7)`, async ({ page }) => {
    test.setTimeout(180_000);
    await freshStart(page);
    await seedSales(page);
    await look(page, theme, 'solid');
    await portfolio(page, theme);
    for (const tab of ['Holdings', 'Allocation', 'Performance', 'Income & tax']) {
      await page.getByRole('tab', { name: tab, exact: true }).click();
      await expect(page.locator('[data-late], [aria-busy="true"]')).toHaveCount(0);
      await page.waitForTimeout(600);
      const file = `${theme}-${tab.replace(' & ', '-').toLowerCase()}.png`;
      await page.screenshot({ path: join(OUT, 'portfolio', file) });
    }
    await clearLedger(page);
  });
}

// Blue for a gain, orange for a loss: far from every theme's own green and red.
const MINE = { pnl: 'my_colors', gain_color: '#2f6fe4', loss_color: '#ffa657' } as const;

for (const theme of THEMES) {
  test(`My colors: ${theme} (QW7)`, async ({ page }) => {
    test.setTimeout(180_000);
    await freshStart(page);
    await seedSales(page);
    await look(page, theme, 'solid', MINE);
    await portfolio(page, theme);
    await page.screenshot({ path: join(OUT, 'mine', `${theme}-portfolio.png`) });
    await open(page, 'markets', theme);
    await page.screenshot({ path: join(OUT, 'mine', `${theme}-markets.png`) });
    await clearLedger(page);
  });
}

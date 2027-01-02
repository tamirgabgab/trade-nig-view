import { readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { seedLedger, seedSales } from './ledgerSeed.ts';

/** Phase DP's demo (docs/DP_PLAN.md) on the E2E data. `scripts/demo-videos DP` records it. */

test.use({ timezoneId: 'Asia/Jerusalem' });
test.beforeEach(async ({ page }) => {
  await freshStart(page);
});
test.afterEach(async ({ page }) => {
  await clearLedger(page);
});
test.afterEach(saveDemo);

const views = (page: Page) => page.getByRole('navigation', { name: 'Views' });
const portfolio = (page: Page) => page.getByRole('region', { name: 'Portfolio', exact: true });
const TABS = [
  'Holdings',
  'Performance',
  'Decisions',
  'Allocation',
  'Risk',
  'Stress',
  'Income & tax',
  'Net worth',
  'Goals',
];

test('the way to Today and Portfolio, and a Portfolio with more room (DP1)', async ({ page }) => {
  await seedLedger(page);
  await reload(page);
  const region = portfolio(page);
  const tab = (name: string) => region.getByRole('tab', { name, exact: true }).click();

  await demoStep(
    page,
    '2551',
    'Today and Portfolio are in the top bar of every page, and on the chart in the rail; Alt+Shift+0 opens Today',
    async () => {
      await views(page).getByRole('button', { name: 'Planner', exact: true }).click();
      await views(page).getByRole('button', { name: 'Portfolio', exact: true }).click();
      await expect(region).toBeVisible();
      await expect(views(page).getByRole('button', { name: 'Portfolio' })).toHaveAttribute(
        'aria-current',
        'page',
      );
      await page.keyboard.press('Alt+Shift+0');
      await expect(page.getByRole('region', { name: 'Today', exact: true })).toBeVisible();
      await page.getByRole('button', { name: 'More pages' }).click();
      await page.getByRole('menuitemradio', { name: 'Calendar' }).click();
      await expect(page.getByRole('button', { name: 'Page: Calendar' })).toBeVisible();
      await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
      await expect(views(page).getByRole('button', { name: 'Portfolio' })).toHaveCount(0);
      await page
        .getByRole('toolbar', { name: 'Sidebar widgets' })
        .getByRole('button', { name: 'Open portfolio' })
        .click();
      await expect(region).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2552',
    'The value and its changes are large in Holdings and Performance, and one line in the other tabs',
    async () => {
      const headline = region.getByRole('region', { name: 'Portfolio value' });
      const height = async () => (await headline.boundingBox())?.height ?? 0;
      await tab('Performance');
      const value = (await headline.locator('dd').first().innerText()).trim();
      expect(value).toMatch(/^₪[\d,]+\.\d\d$/);
      const tall = await height();
      await tab('Allocation');
      await expect(headline).toContainText(value);
      await expect(headline).toContainText(/Day.*%.*Since the start.*%.*On what is held.*%/s);
      expect(await height()).toBeLessThan(tall / 2);
    },
  );

  await demoStep(
    page,
    '2553',
    'What the portfolio’s numbers stand on is said once above the tabs, in every tab',
    async () => {
      for (const name of TABS) {
        await tab(name);
        await expect(region.getByRole('tabpanel')).toBeVisible();
        await expect(region.getByText(/reading/i)).toHaveCount(0);
        await expect(region.getByText('NOBARS.TA: no price, counted at its cost')).toHaveCount(1);
        await expect(region.getByText(/prices? carried from /).first()).toBeVisible();
      }
    },
  );
});

test('tables out to a file and to Excel, and a shorter Today (DP1)', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await seedSales(page);
  await reload(page);
  await openTab(page, 'Portfolio');
  const region = portfolio(page);

  await demoStep(
    page,
    '2554',
    'Transactions: Download CSV saves the rows picked, and Copy for Excel puts them on the clipboard',
    async () => {
      const list = region.getByRole('region', { name: 'Transactions' });
      await list.getByRole('combobox', { name: 'Kind' }).selectOption('sell');
      const waits = page.waitForEvent('download');
      await list.getByRole('button', { name: 'Download CSV: Transactions' }).click();
      const file = await waits;
      expect(file.suggestedFilename()).toMatch(/^transactions_sell_\d{4}-\d\d-\d\d\.csv$/);
      const lines = readFileSync(await file.path(), 'utf-8')
        .trim()
        .split('\r\n');
      expect(lines[0]).toContain('day,account,kind,symbol,units,');
      await list.getByRole('button', { name: 'Copy for Excel: Transactions' }).click();
      await expect(page.getByText('Copied Transactions')).toBeVisible();
      const cells = await page.evaluate(() => navigator.clipboard.readText());
      const rows = cells.split('\r\n').map((row) => row.split('\t'));
      expect(rows).toHaveLength(lines.length);
      expect(new Set(rows.slice(1).map((row) => row[2]))).toEqual(new Set(['sell']));
    },
  );

  await demoStep(
    page,
    '2555',
    'Today lists the five newest transactions you typed, and the rest open with a click',
    async () => {
      await views(page).getByRole('button', { name: 'Today', exact: true }).click();
      const card = page
        .getByRole('region', { name: 'Today', exact: true })
        .getByRole('group', { name: /^Portfolio · / });
      const typed = card.getByRole('button', { name: /^Added / });
      await expect(typed).toHaveCount(5);
      const more = card.getByText(/^\d+ more transactions$/);
      const rest = Number((await more.innerText()).split(' ')[0]);
      await more.click();
      await expect(typed).toHaveCount(5 + rest);
    },
  );
});

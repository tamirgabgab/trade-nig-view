import { expect, test } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { freshStart, openTab, reload } from './fixtures.ts';

/**
 * Phase UI's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos UI` records it. UI1 (ADR 0254): 2032 to 2039.
 */

test.afterEach(saveDemo);

const STALE = 'The inputs changed since this run.';

test('a plan changed and run again', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Market' }).click();
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  const amount = market.getByLabel('Deposit amount 1');
  const net = market.getByText('Net value on 02/01/2025').locator('..');
  const change = net.locator('dd').nth(1);

  await demoStep(
    page,
    '2032',
    'Planner › Market: the account along the plan, its value, what was deposited and the value in real shekels',
    async () => {
      await market.getByRole('button', { name: 'Run', exact: true }).click();
      const chart = market.getByRole('img', { name: /^The account along the plan: / });
      await expect(chart).toHaveAccessibleName(/Value, Deposited and Value, real$/);
      await expect(chart.locator('polyline')).toHaveCount(3);
      await chart.scrollIntoViewIfNeeded();
      const box = await chart.boundingBox();
      if (box === null) throw new Error('no chart');
      await page.mouse.move(box.x + box.width * 0.4, box.y + box.height / 2);
      await expect(market.locator('figcaption').first()).toContainText(
        /^\d{2}\/\d{2}\/\d{4} · Value ₪[\d,.]+ · Deposited ₪[\d,.]+ · Value, real ₪[\d,.]+/,
      );
    },
  );

  await demoStep(
    page,
    '2033',
    'Change the first deposit: the results are dimmed under a line that says so, until the value is back',
    async () => {
      await amount.fill('20000');
      await amount.blur();
      await expect(market.getByText(STALE)).toBeVisible();
      await expect(market.locator('[data-stale]')).toHaveCSS('opacity', '0.7');
      await amount.fill('10000');
      await amount.blur();
      await expect(market.getByText(STALE)).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2034',
    'Ctrl+Enter in the field runs it: under each headline number, its difference from the previous run',
    async () => {
      await amount.fill('20000');
      await page.keyboard.press('Control+Enter');
      await expect(market.getByText(/the difference from the previous run/)).toBeVisible();
      await expect(change).toHaveText(/^\+₪[\d,]+\.\d{2}$/);
      await expect(market.getByText(STALE)).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2035',
    'Keep as baseline: the next runs are set against this one, also after a reload, until Clear baseline',
    async () => {
      await market.getByRole('button', { name: 'Keep as baseline' }).click();
      await expect(market.getByText(/^This run is the baseline, kept on /)).toBeVisible();
      await amount.fill('10000');
      await page.keyboard.press('Control+Enter');
      await expect(change).toHaveText(/^−₪[\d,]+\.\d{2}$/);
      const before = await change.innerText();
      await reload(page);
      await market.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(market.getByText(/the difference from the baseline kept on /)).toBeVisible();
      await expect(change).toHaveText(before);
      await market.getByRole('button', { name: 'Clear baseline' }).click();
      await expect(change).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2036',
    'The deposits, a row a year with its sums; a year opens to its deposits, and the CSV keeps every one',
    async () => {
      const table = market.getByRole('table', { name: 'Deposits' });
      await expect(table.locator('tbody tr')).toHaveCount(10);
      await table.getByRole('button', { name: '2016' }).click();
      await expect(table.locator('tbody tr')).toHaveCount(22);
      await expect(market.getByRole('button', { name: 'Download CSV: deposits' })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2037',
    'Planner › Apartment: its value, the mortgage balance and the net worth if sold, from the purchase to the sale',
    async () => {
      await planner.getByRole('tab', { name: 'Apartment' }).click();
      const home = planner.getByRole('tabpanel', { name: 'Apartment' });
      await home.getByRole('button', { name: 'Run', exact: true }).click();
      const chart = home.getByRole('img', { name: /^The apartment along the plan: / });
      await expect(chart).toHaveAccessibleName(/Value, Mortgage balance and Net worth if sold$/);
      await chart.scrollIntoViewIfNeeded();
      const schedule = home.getByRole('table', { name: 'Mortgage schedule' });
      await schedule.getByRole('button').first().click();
      await expect(schedule.getByRole('button').first()).toHaveAttribute('aria-expanded', 'true');
    },
  );
});

test('a backtest whose form changed', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 90_000);
  await freshStart(page);
  await openTab(page, 'Strategy');
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });

  await demoStep(
    page,
    '2038',
    'Strategy: a click on a section in the menu marks that section, not the one above it',
    async () => {
      const menu = tab.getByRole('navigation', { name: 'Strategy sections' });
      for (const name of ['Evaluate', 'Backtest']) {
        await menu.getByRole('button', { name }).click();
        await expect(menu.getByRole('button', { name })).toHaveAttribute(
          'aria-current',
          'location',
        );
      }
    },
  );

  await demoStep(
    page,
    '2039',
    'Run backtest is the blue button; a capital changed after the run dims its results until Run again',
    async () => {
      const run = tab.getByRole('button', { name: 'Run backtest' });
      await expect(run).toHaveAttribute('data-variant', 'primary');
      await run.click();
      const panel = page.getByRole('region', { name: 'Results panel' });
      const equity = panel.getByRole('img').first();
      await expect(equity).toHaveAccessibleName(/strategy ended at/, { timeout: 30_000 });
      await tab.getByLabel('Capital').fill('50000');
      await tab.getByLabel('Capital').blur();
      const stale = panel.getByText(/^The strategy, its costs or its dates changed/);
      await expect(stale).toBeVisible();
      await panel.getByRole('button', { name: 'Run again' }).click();
      await expect(stale).toBeHidden();
      await expect(equity).toHaveAccessibleName(/strategy ended at/, { timeout: 30_000 });
    },
  );
});

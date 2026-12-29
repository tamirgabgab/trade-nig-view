import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/** Phase DH's demo (docs/DH_PLAN.md) on the E2E data. `scripts/demo-videos DH` records it. */

test.use({ timezoneId: 'Asia/Jerusalem' });
test.beforeEach(async ({ page }) => {
  await freshStart(page);
});
test.afterEach(async ({ page }) => {
  await clearLedger(page);
});
test.afterEach(saveDemo);

const portfolio = (page: Page) => page.getByRole('region', { name: 'Portfolio', exact: true });
const percent = (text: string) => Number(text.replace('−', '-').replace('%', ''));

test('the portfolio’s falls, its warnings, the apartment’s name and a plan with no trade (DH0)', async ({
  page,
}) => {
  const id = await seedLedger(page);
  // Mostly shekels, against a target of half in dollars.
  const added = await page.request.post('/api/ledger/transactions', {
    data: {
      account_id: id,
      kind: 'deposit',
      currency: 'ILS',
      amount: 60_000,
      day: '2026-02-02',
    },
  });
  expect(added.ok(), await added.text()).toBe(true);
  const saved = await page.request.put('/api/ledger/targets/currency', {
    data: { weights: { USD: 50, ILS: 50 } },
  });
  expect(saved.ok(), await saved.text()).toBe(true);
  await reload(page);
  await openTab(page, 'Portfolio');
  const region = portfolio(page);
  const tab = (name: string) => region.getByRole('tab', { name, exact: true }).click();
  await tab('Performance');

  await demoStep(
    page,
    '2325',
    'Performance: how far the portfolio is from its peak, and its five deepest falls beside the benchmark',
    async () => {
      const benchmark = region.getByRole('textbox', { name: 'Benchmark' });
      await benchmark.fill('SPY');
      await benchmark.press('Enter');
      const falls = region.getByRole('region', { name: 'Deepest falls' });
      await expect(falls.getByRole('columnheader', { name: 'SPY' })).toBeVisible();
      await falls.scrollIntoViewIfNeeded();
      const rows = falls.getByRole('table', { name: 'Deepest falls' }).locator('tbody tr');
      const depths = (await rows.locator('td:nth-child(4)').allInnerTexts()).map(percent);
      expect(depths.length).toBeGreaterThan(0);
      expect(depths.length).toBeLessThanOrEqual(5);
      expect(depths).toEqual([...depths].sort((a, b) => a - b));
      await expect(falls.getByLabel('Below the peak')).toContainText(
        `The deepest fall was ${(await rows.first().locator('td:nth-child(4)').innerText()).trim()}`,
      );
    },
  );

  await demoStep(
    page,
    '2326',
    'The prices carried from an earlier day are one line that opens; a holding at its cost stays in sight',
    async () => {
      await tab('Allocation');
      const fold = region.getByText(/^\d+ prices carried from /);
      await expect(fold).toBeVisible();
      await expect(region.getByText('NOBARS.TA: no price, counted at its cost')).toBeVisible();
      const one = region.getByText(/^AAPL: price carried from /);
      await expect(one).toBeHidden();
      await fold.click();
      await expect(one).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2327',
    'A rebalancing plan with no trade says how far the portfolio is, and why there is none',
    async () => {
      await region.getByRole('radio', { name: 'Currency', exact: true }).click();
      const plan = region.getByRole('region', { name: 'Rebalancing plan' });
      await plan.getByRole('button', { name: 'Make plan' }).click();
      await expect(
        plan.getByText(/^No trade, and \w+ is at [\d.]+% against a target of 50\.00%: /),
      ).toContainText('does not convert the cash an account already has');
    },
  );

  await demoStep(
    page,
    '2328',
    'Net worth: the Planner’s tab is called Apartment there too',
    async () => {
      await tab('Net worth');
      await region
        .getByRole('combobox', { name: 'Apartment' })
        .selectOption('The Planner’s Apartment tab');
      await expect(
        region.getByRole('table', { name: 'Net worth today' }).getByText('Mortgage balance'),
      ).toBeVisible();
    },
  );
});

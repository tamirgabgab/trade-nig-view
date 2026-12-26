import { expect, test } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase ES's demo (OP3): each step on the E2E data, as the screen shows it.
 * `scripts/demo-videos ES` records it. ES7 (ADR 0275): 2213 to 2218.
 */

test.afterEach(saveDemo);

test('the employer’s shares by the official rules', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  const results = equity.getByRole('group', { name: 'ESPP results' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2021');
  // The rule chosen's cells: its name, net, tax and effective rate.
  const chosen = results
    .getByRole('table', { name: 'Sale rules compared' })
    .getByRole('row', { name: /\(chosen\)/ });
  const linkage = equity.getByRole('combobox', { name: 'Cost linked to' });

  await demoStep(
    page,
    '2213',
    'Planner › Equity: every tax rule was read in an official document, so nothing says “Not verified”',
    async () => {
      await expect(chosen).toBeVisible();
      await expect(equity).not.toContainText('Not verified');
      await expect(linkage).toHaveValue('currency');
    },
  );

  const dollar = await chosen.innerText();
  await demoStep(
    page,
    '2214',
    'Cost linked to › The CPI: what the law does when the company did not choose the dollar; the tax moves',
    async () => {
      await linkage.selectOption('The CPI');
      await expect.poll(() => chosen.innerText()).not.toBe(dollar);
      await linkage.selectOption('The share’s currency (the dollar)');
      await expect.poll(() => chosen.innerText()).toBe(dollar);
    },
  );

  await demoStep(
    page,
    '2215',
    'The two choices against the official rule stay yours, and each says what it does to the tax',
    async () => {
      const from = equity.getByRole('combobox', { name: '24 months from' });
      await from.selectOption('offering');
      await expect(equity.getByText(/form 926 counts the 24 months/)).toBeVisible();
      await from.selectOption('purchase');
      const insurance = equity.getByRole('checkbox', { name: /National Insurance/ });
      await insurance.uncheck();
      await expect(equity.getByText(/^Section 345A/)).toBeVisible();
      await insurance.check();
      await expect(equity.getByText(/^Section 345A/)).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2216',
    'The second track has its right name: No trustee, section 102(c)',
    async () => {
      const track = equity.getByRole('combobox', { name: 'Tax track' });
      await track.selectOption('No trustee, section 102(c)');
      await expect(equity.getByRole('combobox', { name: '24 months from' })).toBeDisabled();
      await expect.poll(() => chosen.innerText()).not.toBe(dollar);
    },
  );
});

test('a study fund above its ceiling', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  const table = market.getByRole('table', { name: 'Savings vehicles' });
  const fund = table.getByRole('row', { name: /^Study fund/ });
  const run = async (): Promise<number> => {
    const ran = page.waitForResponse((r) => r.request().method() === 'POST');
    await market.getByRole('button', { name: 'Run', exact: true }).click();
    expect((await ran).ok()).toBe(true);
    await expect(market.getByText('The inputs changed since this run.')).toHaveCount(0);
    // Where, deposited, above the ceiling, value, tax.
    return Number((await fund.getByRole('cell').nth(4).innerText()).replace(/[^0-9.]/g, ''));
  };
  let real = 0;

  await demoStep(
    page,
    '2217',
    'Market › Savings vehicles: a study fund above its ceiling pays 25% on its real gain, by the law',
    async () => {
      await planner.getByRole('tab', { name: 'Market' }).click();
      await market.getByLabel('Ticker 1').fill('aapl');
      await market.getByLabel('Deposit amount 1').fill('100000');
      await market.getByLabel('Compare with a study fund and a provident fund').check();
      real = await run();
      expect(real).toBeGreaterThan(0);
    },
  );

  await demoStep(
    page,
    '2218',
    'Settings › Tax: one tick taxes the nominal gain instead, stricter; the next run’s tax is higher',
    async () => {
      const settings = page.getByRole('dialog', { name: 'Settings' });
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      await settings.getByRole('tab', { name: 'Tax' }).click();
      await settings.getByLabel(/^Tax a study fund’s nominal gain/).check();
      await page.keyboard.press('Escape');
      await expect(market.getByText('The inputs changed since this run.')).toBeVisible();
      expect(await run()).toBeGreaterThan(real);
    },
  );
});

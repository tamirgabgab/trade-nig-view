import { expect, test, type Locator } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase MG's demo (MG2): a part of a mortgage repaid early or its money invested, the bank's fee,
 * the return that decides, and the loan and the money of the other screens.
 * `scripts/demo-videos MG` records it.
 */

test.afterEach(saveDemo);

const number = (text: string) => Number(text.replace('−', '-').replace(/[₪%,+]/g, ''));

/** A row of a table by its first cell: the values after it. */
const values = async (table: Locator, name: RegExp) =>
  (await table.getByRole('row', { name }).getByRole('cell').allInnerTexts()).slice(1);

test('mortgage: repay and shorten, repay and lower, or invest (MG2)', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Mortgage' }).click();
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  const ways = tab.getByRole('table', { name: 'The three ways' });
  const bars = tab.getByRole('table', { name: 'The return that decides' });
  const fee = tab.getByRole('table', { name: 'The bank’s fee' });
  const run = async () => {
    await tab.getByRole('button', { name: 'Run', exact: true }).click();
    await expect(tab.getByText('The inputs changed since this run.')).toHaveCount(0);
  };

  await demoStep(
    page,
    '2378',
    'Planner, Mortgage: an example loan of three tracks is there, and Run shows three ways',
    async () => {
      await expect(tab.getByLabel('Track 3 type')).toHaveValue('variable_linked');
      await run();
      await expect(tab.getByText(/^After the account’s fees, above/)).toBeVisible();
      await expect(ways.getByRole('columnheader')).toHaveText([
        '',
        'Invest',
        'Repay and shorten',
        'Repay and lower',
      ]);
    },
  );

  await demoStep(
    page,
    '2379',
    'Shortening keeps the payment and ends earlier; lowering keeps the end and pays less a month',
    async () => {
      const [kept = 0, shorter = 0, lower = 0] = (await values(ways, /^Payments left/)).map(number);
      expect(shorter).toBeLessThan(kept);
      expect(lower).toBe(kept);
      const payment = (await values(ways, /^The next payment/)).map(number);
      expect(payment[1]).toBeCloseTo(payment[0] ?? 0, 1);
      expect(payment[2]).toBeLessThan(payment[0] ?? 0);
    },
  );

  await demoStep(
    page,
    '2380',
    'When the money earns exactly the return that decides, the two ways end equal',
    async () => {
      const [bar = ''] = await values(bars, /^A year, after the account/);
      await tab.getByLabel('The money invested earns % a year').fill(String(number(bar)));
      await run();
      // The bar is on screen to a hundredth of a percent: a few hundred shekels after 20 years.
      const [, ahead = ''] = await values(ways, /^What investing leaves/);
      expect(Math.abs(number(ahead))).toBeLessThan(400);
    },
  );

  await demoStep(
    page,
    '2381',
    'The graph: what investing leaves by its yearly return, against either way',
    async () => {
      await tab.getByLabel('Investing against').selectOption('Repay and lower');
      const chart = tab.getByRole('img', { name: /^Invest minus repay and lower/ });
      await expect(chart).toBeVisible();
      await expect(tab.getByText('Repay and lower ahead')).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2382',
    'Average rates below the loan’s make a fee; a shorter loan has two ways to count it',
    async () => {
      for (const when of ['on the day', 'at the grant'])
        await tab.getByLabel(`Average rate of new mortgages ${when}`).selectOption('Typed');
      await tab.getByLabel('Average rate on the day % a year').fill('3');
      await tab.getByLabel('Average rate at the grant % a year').fill('5');
      await run();
      const [dearer = 0] = (await values(fee, /^In all/)).map(number);
      const [other = 0] = (await values(fee, /^By the bank’s other way/)).map(number);
      expect(dearer).toBeGreaterThan(other);
      await tab
        .getByLabel('A shorter loan’s fee, by the bank’s choice')
        .selectOption('By the share of the loan repaid');
      await run();
      expect((await values(fee, /^In all/)).map(number)[0]).toBeCloseTo(other, 1);
    },
  );

  await demoStep(
    page,
    '2383',
    'Prime: a fee of ₪60 alone, and drawn worlds of the rate give the return a range',
    async () => {
      await tab.getByLabel('Repaid from').selectOption({ index: 1 });
      await run();
      expect(await values(fee, /^In all/)).toEqual(['₪60.00', '₪60.00']);
      await tab.getByRole('button', { name: /^Draw worlds/ }).click();
      await expect(bars.getByRole('row', { name: /^Drawn worlds/ })).toHaveCount(3, {
        timeout: 60_000,
      });
      const [low = 0] = (await values(bars, /a tenth are below/)).map(number);
      const [high = 0] = (await values(bars, /a tenth are above/)).map(number);
      expect(low).toBeLessThan(high);
    },
  );
});

test('mortgage: the loan and the money of the other screens (MG2)', async ({ page }) => {
  await freshStart(page);
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
  });
  const account = ((await made.json()) as { id: number }).id;
  const rows = [
    { kind: 'deposit', currency: 'USD', amount: 200_000, day: '2024-01-02' },
    { kind: 'buy', currency: 'USD', symbol: 'AAPL', units: 1000, price: 10, day: '2024-01-03' },
  ];
  for (const row of rows) {
    await page.request.post('/api/ledger/transactions', { data: { account_id: account, ...row } });
  }
  await page.request.post('/api/ledger/loans', {
    data: { name: 'Bank loan', day: '2024-01-10', amount: 500_000, months: 240, rate_pct: 5 },
  });
  const tab = page
    .getByRole('region', { name: 'Planner', exact: true })
    .getByRole('tabpanel', { name: 'Mortgage' });

  await demoStep(
    page,
    '2384',
    'Apartment: its button opens Mortgage with its loan, as it was borrowed, and Undo puts back',
    async () => {
      await page.goto('/#/planner/home');
      await page.getByRole('button', { name: 'Repay early, or invest?' }).click();
      await expect(tab.getByLabel('A track’s amount is')).toHaveValue('borrowed');
      await expect(tab.getByLabel('Track 1 amount ₪')).toHaveValue('476000');
      await page.getByRole('button', { name: 'Undo' }).click();
      await expect(tab.getByLabel('Track 1 amount ₪')).toHaveValue('333000');
    },
  );

  await demoStep(
    page,
    '2385',
    'Net worth: a loan’s button opens it with what is left of it today',
    async () => {
      await page.goto('/#/portfolio/worth');
      await page.getByRole('button', { name: 'Repay Bank loan early, or invest?' }).click();
      await expect(tab.getByLabel('A track’s amount is')).toHaveValue('left');
      const left = Number(await tab.getByLabel('Track 1 amount ₪').inputValue());
      expect(left).toBeGreaterThan(400_000);
      expect(left).toBeLessThan(500_000);
      await expect(tab.getByLabel('Track 1 months from its start')).toHaveValue('240');
    },
  );

  await demoStep(
    page,
    '2386',
    'The money of a holding: the units that leave it after the fee and the tax; nothing is sold',
    async () => {
      const ledger = await (await page.request.get('/api/ledger/transactions')).text();
      await tab.getByLabel('All of the track').uncheck();
      await tab.getByLabel('Amount repaid ₪').fill('60000');
      await tab.getByLabel('It comes from').selectOption('A sale of one of my holdings');
      await tab.getByLabel('Holding').selectOption('AAPL, Brokerage');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      const sold = tab.getByRole('table', { name: 'What is sold' });
      await expect(sold).toBeVisible();
      const [stays = 0] = (await values(sold, /^What stays/)).map(number);
      const [owed = 0] = (
        await values(tab.getByRole('table', { name: 'The bank’s fee' }), /^In all/)
      ).map(number);
      expect(stays).toBeGreaterThanOrEqual(60_000 + owed);
      expect(number((await values(sold, /^This year’s tax/))[0] ?? '')).toBeGreaterThan(0);
      expect(await (await page.request.get('/api/ledger/transactions')).text()).toBe(ledger);
    },
  );
});

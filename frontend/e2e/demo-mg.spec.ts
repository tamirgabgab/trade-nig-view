import { expect, test, type Locator } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase MG's demo: a part of a mortgage repaid early or its money invested, the bank's fee, the
 * return that decides, the loan and the money of the other screens (MG2), and the same repayment
 * from every start in history (MG3); and a refinancing: the gain after the fee, the rate that
 * decides, now or later, and every month in history (MG4).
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

test('mortgage: the same repayment from every start in history (MG3)', async ({ page }) => {
  await freshStart(page);
  await page.goto('/#/planner/mortgage');
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  const history = tab.getByRole('region', { name: 'Every start in history' });
  const lengths = history.getByRole('table', { name: 'Every length' });
  // The bars' titles start as the sentences do.
  const said = (text: RegExp) => history.getByRole('paragraph').filter({ hasText: text });

  await demoStep(
    page,
    '2390',
    'Which track to repay first: the return investing needs against each, and with the rate a point down or up',
    async () => {
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      const tracks = tab.getByRole('table', { name: 'Which track to repay first' });
      await expect(tracks).toBeVisible();
      const [, , down = 0, same = 0, up = 0] = (await values(tracks, /^Track 2/)).map(number);
      expect(down).toBeLessThan(same);
      expect(same).toBeLessThan(up);
      const fixed = (await values(tracks, /^Track 1/)).map(number).slice(2);
      expect(new Set(fixed).size).toBe(1);
      await expect(tab.getByText(/hardest to beat: investing needs/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2391',
    'Every start in history: the mix is the Market tab’s, and Change the mix opens it',
    async () => {
      await history.getByRole('button', { name: 'Change the mix' }).click();
      await market.getByLabel('Ticker 1').fill('aapl');
      // The E2E data has no dollar rate before 2015: the prices as they are, since 2001.
      await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
      await planner.getByRole('tab', { name: 'Mortgage' }).click();
      await expect(history.getByText(/^AAPL 100\.00%, with the Market tab’s fees/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2392',
    'Run every start: loans of one length, one from every month, and how many left more by investing',
    async () => {
      await history.getByLabel('A start every').selectOption('3 months');
      await history.getByRole('button', { name: 'Run every start' }).click();
      await expect(said(/^All the starts: .* of the starts are/)).toBeVisible({ timeout: 60_000 });
      await history.getByLabel('Loans of').selectOption('10 years');
      const [starts = 0, separate = 0] = (await values(lengths, /^10 years/)).map(number);
      expect(starts).toBeGreaterThan(20);
      expect(separate).toBeLessThan(3);
      await expect(history.getByText(/hold only about .* separate loans/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2393',
    'The starts split by the Bank of Israel rate on their day: low, in between and high',
    async () => {
      await expect(
        history.getByText(/^Bank of Israel rate up to .* of the starts are/),
      ).toBeVisible();
      await expect(said(/^Rate above .* of the starts are/).first()).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2394',
    'The same in points of yearly return: how often it passed the needed one, and the worst tenth',
    async () => {
      await history.getByLabel('Measured in').selectOption({ index: 1 });
      await expect(
        lengths.getByRole('columnheader', { name: 'Passed the return needed' }),
      ).toBeVisible();
      const row = await values(lengths, /^10 years/);
      expect(row[2]).toMatch(/%$/);
      const [low = 0, middle = 0, high = 0] = row.slice(3).map(number);
      expect(low).toBeLessThanOrEqual(middle);
      expect(middle).toBeLessThanOrEqual(high);
    },
  );

  await demoStep(
    page,
    '2395',
    'Today’s portfolio in place of the mix, with the warning that it was chosen knowing how it did',
    async () => {
      const made = await page.request.post('/api/ledger/accounts', {
        data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
      });
      const account = ((await made.json()) as { id: number }).id;
      for (const row of [
        { kind: 'deposit', currency: 'USD', amount: 200_000, day: '2024-01-02' },
        { kind: 'buy', currency: 'USD', symbol: 'AAPL', units: 1000, price: 10, day: '2024-01-03' },
      ])
        await page.request.post('/api/ledger/transactions', {
          data: { account_id: account, ...row },
        });
      await history.getByLabel('The money goes into').selectOption('Today’s portfolio');
      await history.getByRole('button', { name: 'Run every start' }).click();
      const held = history.getByRole('table', { name: 'The portfolio of the sweep' });
      await expect(held).toBeVisible({ timeout: 60_000 });
      expect((await values(held, /^AAPL/))[0]).toBe('100.00%');
      await expect(history.getByText(/were chosen knowing how they did/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2396',
    'Compare, Run history: every start as a histogram too, by the end value or the yearly return',
    async () => {
      const home = planner.getByRole('tabpanel', { name: 'Apartment' });
      const compare = planner.getByRole('tabpanel', { name: 'Compare' });
      await planner.getByRole('tab', { name: 'Apartment' }).click();
      await home.getByLabel('Value path', { exact: true }).selectOption('historical');
      await home.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
      await planner.getByRole('tab', { name: 'Compare' }).click();
      await compare.getByRole('button', { name: 'Run history' }).click();
      await expect(
        compare.getByRole('heading', { name: 'Distribution over the starts' }),
      ).toBeVisible({ timeout: 60_000 });
      await compare.getByLabel('Measure').selectOption('Yearly return');
      const market = compare.getByRole('paragraph').filter({ hasText: /^Market: / });
      await expect(market).toContainText(/% of the starts are between .*% and .*%/);
    },
  );
});

test('mortgage: refinance it, now or later, and in every month in history (MG4)', async ({
  page,
}) => {
  await freshStart(page);
  await page.goto('/#/planner/mortgage');
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  const whole = tab.getByRole('table', { name: 'The whole loan' });
  const tracks = tab.getByRole('table', { name: 'Track by track' });
  const run = async () => {
    await tab.getByRole('button', { name: 'Run', exact: true }).click();
    await expect(tab.getByText('The inputs changed since this run.')).toHaveCount(0);
    await expect(whole).toBeVisible();
  };

  await demoStep(
    page,
    '2400',
    'Planner, Mortgage, Refinance: each track opens on today’s average rate, and Run shows the loan before and after',
    async () => {
      await tab.getByRole('radio', { name: 'Refinance' }).click();
      await expect(tab.getByLabel('Track 1 new rate', { exact: true })).toHaveValue('average');
      await run();
      await expect(whole.getByRole('columnheader')).toHaveText(['', 'As it is', 'Refinanced']);
      await expect(tracks.getByRole('row')).toHaveCount(4);
    },
  );

  await demoStep(
    page,
    '2401',
    'A lower rate from the bank gains after its fee, and the parts of the gain add up',
    async () => {
      await tab.getByLabel('Refinance Track 2: prime').uncheck();
      await tab.getByLabel('Track 1 new rate', { exact: true }).selectOption('Typed');
      await tab.getByLabel('Track 1 new rate %').fill('4.2');
      await run();
      const gains = tab.getByRole('table', { name: 'Where the gain comes from' });
      const parts = await Promise.all(
        [/^The old payments/, /^The new loan/, /^The bank/, /^Other costs/, /^Gained/].map(
          async (row) => (await values(gains, row)).map(number),
        ),
      );
      const all = parts.pop() ?? [];
      expect(all[0]).toBeGreaterThan(0);
      for (const [i, gained] of all.entries())
        expect(parts.reduce((sum, row) => sum + (row[i] ?? 0), 0)).toBeCloseTo(gained, 1);
    },
  );

  await demoStep(
    page,
    '2402',
    'At the rate of "Pays below" nothing is gained and nothing is lost',
    async () => {
      const [, , decides = ''] = await values(tracks, /^Track 1/);
      await tab.getByLabel('Track 1 new rate %').fill(String(number(decides)));
      await run();
      // The rate on the screen has 2 decimals.
      expect(Math.abs(number((await values(tracks, /^Track 1/)).at(-1) ?? ''))).toBeLessThan(200);
      await tab.getByLabel('Track 1 new rate %').fill('4.2');
    },
  );

  await demoStep(
    page,
    '2403',
    'When new mortgages are cheaper than yours, leaving has a fee; added to the new loan, only the other costs are paid on the day',
    async () => {
      await tab.locator('summary').filter({ hasText: 'The fee’s average rates' }).first().click();
      await tab
        .getByLabel('Track 1: Average rate of new mortgages on the day')
        .selectOption('Typed');
      await tab.getByLabel('Track 1: Average rate on the day % a year').fill('4');
      await tab.getByLabel('Other costs ₪').fill('3000');
      await run();
      const paid = async () => number((await values(whole, /^Paid on the day/))[1] ?? '');
      expect(await paid()).toBeGreaterThan(3000);
      await tab.getByLabel('The fee is paid').selectOption('Added to the new loan');
      await run();
      expect(await paid()).toBe(3000);
    },
  );

  await demoStep(
    page,
    '2404',
    'Now, or later: the days the law makes the fee lower, and how much the offers may rise until then',
    async () => {
      const later = tab.getByRole('table', { name: 'Now, or later' });
      const rows = later.getByRole('row');
      expect(await rows.count()).toBeGreaterThan(2);
      // Five years after the grant of a loan four years old.
      await expect(rows.last().getByRole('cell').nth(1)).toHaveText('30.00%');
      await expect(rows.last().getByRole('cell').last()).toHaveText(/points$/);
    },
  );

  await demoStep(
    page,
    '2405',
    'Run every month: the same track taken in each month in history and refinanced later, as a histogram',
    async () => {
      const history = tab.getByRole('region', { name: 'Every month in history' });
      await history.getByRole('button', { name: 'Run every month' }).click();
      const years = history.getByRole('table', { name: 'By the years until it' });
      await expect(years).toBeVisible({ timeout: 60_000 });
      const loans = async (row: RegExp) => number((await values(years, row))[0] ?? '');
      expect(await loans(/^2 years/)).toBeGreaterThan(await loans(/^8 years/));
      await history.getByLabel('Refinanced after').selectOption('2 years');
      const all = history.getByRole('paragraph').filter({ hasText: /^All the starts: / });
      const share = (await values(years, /^2 years/))[2] ?? '';
      await expect(all).toContainText(share);
    },
  );
});

test('mortgage: explained, and from every typed fee to the law’s (MG5)', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });

  await demoStep(
    page,
    '2408',
    'Beside the Apartment’s typed early-repayment fee, a line opens the Mortgage tab; each of its modes has a page with an example of three payments and an exercise',
    async () => {
      await planner.getByRole('tab', { name: 'Apartment' }).click();
      await planner
        .getByRole('tabpanel', { name: 'Apartment' })
        .getByRole('button', { name: 'Mortgage tab' })
        .click();
      const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
      for (const [mode, title] of [
        ['Repay or invest', 'Repay a mortgage early, or invest'],
        ['Refinance', 'Refinancing a mortgage'],
      ] as const) {
        await tab.getByRole('radio', { name: mode }).click();
        await tab.getByRole('link', { name: title }).click();
        const drawer = page.getByRole('complementary', { name: title });
        await expect(drawer.getByRole('heading', { name: 'Worked example' })).toBeVisible();
        await expect(drawer.getByRole('heading', { name: 'Answers', exact: true })).toBeVisible();
      }
    },
  );
});

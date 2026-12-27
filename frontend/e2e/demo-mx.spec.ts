import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase MX's demo (MX3a, MX3b): the best route in hindsight, from the amounts to every purchase and
 * sale, and what it looks like over time.
 * `scripts/demo-videos MX` records it.
 */

test.afterEach(saveDemo);

test('hindsight: what the best decisions would have left (MX3a)', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Hindsight' }).click();
  const tab = planner.getByRole('tabpanel', { name: 'Hindsight' });
  const numbers = tab.getByRole('table', { name: 'The final numbers' });
  const done = tab.getByRole('table', { name: 'What was done, by date' });
  /** The best route's cell of a row of the final numbers. */
  const final = (label: RegExp) =>
    numbers.getByRole('row', { name: label }).getByRole('cell').nth(1);
  const amount = async (label: RegExp) =>
    Number((await final(label).innerText()).replace(/[₪,]/g, ''));
  const run = async () => {
    await tab.getByRole('button', { name: 'Run', exact: true }).click();
    await expect(tab.getByRole('button', { name: 'Run', exact: true })).toBeEnabled({
      timeout: 60_000,
    });
  };

  await demoStep(
    page,
    '2253',
    'Planner, Hindsight: one sum at the start and three stocks are enough to run',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await run();
      await expect(tab.getByText(/^Exact: no other plan under these limits/)).toBeVisible();
      await expect(final(/^Final sum, net/)).toHaveText(/^₪/);
    },
  );
  const once = await amount(/^Final sum, net/);

  await demoStep(
    page,
    '2254',
    'With one sum at the start, the best route is never below the equal split beside it',
    async () => {
      const row = numbers.getByRole('row', { name: /^Final sum, net/ }).getByRole('cell');
      const [, best = 0, even = 0] = (await row.allInnerTexts()).map((t) =>
        Number(t.replace(/[₪,]/g, '')),
      );
      expect(best).toBeGreaterThanOrEqual(even);
    },
  );

  await demoStep(
    page,
    '2255',
    'What was done, by date: the last row leaves the final sum',
    async () => {
      await done.scrollIntoViewIfNeeded();
      const last = done.getByRole('row').last().getByRole('cell').nth(11);
      await expect(last).toHaveText(await final(/^Final sum, net/).innerText());
      await tab.getByLabel('Show', { exact: true }).selectOption('Sales');
      await expect(done.getByRole('row', { name: /Sell/ }).first()).toBeVisible();
      await expect(done.getByRole('row', { name: /Buy/ })).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2256',
    'Deciding every half year leaves more than once a year: the strongest input',
    async () => {
      await tab.getByLabel('Buy', { exact: true }).selectOption('Every half year');
      await tab.getByLabel('Switch', { exact: true }).selectOption('Every half year');
      await run();
      expect(await amount(/^Final sum, net/)).toBeGreaterThanOrEqual(once);
    },
  );

  await demoStep(
    page,
    '2257',
    'Cash earns nothing at first; with 2% a year typed, what it earned is on the way',
    async () => {
      await expect(tab.locator('summary').filter({ hasText: 'earns nothing' })).toBeVisible();
      await tab.locator('summary').filter({ hasText: 'earns nothing' }).click();
      await tab.getByLabel('Money that waits earns').selectOption('A yearly rate');
      await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
      await run();
      await expect(tab.getByText('What cash earned').first()).toBeVisible();
    },
  );
});

test('hindsight: the money over time, and between deposits (MX3b)', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  const svg = page.getByRole('img', { name: /^My money over time/ });
  const chart = tab.locator('figure').filter({ has: svg });
  const done = tab.getByRole('table', { name: 'What was done, by date' });

  await demoStep(
    page,
    '2262',
    'The money over time, net: the area has the colour of what was held, and cash is hatched',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByRole('button', { name: 'Add deposit' }).click();
      await tab.getByLabel('Deposit date 2', { exact: true }).fill('01/06/2023');
      await tab.getByLabel('Deposit amount 2').fill('30000');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(svg).toBeVisible({ timeout: 60_000 });
      await svg.scrollIntoViewIfNeeded();
      const held = await tab.getByRole('table', { name: 'What each stock made' }).innerText();
      for (const name of ['AAPL', 'MSFT', 'NVDA'].filter((n) => held.includes(n)))
        await expect(chart.locator(`[data-series="${name}"]`).first()).toBeAttached();
    },
  );

  await demoStep(
    page,
    '2263',
    'Linear or log: on a log scale a strip under the graph shows the share of every holding',
    async () => {
      await chart.getByLabel('Scale').selectOption('Log');
      await expect(chart.getByText(/the strip under it shows every share/)).toBeVisible();
      await chart.getByLabel('Scale').selectOption('Linear');
      await expect(chart.getByText(/the strip under it shows every share/)).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2264',
    'An equal split and the S&P 500 come over the graph when they are asked for',
    async () => {
      await expect(chart.getByLabel('Equal split')).not.toBeChecked();
      await chart.getByLabel('Equal split').check();
      await chart.getByLabel('S&P 500').check();
      await expect(chart.locator('figcaption')).toContainText(/Equal split ₪.* · S&P 500 ₪/);
    },
  );

  await demoStep(
    page,
    '2265',
    'A click on a dot of the graph finds its trade in the table',
    async () => {
      await chart.locator('[data-mark="trade"]').nth(1).click();
      await expect(done.locator('tr[aria-current]').first()).toBeInViewport();
    },
  );

  await demoStep(
    page,
    '2266',
    'The net profit between one deposit and the next: the rows add up to the whole',
    async () => {
      const between = tab.getByRole('table', { name: 'Net profit between deposits' });
      await between.scrollIntoViewIfNeeded();
      await expect(tab.getByLabel('By', { exact: true })).toHaveValue('deposits');
      await expect(between.getByRole('row')).toHaveCount(3);
      const amount = (text: string) => Number(text.replace(/[+₪,]/g, '').replace('−', '-'));
      const parts = await between.getByRole('row').locator('td:nth-child(7)').allInnerTexts();
      const profit = await tab
        .getByRole('table', { name: 'The final numbers' })
        .getByRole('row', { name: /^Net profit/ })
        .getByRole('cell')
        .nth(1)
        .innerText();
      expect(parts.map(amount).reduce((a, b) => a + b, 0)).toBeCloseTo(amount(profit), 1);
    },
  );
});

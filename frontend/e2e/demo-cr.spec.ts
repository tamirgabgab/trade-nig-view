import { expect, test, type Locator } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase CR's demo (CR1, CR2): an apartment against the market at constant rates, in Compare.
 * `scripts/demo-videos CR` records it.
 */

test.afterEach(saveDemo);

/** The amount or the rate a text starts with: `−₪120,000.00 each` is -120000. */
const amount = (text: string | null) =>
  Number.parseFloat((text ?? '').replace('−', '-').replace(/[₪,%+]/g, '')) || 0;
const card = (within: Locator, label: string | RegExp) =>
  within
    .locator('dl > div')
    .filter({ has: within.page().locator('dt').getByText(label) })
    .locator('dd')
    .first();

test('an apartment against the market at constant rates (CR1, CR2)', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();

  const difference = card(compare, /minus .+, at these rates$/);
  const slider = compare.getByLabel('Market return', { exact: true });
  const reset = compare.getByRole('button', { name: 'Reset to the plan' });
  const parts = compare.getByRole('img', { name: /^What adds up to .+, at constant rates$/ });
  let start = 0;

  await demoStep(
    page,
    '2232',
    'Compare, At constant rates: it starts from the plan, and its parts add up to the difference',
    async () => {
      await expect(difference).toHaveText(/₪/, { timeout: 60_000 });
      await compare.getByRole('heading', { name: 'At constant rates' }).evaluate((element) => {
        element.scrollIntoView({ block: 'start' });
      });
      start = amount(await difference.textContent());
      await expect(reset).toBeDisabled();
      // The amounts written after the rows' names, the difference's own last.
      const texts = await parts.locator('text').allTextContents();
      const written = texts.slice(texts.findLastIndex((t) => !/₪/.test(t)) + 1).map(amount);
      expect(written.length).toBeGreaterThan(5);
      expect(written.at(-1)).toBe(start);
      const sum = written.slice(0, -1).reduce((total, value) => total + value, 0);
      expect(Math.abs(sum - start)).toBeLessThan(1);
    },
  );

  await demoStep(
    page,
    '2233',
    'A slider moves this section only; Reset to the plan puts it back',
    async () => {
      await slider.fill('0.02');
      await expect(compare.getByLabel('Case')).toHaveValue('moved');
      await expect.poll(async () => amount(await difference.textContent())).not.toBe(start);
      await reset.click();
      await expect.poll(async () => amount(await difference.textContent())).toBe(start);
      await expect(reset).toBeDisabled();
    },
  );

  await demoStep(
    page,
    '2234',
    'The market return that makes them equal: move there, and the difference is zero',
    async () => {
      const equal = card(compare, 'Market return that makes them equal');
      await expect(equal).toHaveText(/^−?\d+\.\d\d%$/);
      const rate = amount(await equal.textContent()) / 100;
      // The slider's step is a tenth of a point, so it lands beside the solution.
      const near = Math.round(rate * 1000) / 1000;
      const lower = near > rate ? near - 0.001 : near;
      const ahead: boolean[] = [];
      for (const at of [lower, lower + 0.001]) {
        await slider.fill(String(Math.round(at * 1000) / 1000));
        const before = await difference.textContent();
        await expect(difference).not.toHaveText(before ?? '');
        ahead.push(amount(await difference.textContent()) > 0);
      }
      expect(ahead).toEqual([true, false]);
      await expect(compare.getByText(/^By market return: .+ ahead from/)).toBeVisible();
      await reset.click();
    },
  );

  await demoStep(
    page,
    '2235',
    'Difference against another input: the holding time, in whole months',
    async () => {
      await compare.getByLabel('Difference against').selectOption('months');
      await expect(
        compare.getByRole('img', { name: /by holding time, at constant rates$/ }),
      ).toBeVisible();
      await expect(compare.getByText(/^By holding time: .+ ahead from/)).toBeVisible();
      await compare.getByLabel('Difference against').selectOption('market');
    },
  );

  await demoStep(
    page,
    '2236',
    'Case: no loan, no taxes, no inflation and others; a slider makes it Moved by hand',
    async () => {
      const select = compare.getByLabel('Case');
      await expect(select.getByRole('option')).toHaveCount(6);
      await expect(parts).toContainText('Mortgage payments');
      await select.selectOption('cash');
      await expect(parts).not.toContainText('Mortgage payments');
      await select.selectOption('free');
      await expect(parts).not.toContainText('Capital gains tax');
      await reset.click();
      await expect(select).toHaveValue('plan');
    },
  );

  await demoStep(
    page,
    '2237',
    'Refinance the loan on the way, and the surtax in the year of the sale',
    async () => {
      const fold = (name: RegExp) =>
        compare.locator('summary').filter({ hasText: name }).filter({ visible: true });
      await fold(/^Refinancing$/).click();
      await compare.getByLabel('Refinance the loan on the way').check();
      await expect(card(compare, 'The refinancing alone')).toHaveText(/^[+−]₪/);
      await compare.getByLabel('New loan rate').fill('0');
      await fold(/^Taxes$/).click();
      await compare.getByLabel('Surtax in the year of the sale').check();
      await compare.getByLabel('Other income that year').fill('1000000');
      await expect(parts).toContainText('Surtax');
      await expect(compare.getByText(/without the refinancing and the surtax/)).toBeVisible();
      await reset.click();
      await expect(parts).not.toContainText('Surtax');
    },
  );
});

test('the loan to value along the apartment’s plan (CR2)', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const apartment = planner.getByRole('tabpanel', { name: 'Apartment' });

  await demoStep(
    page,
    '2239',
    'Apartment, Loan to value: what is still owed out of the apartment’s value, by month',
    async () => {
      await apartment.getByRole('button', { name: 'Run', exact: true }).click();
      const chart = apartment.getByRole('img', { name: /^Loan to value/ });
      await expect(chart).toBeVisible({ timeout: 60_000 });
      await chart.scrollIntoViewIfNeeded();
      await expect(chart).toContainText('%');
    },
  );
});

test('what reaches a goal, and what a withdrawal needs (CR3, CR4)', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const tab = async (name: string) => {
    await planner.getByRole('tab', { name }).click();
    return planner.getByRole('tabpanel', { name });
  };
  const run = (panel: Locator, name = 'Run') =>
    panel.getByRole('button', { name, exact: true }).click();
  const type = async (field: Locator, value: number) => {
    await field.fill(value.toFixed(2));
    await field.press('Tab');
  };
  const market = await tab('Market');
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();

  await demoStep(
    page,
    '2243',
    'Market, Reaching a goal: the deposits, the return and the first day that reach a net amount',
    async () => {
      await run(market);
      const net = card(market, 'Net value, real');
      await expect(net).toHaveText(/₪/, { timeout: 60_000 });
      const goal = Math.round(1.5 * amount(await net.textContent()));
      const field = market.getByLabel('Goal ₪ net, real');
      await field.scrollIntoViewIfNeeded();
      await type(field, goal);
      await market.getByRole('button', { name: 'Find what reaches it' }).click();
      const monthly = card(market, 'Recurring deposits');
      await expect(monthly).toHaveText(/each/, { timeout: 60_000 });
      await expect(card(market, 'One-off deposit')).toHaveText(/₪/);
      await expect(card(market, 'Constant yearly return')).toHaveText(/%/);
      await expect(card(market, 'First day reached')).toHaveText('Not by the end');
      // Typed into the plan, the amount found ends at the goal, and the goal is reached at the end.
      await type(market.getByLabel('Recurring amount 1'), amount(await monthly.textContent()));
      await run(market);
      await expect
        .poll(async () => Math.abs(amount(await net.textContent()) - goal), { timeout: 60_000 })
        .toBeLessThan(5);
      await expect(card(market, 'First day reached')).toHaveText(/\d{2}\/\d{2}\/\d{4}/);
    },
  );

  await demoStep(
    page,
    '2244',
    'Compare, Breakeven values: the apartment’s price and the equity at which the two end equal',
    async () => {
      const compare = await tab('Compare');
      await run(compare, 'Compare');
      const heading = compare.getByRole('heading', { name: 'Breakeven values' });
      await expect(heading).toBeVisible({ timeout: 60_000 });
      await heading.scrollIntoViewIfNeeded();
      const price = card(compare, 'Apartment price');
      await expect(price).toHaveText(/₪/);
      await expect(
        compare.getByText(/A loan of .+ of the price|With no loan/).first(),
      ).toBeVisible();
      const equal = amount(await price.textContent());
      const apartment = await tab('Apartment');
      await type(apartment.getByLabel('Price ₪', { exact: true }), equal);
      const equity = apartment.getByLabel('Equity ₪', { exact: true });
      await type(equity, Math.min(equal, amount(await equity.inputValue())));
      await tab('Compare');
      await run(compare, 'Compare');
      // The price found is where the two are equal: asked again it is the price itself.
      await expect
        .poll(
          async () => Math.abs(amount(await card(compare, /^[^,]+ minus [^,]+$/).textContent())),
          { timeout: 60_000 },
        )
        .toBeLessThan(5);
      expect(Math.abs(amount(await price.textContent()) - equal)).toBeLessThan(1);
    },
  );

  const withdraw = await tab('Withdraw');
  const tax = card(withdraw, 'Tax paid');
  await demoStep(
    page,
    '2245',
    'Withdraw, Return needed: the lowest constant return with which the withdrawals last',
    async () => {
      await withdraw.getByLabel('The account grows by').selectOption('assumed');
      await withdraw.getByLabel('Amount ₪ a month, net').fill('12000');
      await run(withdraw);
      const needed = card(withdraw, 'Return needed');
      await expect(needed).toHaveText(/%/, { timeout: 60_000 });
      const rate = amount(await needed.textContent());
      await type(withdraw.getByLabel('Yearly return %'), rate + 0.01);
      await run(withdraw);
      await expect(card(withdraw, 'Lasts')).toHaveText(/^All/, { timeout: 60_000 });
      await type(withdraw.getByLabel('Yearly return %'), rate - 0.01);
      await run(withdraw);
      await expect(card(withdraw, 'The money ends')).toBeVisible({ timeout: 60_000 });
    },
  );

  await demoStep(
    page,
    '2246',
    'Withdraw by the law: the day the capital was bought links its cost, and lowers the tax',
    async () => {
      await tab('Market');
      await market.getByLabel('Taxed on').selectOption('law');
      await tab('Withdraw');
      await run(withdraw);
      await expect(withdraw.getByText(/one purchase at its average cost/)).toBeAttached();
      const before = amount(await tax.textContent());
      await withdraw.getByLabel('Capital bought on', { exact: true }).fill('15/01/2003');
      await run(withdraw);
      await expect
        .poll(async () => amount(await tax.textContent()), { timeout: 60_000 })
        .toBeLessThan(before);
      await expect(withdraw.getByText(/its index moved, the CPI by/)).toBeAttached();
    },
  );
});

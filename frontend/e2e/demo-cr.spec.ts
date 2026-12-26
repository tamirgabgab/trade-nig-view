import { expect, test, type Locator } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase CR's demo (CR1, CR2): an apartment against the market at constant rates, in Compare.
 * `scripts/demo-videos CR` records it.
 */

test.afterEach(saveDemo);

/** The amount or the rate a text starts with: `−₪120,000.00` is -120000. */
const amount = (text: string | null) =>
  Number((text ?? '').replace('−', '-').replace(/[₪,%+]/g, '')) || 0;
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

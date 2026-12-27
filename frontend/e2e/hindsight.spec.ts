import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('hindsight: amounts in, the best route out, row by row (MX3a)', async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  const run = tab.getByRole('button', { name: 'Run', exact: true });
  // Empty at first: nothing to choose from, so nothing to run.
  await expect(run).toBeDisabled();
  await expect(tab.getByText('Add a stock to run.')).toBeVisible();

  await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
  await tab.getByLabel('Deposit amount 1').fill('50000');
  await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
  await tab.getByLabel('Repeated from 1', { exact: true }).fill('01/06/2021');
  await tab.getByLabel('Tickers to add').fill('aapl msft, teva.ta');
  await tab.getByLabel('Tickers to add').press('Enter');
  const chosen = tab.getByRole('list', { name: 'The stocks to choose from' });
  await expect(chosen.getByRole('listitem')).toHaveCount(3);
  await run.click();

  await expect(tab.getByText(/^Exact: no other plan under these limits/)).toBeVisible({
    timeout: 60_000,
  });
  await expect(tab.getByText(/^From 01\/03\/2021 to .* the best route leaves ₪/)).toBeVisible();
  // The final sum is one number: on the way's last row, in the table and on the statement.
  const numbers = tab.getByRole('table', { name: 'The final numbers' });
  const final = await numbers
    .getByRole('row', { name: /^Final sum, net/ })
    .getByRole('cell')
    .nth(1)
    .innerText();
  expect(final).toMatch(/^₪[\d,]+\.\d\d$/);
  const done = tab.getByRole('table', { name: 'What was done, by date' });
  const last = done.getByRole('row').last();
  await expect(last.getByRole('cell').nth(11)).toHaveText(final);
  // A row a year, which opens to its rows.
  await done.getByRole('button', { name: '2022' }).click();
  await expect(done.getByRole('row', { name: /Sell MSFT/ }).first()).toBeVisible();
  await tab.getByLabel('Show', { exact: true }).selectOption('Sales');
  await expect(done.getByRole('row', { name: /Deposit/ })).toHaveCount(0);

  // An input changed: the results stay, marked, and say so.
  await tab.getByText('Cash', { exact: true }).first().click();
  await tab.getByLabel('Money that waits earns').selectOption('A yearly rate');
  await expect(tab.getByText('The inputs changed since this run.')).toBeVisible();
  await tab.getByRole('button', { name: 'Run again' }).click();
  await expect(tab.getByText('The inputs changed since this run.')).toBeHidden({ timeout: 60_000 });
  await expect(tab.getByText('What cash earned')).toBeVisible();

  // The form is there after the app is opened again.
  await page.reload();
  await expect(chosen.getByRole('listitem')).toHaveCount(3);
  await expect(tab.getByLabel('Deposit amount 1')).toHaveValue('50000');
});

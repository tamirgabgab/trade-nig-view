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

test('hindsight: the limits, one at a time, and what goes with what (MX4)', async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
  await tab.getByLabel('Deposit amount 1').fill('50000');
  await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
  await tab.getByLabel('Tickers to add').press('Enter');
  await tab.getByLabel('Buy', { exact: true }).selectOption('Every half year');
  await tab.getByLabel('Switch', { exact: true }).selectOption('Every half year');
  const run = tab.getByRole('button', { name: 'Run', exact: true });
  const numbers = tab.getByRole('table', { name: 'The final numbers' });
  /** The final sums, the run's own first. */
  const sums = async () => {
    await run.click();
    await expect(tab.getByText('The inputs changed since this run.')).toBeHidden({ timeout: 60_000 }); // prettier-ignore
    await expect(run).toBeEnabled();
    const cells = numbers.getByRole('row', { name: /^Final sum, net/ }).getByRole('cell');
    return (await cells.allInnerTexts()).slice(1).map((t) => Number(t.replace(/[₪,]/g, '')));
  };
  const [most = 0] = await sums();
  await expect(numbers.getByRole('columnheader', { name: 'No limit' })).toHaveCount(0);

  const limits = tab.locator('details').filter({ has: page.getByLabel('How the money is split') });
  await tab.locator('summary').filter({ hasText: 'Limits' }).click();
  await limits.getByLabel('How the money is split').selectOption('Each stock within a range');
  // Refused together: disabled, with the reason and what to change.
  await expect(limits.getByLabel('Limit the switches')).toBeDisabled();
  await expect(limits.getByText(/A switch moves the whole account.* To change this/)).toBeVisible();
  const [ranged = 0, free = 0] = await sums();
  expect(free).toBeCloseTo(most, 1);
  expect(ranged).toBeLessThan(most);
  await expect(limits.locator('summary').first()).toContainText('each stock 0.00% to 40.00%');

  // Weights of the user's own: what is left of 100% waits in cash.
  await limits.getByLabel('How the money is split').selectOption('My own weights');
  await expect(run).toBeDisabled();
  await limits.getByLabel('AAPL weight %').fill('50');
  await limits.getByLabel('NVDA weight %').fill('30');
  await expect(limits.getByText(/^80\.00% in stocks, 20\.00% stays in cash/)).toBeVisible();
  await limits.getByLabel('The weights are kept').selectOption('On every switch day, by selling and buying'); // prettier-ignore
  const [given = 0] = await sums();
  await expect(tab.getByText('Your own weights: nothing was searched.')).toBeVisible();
  await expect(tab.getByRole('list', { name: 'The weights' }).getByRole('listitem')).toHaveText([
    'AAPL 50.00%',
    'NVDA 30.00%',
    'Cash 20.00%',
  ]);
  // The best ones leave no less.
  await limits.getByLabel('How the money is split').selectOption('The best fixed weights');
  await limits.getByLabel('Each stock at most %').fill('50');
  const [found = 0] = await sums();
  await expect(tab.getByText(/^The best mix found/)).toBeVisible();
  expect(found).toBeGreaterThanOrEqual(given);

  // Few switches, and then the best days.
  await limits.getByLabel('How the money is split').selectOption('All of it in the best stock');
  await limits.getByLabel('Limit the switches').check();
  await limits.getByLabel('Switches at most, each of the whole account').fill('1');
  await sums();
  await tab.getByLabel('Show', { exact: true }).selectOption('Sales');
  const sales = tab.getByRole('table', { name: 'What was done, by date' });
  expect(await sales.getByRole('row', { name: /Sell/ }).count()).toBeLessThanOrEqual(2);
  await limits.getByLabel('Limit the switches').uncheck();
  await tab.getByLabel('Decide', { exact: true }).selectOption('On the best days, some months apart'); // prettier-ignore
  const [best = 0, calendar = 0] = await sums();
  expect(best).toBeGreaterThanOrEqual(calendar);
  await expect(numbers.getByRole('columnheader', { name: 'Every 12 months' })).toBeVisible();
});

test('hindsight: the money over time, painted by what was held (MX3b)', async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
  await tab.getByLabel('Deposit amount 1').fill('50000');
  await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
  await tab.getByLabel('Tickers to add').press('Enter');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  const svg = page.getByRole('img', { name: /^My money over time/ });
  await expect(svg).toBeVisible({ timeout: 60_000 });
  const chart = tab.locator('figure').filter({ has: svg });
  const final = await tab
    .getByRole('table', { name: 'The final numbers' })
    .getByRole('row', { name: /^Final sum, net/ })
    .getByRole('cell')
    .nth(1)
    .innerText();
  await expect(chart.locator('figcaption')).toContainText(`Net ${final}`);

  /** The paint of a name's area, as the browser drew it, and of its swatch in the table. */
  const area = () =>
    chart
      .locator('[data-series="NVDA"]')
      .first()
      .evaluate((path) => getComputedStyle(path).fill);
  const swatch = () =>
    tab
      .getByRole('table', { name: 'What each stock made' })
      .getByRole('row', { name: /^NVDA/ })
      .locator('i')
      .evaluate((i) => getComputedStyle(i).color);
  expect(await swatch()).toBe(await area());
  await chart.getByLabel('Colour of NVDA').fill('#ff8800');
  await expect.poll(area).toBe('rgb(255, 136, 0)');
  expect(await swatch()).toBe('rgb(255, 136, 0)');

  // On a log scale: one colour under the line, and the shares in the strip.
  await chart.getByLabel('Scale').selectOption('Log');
  await expect(chart.getByText(/The area has the colour of the largest holding/)).toBeVisible();
  await expect(chart.locator('[data-series="S&P 500"]')).toHaveCount(0);
  await chart.getByLabel('S&P 500').check();
  await expect(chart.locator('path[data-series="S&P 500"]').first()).toBeVisible();

  // A trade's mark finds its rows, in a table that showed deposits alone; and a date, its day.
  await tab.getByLabel('Show', { exact: true }).selectOption('Deposits');
  await svg.scrollIntoViewIfNeeded();
  await chart.locator('[data-mark="trade"]').nth(1).click();
  const marked = tab
    .getByRole('table', { name: 'What was done, by date' })
    .locator('tr[aria-current]');
  await expect(marked.first()).toBeInViewport();
  await expect(marked.filter({ hasText: /Sell|Buy/ }).first()).toBeVisible();
  const day = await marked.first().getByRole('button').innerText();
  await marked.first().getByRole('button').click();
  await expect(svg).toBeInViewport();
  await page.mouse.move(0, 0);
  await expect(chart.locator('figcaption')).toContainText(day);

  // A drag zooms, and the picture is a file with the colours in it.
  const box = await svg.boundingBox();
  if (box === null) throw new Error('no graph');
  await page.mouse.move(box.x + 250, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + 420, box.y + 60, { steps: 4 });
  await page.mouse.up();
  await chart.getByRole('button', { name: 'Reset zoom: My money over time' }).click();
  const [file] = await Promise.all([
    page.waitForEvent('download'),
    chart.getByRole('button', { name: 'Download PNG: My money over time' }).click(),
  ]);
  expect(file.suggestedFilename()).toMatch(/^My_money_over_time_/);

  // One deposit: the net profit opens by year, and its parts add up to the whole.
  const between = tab.getByRole('table', { name: 'Net profit between deposits' });
  await expect(tab.getByLabel('By', { exact: true })).toHaveValue('year');
  const amount = (text: string) => Number(text.replace(/[+₪,]/g, '').replace('−', '-'));
  const parts = await between.getByRole('row').locator('td:nth-child(7)').allInnerTexts();
  const profit = await tab
    .getByRole('table', { name: 'The final numbers' })
    .getByRole('row', { name: /^Net profit/ })
    .getByRole('cell')
    .nth(1)
    .innerText();
  expect(parts.length).toBeGreaterThan(4);
  expect(Math.abs(parts.map(amount).reduce((a, b) => a + b, 0) - amount(profit))).toBeLessThan(0.1);

  // The colour is there after the app is opened again.
  await page.reload();
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(chart.getByLabel('Colour of NVDA')).toHaveValue('#ff8800', { timeout: 60_000 });
  await chart.getByRole('button', { name: 'Reset colours' }).click();
  await expect(chart.getByRole('button', { name: 'Reset colours' })).toBeHidden();
});

import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase MX's demo (MX3a, MX3b, MX4): the best route in hindsight, from the amounts to every purchase and
 * sale, what it looks like over time, and what the limits and the weights of the portfolio do.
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

test('hindsight: the limits, and the weights of the portfolio (MX4)', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  const numbers = tab.getByRole('table', { name: 'The final numbers' });
  const run = async () => {
    await tab.getByRole('button', { name: 'Run', exact: true }).click();
    await expect(tab.getByRole('button', { name: 'Run', exact: true })).toBeEnabled({
      timeout: 60_000,
    });
  };
  /** The final sums: the run's own, and then the one beside it. */
  const sums = async () => {
    const row = numbers.getByRole('row', { name: /^Final sum, net/ }).getByRole('cell');
    return (await row.allInnerTexts()).slice(1).map((t) => Number(t.replace(/[₪,]/g, '')));
  };
  const limits = tab.locator('details').filter({ has: page.getByLabel('How the money is split') });
  const split = limits.getByLabel('How the money is split');

  await demoStep(
    page,
    '2271',
    'Limits: no stock above 40% of a purchase, and beside it the same plan with no limit',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByLabel('Buy', { exact: true }).selectOption('Every half year');
      await tab.getByLabel('Switch', { exact: true }).selectOption('Every half year');
      await tab.locator('summary').filter({ hasText: 'Limits' }).click();
      await split.selectOption('Each stock within a range');
      await run();
      await expect(numbers.getByRole('columnheader', { name: 'No limit' })).toBeVisible();
      const [ranged = 0, free = 0] = await sums();
      expect(ranged).toBeLessThanOrEqual(free);
    },
  );

  await demoStep(
    page,
    '2272',
    'A limit that does not go with another is disabled, and says why and what to change',
    async () => {
      await expect(limits.getByLabel('Limit the switches')).toBeDisabled();
      await expect(limits.getByText(/A switch moves the whole account/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2273',
    'My own weights: 50% AAPL, 30% NVDA and the rest in cash, brought back every half year',
    async () => {
      await split.selectOption('My own weights');
      await limits.getByLabel('AAPL weight %').fill('50');
      await limits.getByLabel('NVDA weight %').fill('30');
      await limits
        .getByLabel('The weights are kept')
        .selectOption('On every switch day, by selling and buying');
      await run();
      await expect(tab.getByRole('list', { name: 'The weights' })).toContainText('Cash 20.00%');
    },
  );
  const [given = 0] = await sums();

  await demoStep(page, '2274', 'The best fixed weights, found: no less than mine', async () => {
    await split.selectOption('The best fixed weights');
    await limits.getByLabel('Each stock at most %').fill('50');
    await run();
    await expect(tab.getByText(/^The best mix found/)).toBeVisible();
    const [found = 0] = await sums();
    expect(found).toBeGreaterThanOrEqual(given);
  });

  await demoStep(
    page,
    '2275',
    'At most one switch of the whole account in all these years',
    async () => {
      await split.selectOption('All of it in the best stock');
      await limits.getByLabel('Limit the switches').check();
      await limits.getByLabel('Switches at most, each of the whole account').fill('1');
      await run();
      await expect(
        numbers
          .getByRole('row', { name: /^Sales/ })
          .getByRole('cell')
          .nth(1),
      ).toHaveText(/^[0-2]$/);
    },
  );

  await demoStep(
    page,
    '2276',
    'Not in January but on the best days, a year apart: no less than the calendar',
    async () => {
      await limits.getByLabel('Limit the switches').uncheck();
      await tab
        .getByLabel('Decide', { exact: true })
        .selectOption('On the best days, some months apart');
      await run();
      const [best = 0, calendar = 0] = await sums();
      expect(best).toBeGreaterThanOrEqual(calendar);
    },
  );
});

test('hindsight: what knowing the future was worth, and what each input costs (MX5)', async ({
  page,
}) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  /** Each row's amount in one column of a table, by the row's name. */
  const amounts = async (label: string, column: number) => {
    const rows = await tab.getByRole('table', { name: label }).locator('tbody tr').all();
    const read = rows.map(async (row): Promise<[string, number]> => {
      const cells = await row.getByRole('cell').allInnerTexts();
      return [
        cells[0] ?? '',
        Number((cells[column] ?? '').replace(/[₪,+]/g, '').replace('−', '-')),
      ];
    });
    return new Map(await Promise.all(read));
  };
  const press = async (button: string, table: string) => {
    await tab.getByRole('button', { name: button }).click();
    await expect(tab.getByRole('table', { name: table })).toBeVisible({ timeout: 90_000 });
  };

  await demoStep(page, '2281', 'Every deposit is drawn before a run, with its total', async () => {
    await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
    await tab.getByLabel('Deposit amount 1').fill('50000');
    await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
    await tab.getByLabel('Repeated from 1', { exact: true }).fill('01/06/2021');
    await tab.getByLabel('Repeated amount 1').fill('6000');
    await tab.getByLabel('Repeated every 1').fill('6');
    await expect(tab.getByRole('img', { name: /^\d+ deposits until / })).toBeVisible();
    await expect(tab.locator('summary').filter({ hasText: 'All the deposits' })).toContainText(
      /₪[\d,]+\.00 in all/,
    );
  });

  await demoStep(
    page,
    '2282',
    'The ladder: what the one best stock, the best for each deposit and the switches each added',
    async () => {
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(tab.getByText(/^Exact: no other plan/)).toBeVisible({ timeout: 60_000 });
      await press('Show the ladder', 'What knowing the future was worth');
      const rungs = await amounts('What knowing the future was worth', 1);
      const at = (name: string) => rungs.get(name) ?? Number.NaN;
      expect(at('The best stock for each deposit')).toBeGreaterThanOrEqual(
        at('The one best stock'),
      );
      expect(at('Switching on your calendar')).toBeGreaterThanOrEqual(
        at('The best stock for each deposit'),
      );
    },
  );

  await demoStep(
    page,
    '2283',
    'How often to decide, and how far the best month is from the worst',
    async () => {
      await press('Compare the rhythms', 'How often to decide');
      const best = await amounts('How often to decide', 2);
      const worst = await amounts('How often to decide', 5);
      expect([...best.keys()]).toHaveLength(5);
      for (const [every, sum] of best) {
        expect(sum).toBeGreaterThanOrEqual(worst.get(every) ?? Number.NaN);
      }
      await tab.getByLabel('The months of').selectOption('Every quarter');
      await expect(
        tab.getByRole('img', { name: /month one decides in: every quarter/ }),
      ).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2284',
    'What each input costs: the best route searched again without it',
    async () => {
      await press('Show what each input costs', 'What each input costs');
      const more = await amounts('What each input costs', 2);
      expect(more.get('Tax')).toBeGreaterThan(0);
      expect(more.get('Commissions')).toBeGreaterThanOrEqual(0);
      expect(more.get('Every cost and tax')).toBeGreaterThanOrEqual(more.get('Tax') ?? Number.NaN);
      await expect(tab.getByText(/The differences do not add up/)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2285',
    'The same sum put in at once, or evenly every year, half year, quarter or month',
    async () => {
      const table = 'The same sum, put in another way';
      await press('Compare the ways to deposit', table);
      await expect(tab.getByRole('table', { name: table }).locator('tbody tr')).toHaveCount(6);
    },
  );
});

test('hindsight: other periods, and the best days to deposit (MX6)', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  /** The amounts of a table's column. */
  const amounts = async (label: string, column: number) => {
    const rows = await tab.getByRole('table', { name: label }).locator('tbody tr').all();
    return Promise.all(
      rows.map(async (row) =>
        Number((await row.getByRole('cell').nth(column).innerText()).replace(/[₪,]/g, '')),
      ),
    );
  };

  await demoStep(
    page,
    '2290',
    'When to deposit: each deposit on its best day until the next, and all of it on the one best day',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
      await tab.getByLabel('Repeated from 1', { exact: true }).fill('01/06/2021');
      await tab.getByLabel('Repeated amount 1').fill('6000');
      await tab.getByLabel('Repeated every 1').fill('6');
      await tab.getByRole('textbox', { name: 'The plan ends on' }).fill('01/03/2024');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await tab
        .getByRole('button', { name: 'Find the best days to deposit' })
        .click({ timeout: 60_000 });
      await expect(tab.getByRole('table', { name: 'When to deposit' })).toBeVisible({
        timeout: 60_000,
      });
      const [, onTheDay = 0, each = 0, one = 0] = await amounts('When to deposit', 2);
      expect(each).toBeGreaterThanOrEqual(onTheDay);
      expect(one).toBeGreaterThanOrEqual(onTheDay);
    },
  );

  const map = tab.getByRole('region', { name: 'Other periods: a map' }).first();
  await demoStep(
    page,
    '2291',
    'The map: the same plan from other years and for other lengths, painted two ways',
    async () => {
      await tab.getByRole('button', { name: 'Draw the map' }).click();
      await expect(map.getByText('01/03/2021 (yours)')).toBeVisible({ timeout: 90_000 });
      await map.getByLabel('Paint by').selectOption('Yearly return, real');
      // The run's own period: the same number of times an equal split as in its final numbers.
      const [final = 0] = await amounts('The final numbers', 1);
      const [even = 1] = await amounts('The final numbers', 2);
      const own = map.getByRole('button', { name: 'From 01/03/2021, 3 years' });
      const times = Number((await own.locator('b').innerText()).replace(/[×*]/g, ''));
      expect(Math.abs(times - final / even)).toBeLessThan(0.006);
    },
  );

  await demoStep(
    page,
    '2292',
    'A click on a cell: its numbers, when to deposit in it, and its dates into the form',
    async () => {
      await map.getByRole('button', { name: 'From 01/03/2022, 2 years' }).click();
      await expect(map.getByRole('table', { name: 'The numbers of this period' })).toBeVisible({
        timeout: 60_000,
      });
      await expect(map.getByRole('table', { name: 'When to deposit' })).toBeVisible();
      await map.getByRole('button', { name: 'Use these dates' }).click();
      await expect(tab.getByLabel('Deposit date 1', { exact: true })).toHaveValue('01/03/2022');
      await expect(tab.getByText('The inputs changed since this run.')).toBeVisible();
      await page.getByRole('button', { name: 'Undo' }).click();
      await expect(tab.getByLabel('Deposit date 1', { exact: true })).toHaveValue('01/03/2021');
    },
  );

  await demoStep(
    page,
    '2293',
    'Every start in history: how much the start mattered, and how few separate periods there are',
    async () => {
      await tab.getByRole('button', { name: 'Run every start' }).click();
      await expect(tab.getByRole('table', { name: 'Every start in history' })).toBeVisible({
        timeout: 90_000,
      });
      await expect(tab.getByText(/^[\d.]+ separate periods$/)).toBeVisible();
    },
  );
});

test('hindsight: could it have been known, and stocks picked from an index (MX7)', async ({
  page,
}) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });
  const known = tab.getByRole('region', { name: 'Could it have been known' }).first();
  /** A way's cell in the table under the most. */
  const cell = async (way: string, column: number) => {
    const row = known.getByRole('table', { name: 'Could it have been known' }).getByRole('row');
    const text = await row.filter({ hasText: way }).getByRole('cell').nth(column).innerText();
    return Number(text.replace(/[₪,%]| of the routes/g, ''));
  };

  await demoStep(
    page,
    '2298',
    'Stocks picked by name out of an index, and a whole ETF beside them',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2018');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByRole('button', { name: 'Pick from an index or ETFs' }).click();
      await tab.getByLabel('Find a name or a ticker').fill('nvidia');
      await tab.getByRole('checkbox', { name: /^NVDA/ }).check();
      await tab.getByLabel('Find a name or a ticker').fill('');
      await tab.getByRole('checkbox', { name: /^AAPL/ }).check();
      await tab.getByLabel('From', { exact: true }).selectOption('ETFs in New York');
      await tab.getByRole('checkbox', { name: /^XLF/ }).check();
      const chosen = tab.getByRole('list', { name: 'The stocks to choose from' });
      await expect(chosen.getByRole('listitem')).toHaveCount(3);
      await tab.getByRole('button', { name: 'Close the lists' }).click();
    },
  );

  await demoStep(
    page,
    '2299',
    'Ways that know nothing: the last winner and loser, an equal split and the S&P 500, under the most',
    async () => {
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await tab
        .getByRole('button', { name: 'Run the ways that know nothing' })
        .click({ timeout: 60_000 });
      await expect(known.getByRole('table', { name: 'What the two rules bought' })).toBeVisible({
        timeout: 60_000,
      });
      for (const way of ['The last winner', 'The last loser', 'Equal split']) {
        expect(await cell(way, 1)).toBeLessThanOrEqual(await cell('Knowing everything', 1));
      }
    },
  );

  await demoStep(
    page,
    '2300',
    'Where each of them stands among random routes, and whether a winner goes on winning',
    async () => {
      await expect(
        known.getByRole('img', { name: /^What the random routes left: [\d,]+ routes/ }),
      ).toBeVisible();
      expect(await cell('The last winner', 4)).toBeLessThanOrEqual(100);
      await expect(
        known.getByRole('table', { name: 'Does a winner go on winning' }).getByRole('row'),
      ).toHaveCount(3);
    },
  );

  await demoStep(
    page,
    '2301',
    'Another look-back, and money that may not wait in cash: every decision buys a stock',
    async () => {
      await known.getByLabel('Look back, months').fill('6');
      await known.getByLabel('Look back, months').press('Tab');
      await known.getByLabel('Money may wait in cash').uncheck();
      await known.getByRole('button', { name: 'Run the ways that know nothing' }).click();
      const rules = known.getByRole('table', { name: 'What the two rules bought' });
      await expect(rules).toBeVisible({ timeout: 60_000 });
      await expect(rules.getByText('No stock rose')).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2306',
    'Every stock of an index in one choice, instead of typing them one by one, and a run of them',
    async () => {
      const chosen = tab.getByRole('list', { name: 'The stocks to choose from' });
      await tab.getByRole('button', { name: 'Clear the stocks' }).click();
      await expect(chosen).toHaveCount(0);
      // The E2E data's index has four stocks; the real one has 503.
      await tab.getByLabel('Add a whole list').selectOption({ label: 'S&P 500 (4)' });
      await expect(chosen.getByRole('listitem')).toHaveCount(4);
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(tab.getByText('The inputs changed since this run.')).toHaveCount(0, {
        timeout: 60_000,
      });
      await expect(tab.getByRole('table', { name: 'What was done, by date' })).toBeVisible();
    },
  );
});

test('hindsight: the surtax, and a study fund first (MX9)', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });

  await demoStep(
    page,
    '2309',
    'The surtax, off until it is ticked: with it and an income beside the plan the way has a step of its own',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2018');
      await tab.getByLabel('Deposit amount 1').fill('500000');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByText('Tax, dollar and CPI').click();
      await tab.getByLabel(/^Count the surtax/).check();
      await tab.getByLabel('Other income a year ₪ (2026)').fill('400000');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(tab.getByText(/The surtax took ₪/)).toBeVisible({ timeout: 60_000 });
      await expect(tab.getByText('Surtax', { exact: true }).first()).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2310',
    'The same deposits in a study fund first, up to its yearly ceiling: nothing is taxed in it, and the rest is in the account',
    async () => {
      const fund = tab.getByRole('region', { name: 'With a study fund' });
      await fund.getByRole('button', { name: 'Compare with a study fund' }).click();
      const parts = fund.getByRole('table', { name: 'With a study fund' });
      await expect(parts).toBeVisible({ timeout: 60_000 });
      const inside = parts.getByRole('row').filter({ hasText: 'Of it, in the fund' });
      await expect(inside.getByRole('cell').nth(4)).toHaveText('₪0.00');
      await expect(fund.getByText(/more than the account alone/)).toBeVisible();
      await expect(
        fund.getByRole('table', { name: 'What was bought and sold in the fund' }),
      ).toBeVisible();
      await expect(fund.getByText('not counted here')).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2315',
    'With every deposit as the days of decision: the fund decides on all of them, and never leaves less',
    async () => {
      await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
      await tab.getByLabel('Repeated from 1', { exact: true }).fill('01/06/2021');
      await tab.getByLabel('Repeated amount 1').fill('6000');
      await tab.getByLabel('Buy', { exact: true }).selectOption('With every deposit');
      await tab.getByLabel('Switch', { exact: true }).selectOption('With every deposit');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      const fund = tab.getByRole('region', { name: 'With a study fund' });
      const compare = fund.getByRole('button', { name: 'Compare with a study fund' });
      await expect(compare).toBeEnabled({ timeout: 60_000 });
      await compare.click();
      await expect(fund.getByText(/more than the account alone/)).toBeVisible({ timeout: 60_000 });
    },
  );
});

test('hindsight: how the route is found (MX10)', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.goto('/#/planner/hindsight');
  const tab = page.getByRole('tabpanel', { name: 'Hindsight' });

  await demoStep(
    page,
    '2316',
    'The page behind the number: the equations, and an example to solve by hand',
    async () => {
      await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
      await tab.getByLabel('Deposit amount 1').fill('50000');
      await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, NVDA');
      await tab.getByLabel('Tickers to add').press('Enter');
      await tab.getByRole('button', { name: 'Run', exact: true }).click();
      await tab.getByRole('link', { name: 'Hindsight', exact: true }).click({ timeout: 60_000 });
      const learn = page.getByRole('complementary', {
        name: 'Hindsight: the most it could have made',
      });
      await expect(learn.locator('.katex').first()).toBeVisible();
      await expect(learn.locator('.katex-error')).toHaveCount(0);
      const example = learn.getByRole('heading', { name: 'Worked example' });
      await example.scrollIntoViewIfNeeded();
      await expect(learn.getByText('₪4,016.67')).toBeVisible();
    },
  );
});

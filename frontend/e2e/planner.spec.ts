import { expect, test } from '@playwright/test';

import { dailyRows, freshStart, present, reload, shown } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('planner: deposits into AAPL give a row per deposit, the totals and the data history', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await expect(planner.getByRole('heading', { name: 'Planner: market account' })).toBeVisible();

  // Before running: how far back the ticker goes (offline: only AAPL has data).
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByRole('button', { name: 'Check data history' }).click();
  const first = present(dailyRows('AAPL.csv')[0], 'AAPL bars').date;
  const history = planner.getByRole('table', { name: 'Assets history' });
  await expect(history.getByRole('row').nth(1)).toContainText(`AAPL${shown(first)}`);

  // One deposit of ₪10,000 and 119 monthly ones of ₪1,500 (the defaults): a row a year (UI1),
  // which opens to its deposits.
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  const deposits = planner.getByRole('table', { name: 'Deposits' });
  await expect(deposits.getByRole('row')).toHaveCount(11);
  await deposits.getByRole('button', { name: '2015' }).click();
  await expect(deposits.getByRole('row')).toHaveCount(23);
  await expect(deposits.getByRole('row').nth(2)).toContainText('02/01/2015₪10,000.00AAPL');
  // The number's own card: the chart above draws the deposits too (UI1).
  await expect(planner.locator('dt', { hasText: 'Deposited' }).locator('..')).toContainText(
    '₪188,500',
  );
  await expect(planner.getByText('The earliest day a plan with this mix can start')).toContainText(
    shown(first),
  );
  // Offline there is no Yahoo USD/ILS: the Bank of Israel's rate, with a warning.
  await expect(planner.getByText('Bank of Israel rate is used')).toBeVisible();

  // Without the exchange rate the same plan buys at a rate of 1 (no "× rate" in the rows).
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(planner.getByText('Bank of Israel rate is used')).toBeHidden();
  await expect(deposits.getByRole('row').nth(2)).toContainText('02/01/2015');
  await expect(deposits.getByRole('row').nth(2)).not.toContainText('×');

  // A plan that cannot run says why; the inputs survive a reload.
  await planner
    .getByRole('tabpanel', { name: 'Market' })
    .getByLabel('Deposit date 1', { exact: true })
    .fill('02/01/1990');
  await planner
    .getByRole('tabpanel', { name: 'Market' })
    .getByLabel('Deposit date 1', { exact: true })
    .blur();
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(planner.getByRole('alert')).toContainText(`AAPL has no data before ${shown(first)}`);
  // The earlier run's results are gone: never an error above someone else's numbers.
  await expect(deposits).toBeHidden();
  await reload(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  await expect(planner.getByLabel('Ticker 1')).toHaveValue('AAPL');
  await expect(
    planner.getByRole('tabpanel', { name: 'Market' }).getByLabel('Deposit date 1', { exact: true }),
  ).toHaveValue('02/01/1990');

  // Back to the chart, which kept its state; typing there opens symbol search again.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await expect(planner).toBeHidden();
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('planner: the same deposits in a study fund and a provident fund, beside the account', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Compare with a study fund and a provident fund').check();
  await planner.getByRole('button', { name: 'Run', exact: true }).click();
  const table = planner.getByRole('table', { name: 'Savings vehicles' });
  // The account, the study fund, and the provident fund as a lump sum and as an annuity.
  await expect(table.getByRole('row')).toHaveCount(5);
  await expect(table.getByRole('row').nth(2)).toContainText('Study fund');
  await expect(
    planner.getByText(
      /^Above its ceiling a study fund.s real gain is taxed, by section 3\(e4\)\(1\)/,
    ),
  ).toBeVisible();
});

test('planner: an apartment with one fixed track, a saved purchase-tax table and a plan that cannot run', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await expect(home.getByRole('heading', { name: 'Planner: apartment' })).toBeVisible();
  await expect(planner.getByRole('tabpanel', { name: 'Market' })).toBeHidden();

  // ₪600,000 at a fixed 4% over 20 years: ₪3,636 a month, as a bank calculator shows it.
  await home.getByLabel('Price ₪').fill('1000000');
  await home.getByLabel('Equity ₪').fill('400000');
  await expect(home.getByText('The loan: ₪600,000.00 (60.00% of the price)')).toBeVisible();
  await home.getByRole('button', { name: 'Remove track 3' }).click();
  await home.getByRole('button', { name: 'Remove track 2' }).click();
  await home.getByLabel('Track 1 years').fill('20');
  await home.getByLabel('Track 1 rate %').fill('4');
  await home.getByRole('button', { name: 'Run', exact: true }).click();
  const cards = home.locator('dl');
  const card = (label: string) => cards.getByText(label, { exact: true }).locator('..');
  await expect(card('First payment')).toContainText('₪3,635.88');
  await expect(card('Loan')).toContainText('₪600,000');
  // A single home under the first bracket pays no purchase tax.
  await expect(card('Purchase tax')).toContainText('₪0');
  await expect(home.getByRole('table', { name: 'Mortgage tracks' }).getByRole('row')).toHaveCount(
    2,
  );
  // Ten years to the sale (eleven calendar ones); the loan runs for twenty: a row a year (UI1).
  await expect(home.getByRole('table', { name: 'Until the sale' }).getByRole('row')).toHaveCount(
    12,
  );
  await expect(home.getByRole('table', { name: 'Mortgage schedule' }).getByRole('row')).toHaveCount(
    22,
  );

  // An additional home pays 8% from the first shekel; an edited table is saved under a name.
  const table = home.getByLabel('Purchase tax table', { exact: true });
  await table.selectOption({ label: 'Additional home (2026)' });
  await home.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(card('Purchase tax')).toContainText('₪80,000');
  await home.getByLabel('Purchase tax bracket 1 rate %').fill('5');
  await expect(home.getByText('Changed: save it under a name').first()).toBeVisible();
  await home.getByLabel('Purchase tax: name to save under').fill('Mine');
  await home.getByRole('button', { name: 'Save purchase tax table' }).click();
  await expect(table).toHaveValue('saved:Mine');
  await home.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(card('Purchase tax')).toContainText('₪50,000');

  // A plan that cannot run says why, with no results of the earlier one under it.
  await home.getByLabel('Equity ₪').fill('1200000');
  await home.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(home.getByRole('alert')).toContainText('The equity cannot exceed the price');
  await expect(cards).toBeHidden();

  // The inputs and the saved table survive a reload, and the address keeps the tab (UX9).
  await reload(page);
  await expect(page).toHaveURL(/#\/planner\/apartment$/);
  await expect(planner.getByRole('tab', { name: 'Apartment' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(table).toHaveValue('saved:Mine');
  await expect(home.getByLabel('Purchase tax bracket 1 rate %')).toHaveValue('5');
  await expect(home.getByLabel('Track 1 years')).toHaveValue('20');
});

test('planner: the apartment against the same money in the market, for one plan and over history', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  // The market side: AAPL in shekels as they are (offline, the USD/ILS rate starts in 2015).
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  // The apartment: its value and its rates from history, so the windows differ.
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await home.getByLabel('Value path', { exact: true }).selectOption('historical');
  await home.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');

  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await expect(home).toBeHidden();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(
    compare.getByRole('heading', { name: 'Apartment against market: 15/01/2015 to 15/01/2025' }),
  ).toBeVisible();
  const card = (label: string) =>
    compare.locator('dl').getByText(label, { exact: true }).locator('..');
  // Both options put in the same money: the equity and the purchase costs, then every month.
  await expect(card('Put in by each')).toContainText('₪');
  await expect(card('Apartment: worth at the end')).toContainText('₪');
  await expect(card('Market: yearly return')).toContainText('%');
  await expect(compare.getByRole('heading', { name: 'Breakeven values' })).toBeVisible();
  await expect(card('Apartment appreciation')).toContainText(/% a year|None in range/);
  await expect(compare.getByRole('table', { name: 'Win map' })).toBeHidden();

  // What the answer depends on: the apartment's return by source, the moves, who leads.
  const parts = compare.getByRole('table', { name: 'Apartment return' });
  await expect(parts.getByRole('row')).toHaveCount(6);
  await expect(parts.getByRole('row').last()).toContainText(/The apartment’s yearly return.*%/);
  const moves = compare.getByRole('table', { name: 'Sensitivity' });
  await expect(moves.getByRole('row')).toHaveCount(6);
  await expect(moves.getByRole('row').filter({ hasText: 'Rent, 10%' })).toContainText('₪');
  await expect(
    compare.getByRole('img', { name: 'How apartment minus market changes when one input moves' }),
  ).toBeVisible();
  await expect(card('Leads at the end')).toContainText(/Apartment|Market|A tie/);
  const lead = compare.getByRole('img', { name: 'End value by exit month: Apartment and Market' });
  await expect(lead.locator('polyline')).toHaveCount(3);
  // Both options' net worth along the plan as it runs, a line each.
  const worth = compare.getByRole('img', {
    name: 'Net worth along the plan: Apartment and Market',
  });
  await expect(worth.locator('polyline')).toHaveCount(2);
  // A forced sale at the default 10% off; at 0% it is the sale itself, and the line is gone.
  const liquidity = compare.getByRole('table', { name: 'Liquidity' });
  await expect(
    liquidity.getByRole('row').filter({ hasText: 'forced sale at −10.00%' }),
  ).toBeVisible();
  await compare.getByLabel('Forced sale discount %').fill('0');
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(
    liquidity.getByRole('row').filter({ hasText: 'forced sale at 0.00%' }),
  ).toBeVisible();
  await expect(lead.locator('polyline')).toHaveCount(2);
  await compare.getByLabel('Forced sale discount %').fill('10');

  // Over history: a start every month from AAPL's first bar to a sale inside the index.
  await compare.getByRole('button', { name: 'Run history' }).click();
  await expect(
    compare.getByRole('heading', { name: /^History: 176 starts, 15\/01\/2002 to/ }),
  ).toBeVisible();
  await expect(card('Windows')).toContainText('176');
  await expect(card('Independent terms, about')).toContainText(/2\.\d\d$/);
  await expect(card('P(apartment > market)')).toContainText('%');
  await expect(
    compare.getByText('Earlier starts cannot run: AAPL has no data before'),
  ).toBeVisible();
  const map = compare.getByRole('table', { name: 'Win map' });
  // A row per start year (2002 to 2021) under the header; ten years from 2017 is past the data.
  await expect(map.getByRole('row')).toHaveCount(21);
  const row = (year: string) => map.getByRole('row').filter({ hasText: new RegExp(`^${year}`) });
  await expect(row('2010').getByRole('cell').nth(1)).toHaveText(/^[+−]\d+\.\d\d$/);
  await expect(row('2017').getByRole('cell').nth(1)).toHaveText('—');

  // With its own account the apartment's side is renamed, and the mirror follows its deposits.
  await compare.getByLabel('Option A: its own market deposits').check();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(
    compare.getByRole('heading', { name: /^Apartment and account against market/ }),
  ).toBeVisible();
  await expect(map).toBeHidden();

  // A comparison that cannot run says why, with no earlier results under it.
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await home.getByLabel('Equity ₪').fill('99000000');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(compare.getByRole('alert')).toContainText('The equity cannot exceed the price');
  await expect(compare.getByRole('heading', { name: 'Breakeven values' })).toBeHidden();
});

test('planner: a rate and inflation scenario in every tab, and Compare with and without it', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  // The first step starts from today's values: the E2E rate is 0.25%, its CPI 0.2% a month.
  await market.getByLabel('Use a rate path').check();
  await expect(market.getByLabel('Step 1 rate %')).toHaveValue('0.25');
  await expect(market.getByLabel('Step 1 inflation %')).toHaveValue('2.4');
  await market.getByRole('button', { name: 'Add a step' }).click();
  await market.getByLabel('Step 2 rate %').fill('5');
  await market.getByLabel('Step 2 inflation %').fill('4');

  // The apartment's rate is the scenario's.
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  const rate = home.getByLabel('Bank of Israel rate', { exact: true });
  await expect(rate).toBeDisabled();
  await expect(rate).toHaveValue('scenario');

  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  const effect = compare.getByRole('region', {
    name: 'With and without the rate path',
    exact: true,
  });
  const table = effect.getByRole('table', { name: 'Results with and without the rate path' });
  await expect(table.getByRole('row')).toHaveCount(5);
  await expect(
    effect.getByText(/^Without the rate path: assumed inflation of 2.5% a year/),
  ).toBeVisible();
  await expect(
    effect.getByRole('img', {
      name: 'Bank of Israel rate %: the scenario 5.00% on 15/01/2025, history 0.25%',
    }),
  ).toBeVisible();
  await expect(
    effect.getByRole('img', { name: /^CPI, 100 on the first day: the scenario / }),
  ).toBeVisible();

  // A period of history moved to the plan's start: 2008 to 2018, its rates as they were.
  await planner.getByRole('tab', { name: 'Market' }).click();
  await market.getByRole('combobox', { name: 'Path' }).selectOption('period');
  await market.getByLabel('Period from').fill('2008-01');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(
    effect.getByRole('img', {
      name: 'Bank of Israel rate %: the scenario 0.25% on 15/01/2025, history 0.25%',
    }),
  ).toBeVisible();
  // One that ends before the plan does is refused, with no results under it.
  await planner.getByRole('tab', { name: 'Market' }).click();
  await market.getByLabel('Period from').fill('2020-01');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(compare.getByRole('alert')).toContainText('The period from 2020-01 covers');
  await expect(effect).toBeHidden();
});

test('planner: a simulation of the comparison, its distribution and the handles a and b', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await home.getByLabel('Value path', { exact: true }).selectOption('historical');
  await home.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });

  // A block bootstrap of the history AAPL, the dwelling index and the rate share.
  await compare.getByLabel('Worlds').fill('60');
  await compare.getByLabel('Monthly net income ₪').fill('25000');
  await compare.getByRole('button', { name: 'Simulate' }).click();
  await expect(
    compare.getByRole('heading', { name: 'Simulation: 60 worlds, block bootstrap, seed 1' }),
  ).toBeVisible();
  const card = (label: string) =>
    compare.locator('dl').getByText(label, { exact: true }).locator('..');
  await expect(card('P(apartment > market)')).toContainText('%');
  await expect(card('History resampled')).toContainText('295 months');
  await expect(card('Independent terms in it, about')).toContainText(/2\.\d\d$/);
  const risk = compare.getByRole('table', { name: 'Risk' });
  const row = (label: string) => risk.getByRole('row').filter({ hasText: label });
  // The apartment has a loan and a payment; the market side has an account.
  await expect(row('A payment above the share of income').getByRole('cell').nth(1)).toHaveText(
    /%$/,
  );
  await expect(row('A payment above the share of income').getByRole('cell').nth(2)).toHaveText('—');
  await expect(row('Time the account is below its deposits').getByRole('cell').nth(1)).toHaveText(
    '—',
  );
  // The same money split between the two, from all in the market to all in the apartment.
  const split = compare.getByRole('table', { name: 'Split' });
  await expect(split.getByRole('row')).toHaveCount(6);
  await expect(split.getByRole('row').nth(3)).toContainText('50.00%');

  // The handles: sliders that move with the keyboard and by dragging; the share follows.
  const a = compare.getByRole('slider', { name: 'Lower bound a' });
  const b = compare.getByRole('slider', { name: 'Upper bound b' });
  const chance = compare.getByText(/^Market: .* of the worlds end/);
  await expect(chance).toContainText('95% interval of the simulation');
  const before = Number(await a.getAttribute('aria-valuenow'));
  await a.focus();
  await page.keyboard.press('Home');
  expect(Number(await a.getAttribute('aria-valuenow'))).toBeLessThan(before);
  await b.focus();
  await page.keyboard.press('End');
  // From the first bar to the last one, about every world is inside.
  await expect(chance).toContainText(/Market: (9\d|100)\.\d\d% of the worlds/);
  const box = await b.boundingBox();
  if (box === null) throw new Error('The handle is not on the page');
  const wide = Number(await b.getAttribute('aria-valuenow'));
  await page.mouse.move(box.x + box.width / 2, box.y + 30);
  await page.mouse.down();
  await page.mouse.move(box.x - 200, box.y + 30, { steps: 5 });
  await page.mouse.up();
  expect(Number(await b.getAttribute('aria-valuenow'))).toBeLessThan(wide);
  await expect(compare.getByLabel('Upper bound b', { exact: true }).last()).not.toHaveValue('');
  // Both handles on the right end: b is on top and cannot go left, so the drag moves a.
  await b.focus();
  await page.keyboard.press('End');
  await a.focus();
  await page.keyboard.press('End');
  const top = Number(await a.getAttribute('aria-valuenow'));
  const end = await b.boundingBox();
  if (end === null) throw new Error('The handle is not on the page');
  await page.mouse.move(end.x + end.width / 2, end.y + 30);
  await page.mouse.down();
  await page.mouse.move(end.x - 150, end.y + 30, { steps: 5 });
  await page.mouse.up();
  expect(Number(await a.getAttribute('aria-valuenow'))).toBeLessThan(top);
  expect(Number(await b.getAttribute('aria-valuenow'))).toBe(top);

  // Another measure, and a modelled market in place of the mix.
  await compare.getByLabel('Measure').selectOption('xirr_real');
  await expect(chance).toContainText('% and');
  await compare.getByLabel('Simulation method').selectOption('monte_carlo');
  await compare.getByLabel('Estimate the market from the mix’s history').uncheck();
  await compare.getByLabel('Market mean % a year').fill('6');
  await compare.getByLabel('Market volatility % a year').fill('15');
  await compare.getByRole('button', { name: 'Simulate' }).click();
  await expect(
    compare.getByRole('heading', { name: 'Simulation: 60 worlds, Monte Carlo, seed 1' }),
  ).toBeVisible();
  await expect(card('Modelled market')).toContainText('6.00% a year, σ 15.00%');
});

test('planner: TY6’s ways to draw the worlds, and a crisis played first', async ({ page }) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByLabel('Worlds').fill('40');

  // K2's family on each asset: its own fields, and its name in the heading.
  await compare.getByLabel('Simulation method').selectOption('families');
  await expect(compare.getByLabel('Family', { exact: true })).toHaveValue('normal');
  await compare.getByRole('button', { name: 'Simulate' }).click();
  await expect(
    compare.getByRole('heading', { name: 'Simulation: 40 worlds, K2’s family, seed 1' }),
  ).toBeVisible();

  // A crisis the data cannot play is greyed, with why; one it can runs beside the same worlds
  // without it.
  const crisis = compare.getByLabel('A crisis first');
  await expect(
    crisis.getByRole('option', { name: /^US 2000-02: the dot-com crash \(AAPL starts 12\/2001/ }),
  ).toHaveJSProperty('disabled', true);
  await crisis.selectOption('us-2007');
  await compare.getByRole('button', { name: 'Simulate' }).click();
  const effect = compare.getByRole('table', { name: 'With and without the crisis' });
  await expect(effect).toBeVisible();
  await expect(effect.getByRole('row', { name: /^P\(apartment > market\)/i })).toBeVisible();
});

test('planner: two options of their own, a saved scenario and a CSV file', async ({ page }) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  // Apart from option A, option B starts as a copy of it; here it becomes a dearer apartment.
  await expect(market.getByRole('radio', { name: 'Option B' })).toBeDisabled();
  await market.getByLabel('Option B is the same as option A').uncheck();
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await expect(home.getByLabel('Option B is the same as option A')).not.toBeChecked();
  await home.getByRole('radio', { name: 'Option B' }).click();
  await home.getByLabel('Price ₪').fill('3000000');
  await home.getByLabel('Equity ₪').fill('900000');
  // The switch is one for both tabs: the Market tab now shows option B's mix too.
  await planner.getByRole('tab', { name: 'Market' }).click();
  await expect(market.getByRole('radio', { name: 'Option B' })).toBeChecked();
  await expect(market.getByLabel('Ticker 1')).toHaveValue('AAPL');

  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByLabel('Option B: apartment').check();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  await expect(
    compare.getByRole('heading', { name: /^Apartment A against apartment B: 15\/01\/2015/ }),
  ).toBeVisible();
  const card = (label: string) =>
    compare.locator('dl').getByText(label, { exact: true }).locator('..');
  await expect(card('Apartment B: worth at the end')).toContainText('₪');

  // Saved under a name, lost from the forms, and loaded back as it was.
  await compare.getByLabel('Scenario name').fill('Two apartments');
  await compare.getByRole('button', { name: 'Save scenario' }).click();
  await expect(compare.getByRole('status')).toContainText('Saved “Two apartments”');
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await home.getByLabel('Price ₪').fill('1234567');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await compare.getByRole('combobox', { name: 'Saved scenario' }).selectOption('Two apartments');
  await compare.getByRole('button', { name: 'Load scenario' }).click();
  await expect(compare.getByRole('status')).toContainText('Loaded “Two apartments”');
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await expect(home.getByRole('radio', { name: 'Option A' })).toBeChecked();
  await home.getByRole('radio', { name: 'Option B' }).click();
  await expect(home.getByLabel('Price ₪')).toHaveValue('3000000');
  // It survives a reload: it is kept by the backend, not by the browser.
  await reload(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await expect(
    compare.getByRole('combobox', { name: 'Saved scenario' }).getByRole('option'),
  ).toHaveText(['Choose…', 'Two apartments']);

  // The exit months as a file: raw numbers, a row a month checked.
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    compare.getByRole('button', { name: 'Download CSV: exit months' }).click(),
  ]);
  expect(download.suggestedFilename()).toBe('exit months.csv');
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(chunk as Buffer);
  const file = Buffer.concat(chunks);
  // The byte-order mark, then the rows (it would be lost by trimming the text).
  expect([...file.subarray(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
  const lines = file.subarray(3).toString('utf8').trimEnd().split('\r\n');
  expect(lines[0]).toBe('months,date,x,y,x_forced,y_forced');
  expect(lines).toHaveLength(61);
  expect(lines[60]).toMatch(/^120,2025-01-15,\d+\.?\d*,\d+\.?\d*,/);

  await compare.getByRole('combobox', { name: 'Saved scenario' }).selectOption('Two apartments');
  await compare.getByRole('button', { name: 'Delete scenario' }).click();
  await compare.getByRole('button', { name: 'Delete “Two apartments”' }).click();
  await expect(compare.getByText('No saved scenario yet.')).toBeVisible();
});

test('planner: three options on one budget, every one ranked and a pair to study (TY7)', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  // Option C starts as the same as A: by default it holds the apartment and deposits of its own.
  await market.getByRole('button', { name: 'Add an option' }).click();
  await expect(market.getByLabel('Option C is the same as option A')).toBeChecked();

  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await expect(
    compare.getByRole('heading', { name: 'Planner: compare three options' }),
  ).toBeVisible();
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  const ranked = compare.getByRole('table', { name: 'Every option', exact: true });
  await expect(ranked.getByRole('row')).toHaveCount(4);
  await expect(ranked).toContainText('C: Apartment and account');
  await expect(compare.getByRole('heading', { name: /^Apartment against market: / })).toBeVisible();

  // Another pair runs again: its cards compare A with C, on the same budget as all three.
  await compare.getByLabel('Pair to study').selectOption('Options A and C');
  await expect(
    compare.getByRole('heading', { name: /^Apartment against apartment and account: / }),
  ).toBeVisible();
  await expect(ranked.getByRole('row')).toHaveCount(4);
});

test('planner: a learn page opens over the planner, from the section it explains', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await home.getByRole('link', { name: 'Mortgage tracks' }).click();
  const drawer = page.getByRole('complementary', { name: 'Mortgage tracks' });
  // Really on top of the planner: a covered link could not be clicked.
  await expect(
    drawer.getByRole('heading', { name: 'The payment, by repayment type' }),
  ).toBeVisible();
  await expect(drawer.getByText('₪3,635.88', { exact: false }).first()).toBeVisible();
  await drawer.getByRole('link', { name: 'the three kinds of yearly rate' }).click();
  const xirr = page.getByRole('complementary', { name: 'Yearly return (XIRR)' });
  await expect(xirr.getByRole('heading', { name: 'Three kinds of yearly rate' })).toBeVisible();
  await expect(xirr.locator('.katex').first()).toBeVisible();
  await xirr.getByRole('button', { name: 'Close learn panel' }).click();
  await expect(xirr).toBeHidden();
  // The planner is still there, as it was.
  await expect(home.getByLabel('Price ₪')).toBeVisible();
});

test('planner: withdrawals from a capital, on an assumed return and on the mix', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const card = (label: string) =>
    withdraw.locator('dl').getByText(label, { exact: true }).locator('..');

  // A known answer through the whole stack: 1,000,000 that does not grow, all of it cost,
  // 10,000 a month not indexed. Five years leave 400,000.
  await withdraw.getByLabel('The account grows by').selectOption('assumed');
  await withdraw.getByLabel('Yearly return %').fill('0');
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2030');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Years', { exact: true }).fill('5');
  await withdraw.getByLabel('Cost share %').fill('100');
  await withdraw.getByLabel('Amount ₪ a month, net').fill('10000');
  await withdraw.getByLabel('Rises with the CPI').uncheck();
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(
    withdraw.getByRole('heading', { name: 'Withdrawals: 15/01/2030 to 15/01/2035' }),
  ).toBeVisible();
  await expect(card('Lasts')).toContainText('All 5 years');
  await expect(card('Left at the end')).toContainText('₪400,000');
  await expect(card('Taken, net')).toContainText('₪600,000');
  await expect(card('Tax paid')).toContainText('₪0');
  // Ten years: the hundredth month takes the last of it.
  await withdraw.getByLabel('Years', { exact: true }).fill('10');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(card('The money ends')).toContainText('15/06/2038');
  await expect(
    withdraw.getByRole('table', { name: 'Withdrawals by year' }).getByRole('row'),
  ).toHaveCount(11);

  // A percent of AAPL's history: the balance moves with the market and never ends.
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  await withdraw.getByLabel('The account grows by').selectOption('mix');
  await expect(withdraw.getByText('Runs the Market tab’s mix: AAPL 100%')).toBeVisible();
  await withdraw.getByLabel('Cost share %').fill('50');
  await withdraw.getByLabel('Withdrawal rule').selectOption('percent');
  await withdraw.getByLabel('Sold % a year').fill('4');
  // A refused date holds the form back (it would run on the date before), and the field keeps
  // the focus; Enter takes a date and runs the form, as the native date input did (ADR 0079).
  const startsOn = withdraw.getByLabel('Starts on', { exact: true });
  await startsOn.fill('31/02/2010');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(withdraw.getByRole('alert')).toHaveText('Not a date: type it as DD/MM/YYYY.');
  await expect(startsOn).toBeFocused();
  await startsOn.fill('15/01/2010');
  await startsOn.press('Enter');
  await expect(
    withdraw.getByRole('heading', { name: 'Withdrawals: 15/01/2010 to 15/01/2020' }),
  ).toBeVisible();
  await expect(card('Income, first month')).toContainText('₪');
  const bounds = withdraw.getByRole('table', { name: 'Tax bounds' });
  await expect(bounds.getByRole('row')).toHaveCount(4);
  await expect(withdraw.getByRole('img', { name: /^Balance and monthly income/ })).toBeVisible();
  // The settings are kept: a reload shows the percent rule again.
  await reload(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  await expect(withdraw.getByLabel('Withdrawal rule')).toHaveValue('percent');
});

test('planner: withdrawals with an apartment, kept and then sold when the account runs out', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const card = (label: string) =>
    withdraw.locator('dl').getByText(label, { exact: true }).locator('..');

  // J0's known answer, 1,000,000 that does not grow paying 10,000 a month, beside an apartment
  // worth 2,000,000 that does not grow and costs nothing: the account ends in month 101.
  await withdraw.getByLabel('The account grows by').selectOption('assumed');
  await withdraw.getByLabel('Yearly return %').fill('0');
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2030');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Years', { exact: true }).fill('10');
  await withdraw.getByLabel('Cost share %').fill('100');
  await withdraw.getByLabel('Amount ₪ a month, net').fill('10000');
  await withdraw.getByLabel('Rises with the CPI').uncheck();
  await withdraw.locator('summary', { hasText: 'The apartment' }).click();
  await withdraw.getByLabel('Include an apartment I own').check();
  await withdraw.getByLabel('Yearly growth %').fill('0');
  await withdraw.getByLabel('Maintenance % a year').fill('0');
  await withdraw.getByLabel('Insurance ₪ a year').fill('0');
  await withdraw.getByLabel('Selling costs %').fill('0');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(card('The money ends')).toContainText('15/06/2038');
  await expect(card('The apartment')).toContainText('Kept');
  await expect(card('Net worth at the end')).toContainText('₪2,000,000');

  // Sold when the account runs out: its 2,000,000 pays the last 20 months, and 1,800,000 is left.
  await withdraw.getByLabel('Its sale').selectOption('when_empty');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(card('Lasts')).toContainText('All 10 years');
  await expect(card('The apartment')).toContainText('Sold on 15/06/2038');
  await expect(card('Net worth at the end')).toContainText('₪1,800,000');
});

test('planner: a withdrawal plan over every start of history, and over simulated worlds', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const card = (label: string) =>
    withdraw.locator('dl').getByText(label, { exact: true }).locator('..');

  // Ten years of 6,000 a month from 1,000,000 of AAPL: every start its bars allow.
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Amount ₪ a month, net').fill('6000');
  await withdraw.getByRole('button', { name: 'Run history' }).click();
  await expect(
    withdraw.getByRole('heading', { name: 'History: 179 starts, 15/01/2002 to 15/11/2016' }),
  ).toBeVisible();
  await expect(card('Lasts in')).toContainText('of the 179 starts');
  await expect(card('Sustainable amount')).toContainText('₪');
  await expect(
    withdraw.getByRole('img', { name: /^What is left, as a percent of the start/ }),
  ).toBeVisible();
  await expect(
    withdraw.getByRole('img', { name: /^The share of the starts still paying/ }),
  ).toBeVisible();
  await expect(
    withdraw.getByText(/hold only about 2\.48 separate terms of 10 years/),
  ).toBeVisible();

  // The studies' section folds; the page that explains it opens in the learn drawer.
  await withdraw.locator('summary', { hasText: 'History and simulated worlds' }).click();
  await withdraw.getByRole('link', { name: 'How much can be taken' }).click();
  await expect(
    page.getByRole('heading', { name: 'How much can be taken', level: 2 }),
  ).toBeVisible();
  await page.keyboard.press('Escape');

  // Fifty worlds cut from the same history.
  await withdraw.getByLabel('Worlds', { exact: true }).fill('50');
  await withdraw.getByRole('button', { name: 'Simulate' }).click();
  await expect(
    withdraw.getByRole('heading', { name: 'Simulation: 50 worlds, cut from history' }),
  ).toBeVisible();
  await expect(card('Lasts in')).toContainText('of the 50 worlds');
  // The simulation replaced the history: one study at a time beside the plan.
  await expect(withdraw.getByRole('heading', { name: /^History:/ })).toHaveCount(0);
});

test('planner: withdrawals from the Market plan’s own lots, and two plans side by side', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const card = (label: string) =>
    withdraw.locator('dl').getByText(label, { exact: true }).locator('..');

  // The Market tab's plan (2015 to 2025-01-02) hands its lots over; a year of withdrawals.
  await withdraw.getByLabel('The account is').selectOption('plan');
  await withdraw.getByLabel('Years', { exact: true }).fill('1');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(
    withdraw.getByRole('heading', { name: 'Withdrawals: 02/01/2025 to 02/01/2026' }),
  ).toBeVisible();
  await expect(card('The account')).toContainText('₪');
  await expect(withdraw.getByRole('table', { name: 'Tax bounds' })).toHaveCount(0);

  // Option B gets settings of its own: a percent instead of the amount.
  await withdraw.getByLabel('Option B is the same as option A').uncheck();
  await withdraw.getByRole('radio', { name: 'Option B' }).check();
  await withdraw.getByLabel('Withdrawal rule').selectOption('percent');
  await withdraw.getByRole('button', { name: 'Run', exact: true }).click();
  const table = withdraw.getByRole('table', { name: 'Side by side' });
  await expect(table.getByRole('row')).toHaveCount(3);
  await expect(withdraw.getByRole('heading', { name: /^Option B: withdrawals/ })).toBeVisible();
});

test('planner: both phases on every world, each vehicle alone, and the months drawn past the data', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByLabel('Compare with a study fund and a provident fund').check();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });

  // The Market tab's deposits (2015 to 2025-01-02) on every world, then ten years from them: the
  // E2E data ends in 2026, so the later months are drawn.
  await withdraw.getByLabel('The account is').selectOption('plan');
  await withdraw.getByLabel('Run the deposit years in every realization').check();
  await withdraw.getByLabel('Years', { exact: true }).fill('10');
  await withdraw.locator('summary', { hasText: 'History and simulated worlds' }).click();
  await withdraw.getByLabel('Worlds', { exact: true }).fill('20');
  await withdraw.getByRole('button', { name: 'Simulate' }).click();
  await expect(
    withdraw.getByRole('heading', {
      name: 'Simulation: 20 worlds, cut from history, both phases',
    }),
  ).toBeVisible({ timeout: 60_000 });
  await expect(withdraw.getByText(/^From \d\d\/\d{4} on, the market is drawn from/)).toBeVisible();
  await expect(withdraw.getByText('Drawn from here: assumptions only').first()).toBeVisible();
  // The plain account, the study fund and the provident fund, each alone.
  const vehicles = withdraw.getByRole('table', { name: 'Each vehicle over the worlds' });
  await expect(vehicles.getByRole('row')).toHaveCount(4);
  await expect(
    withdraw.getByRole('button', { name: 'Download CSV: withdrawal vehicles over the worlds' }),
  ).toBeVisible();

  // A long run shows its progress; Cancel stops it and keeps the results on screen (M8).
  await withdraw.getByLabel('Worlds', { exact: true }).fill('5000');
  await withdraw.getByRole('button', { name: 'Simulate' }).click();
  await expect(withdraw.getByRole('progressbar', { name: 'Simulate progress' })).toBeVisible();
  await expect(withdraw.getByRole('status')).toContainText(/ s left/, { timeout: 30_000 });
  await withdraw.getByRole('button', { name: 'Cancel' }).click();
  await expect(withdraw.getByRole('progressbar')).toHaveCount(0);
  await expect(withdraw.getByRole('button', { name: 'Simulate' })).toBeEnabled();
  await expect(vehicles.getByRole('row')).toHaveCount(4);
});

test('planner: the charts draw their text at its own size in the narrow column at 960 px', async ({
  page,
}) => {
  await page.setViewportSize({ width: 960, height: 800 });
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();
  const lead = compare.getByRole('img', { name: 'End value by exit month: Apartment and Market' });
  await expect(lead).toBeVisible();
  // One SVG unit is one pixel: an axis label (the caption role, 11 px, UX10) is 11 px, not shrunk
  // with the chart (about 8 before).
  const size = await lead
    .locator('text')
    .first()
    .evaluate((el) => {
      const svg = el instanceof SVGElement ? el.ownerSVGElement : null;
      const scale = svg ? svg.getBoundingClientRect().width / svg.viewBox.baseVal.width : 0;
      return parseFloat(getComputedStyle(el).fontSize) * scale;
    });
  expect(size).toBeGreaterThanOrEqual(10.5);
});

test('planner: the employer’s stock is marked in the watchlist, and the salary’s tax is shown (ES2)', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('aapl');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByRole('combobox', { name: 'RSU stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'RSU stock' }).press('Enter');
  await expect(equity.getByRole('button', { name: 'Clear RSU stock' })).toBeVisible();

  // 25,000 a month in 2026: the income tax of 300,000 (57,312 less 2.25 points of 242 a month).
  await equity.getByRole('combobox', { name: 'Tax year' }).selectOption('2026');
  await equity.getByLabel('Gross salary ₪ a month').fill('25000');
  await expect(equity.getByText(/income tax/)).toContainText('income tax ₪50,778.00');
  await expect(equity.getByText(/income tax/)).toContainText('43.17%');

  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  const row = page.getByRole('row', { name: /^AAPL/ });
  await expect(row).toContainText('ESPP·RSU');
  await row.click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Clear the ESPP stock' }).click();
  await expect(row).toContainText('RSU');
  await expect(row).not.toContainText('ESPP');
});

test('planner: the ESPP over history, its lots, years and sale rules (ES3)', async ({ page }) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  const results = equity.getByRole('group', { name: 'ESPP results' });
  await expect(results).toContainText('Set the ESPP stock above to see the plan.');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2021');

  // Six-month offerings from January 2021 to the data's last bar (November 2026): 11 lots.
  const lots = results.getByRole('table', { name: 'ESPP lots' });
  await expect(lots.locator('tbody tr')).toHaveCount(11);
  await expect(lots.locator('tbody tr').first()).toContainText('01/07/2021');
  const rules = results.getByRole('table', { name: 'Sale rules compared' });
  await expect(rules.locator('tbody tr')).toHaveCount(4);
  await expect(rules).toContainText('At the end of the 24 months (chosen)');
  await expect(results.getByRole('table', { name: 'ESPP years' }).locator('tbody tr')).toHaveCount(
    6,
  );
  await expect(results.getByRole('img', { name: /ESPP and SPY/ })).toBeVisible();
  await expect(results).not.toContainText('Not verified'); // read in official documents (ES7)

  // Sold on the purchase day: no lot is left unsold, and the rule's row is the one chosen.
  await equity.getByRole('combobox', { name: 'Sell each lot' }).selectOption('quick');
  await expect(rules).toContainText('On the purchase day (chosen)');
  await expect(lots).not.toContainText('Unsold');
  // A shekel stock: no $25,000 limit, prices in shekels.
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('TEVA.TA');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await expect(results).toContainText('not applied in shekels');
  await expect(lots.locator('tbody')).not.toContainText('$');
});

test('planner: the RSU over history and both plans taxed together (ES4)', async ({ page }) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'RSU stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'RSU stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('tab', { name: 'RSU' }).click();
  await equity.getByRole('combobox', { name: 'First grant year' }).selectOption('2021');

  // Five yearly grants from January 2021, each vesting a 12-month cliff then quarterly over 4
  // years, up to the data's last bar (November 2026): 13 + 13 + 12 + 8 + 4 lots.
  const results = equity.getByRole('group', { name: 'RSU results' });
  const lots = results.getByRole('table', { name: 'RSU lots' });
  await expect(lots.locator('tbody tr')).toHaveCount(50);
  await expect(lots.locator('tbody tr').first()).toContainText('03/01/2022');
  await expect(results).toContainText('Unvested shares');
  await expect(results.getByRole('img', { name: /RSU and SPY/ })).toBeVisible();
  await equity.getByRole('combobox', { name: 'Vests' }).selectOption('12');
  await expect(lots.locator('tbody tr')).toHaveCount(4 + 4 + 3 + 2 + 1);

  // Both plans: the ESPP's 11 lots beside the RSU's, and their tax apart.
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByRole('tab', { name: 'ESPP' }).click();
  await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2021');
  await equity.getByRole('tab', { name: 'Together' }).click();
  const both = equity.getByRole('group', { name: 'Together results' });
  await expect(both.getByRole('table', { name: 'Together lots' }).locator('tbody tr')).toHaveCount(
    11 + 14,
  );
  await expect(both).toContainText('Tax, each plan alone');
});

test('planner: both plans over every start of history and simulated worlds (ES5)', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByRole('combobox', { name: 'RSU stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'RSU stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('tab', { name: 'Worlds' }).click();
  const worlds = equity.getByRole('group', { name: 'Hold or diversify' });

  // Every start of history: 3 years from each, on the data's shared months.
  await worlds.getByRole('combobox', { name: 'Worlds from' }).selectOption('history');
  await worlds.getByLabel('Years from the plans’ start').fill('3');
  await worlds.getByRole('button', { name: 'Run the worlds' }).click();
  await expect(
    worlds.getByRole('heading', { name: /Every start of history: \d+ starts/ }),
  ).toBeVisible();
  await expect(worlds.getByRole('img', { name: 'Hold: wealth' })).toBeVisible();
  await expect(worlds.getByRole('img', { name: 'Diversify: concentration' })).toBeVisible();
  await expect(worlds).toContainText('Diversify ended above hold');

  // Simulated worlds: a few, so the test stays short; a changed field marks the result stale.
  await worlds.getByRole('combobox', { name: 'Worlds from' }).selectOption('simulate');
  await expect(worlds).toContainText('The fields changed since this run');
  await worlds.getByLabel('Years from the plans’ start').fill('8');
  await worlds.getByLabel('Worlds', { exact: true }).fill('20');
  await worlds.getByRole('combobox', { name: 'Drawn months' }).selectOption('model');
  await worlds.getByRole('button', { name: 'Run the worlds' }).click();
  await expect(
    worlds.getByRole('heading', { name: 'Simulation: 20 worlds, a model' }),
  ).toBeVisible();
  await expect(worlds.getByRole('table', { name: 'The model' })).toContainText('AAPL');
  await expect(worlds).not.toContainText('The fields changed since this run');
});

test('planner: the fan, the scatter and a clicked start, the waterfall and the breakeven map', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  const home = planner.getByRole('tabpanel', { name: 'Apartment' });
  await home.getByLabel('Value path', { exact: true }).selectOption('historical');
  await home.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  const compare = planner.getByRole('tabpanel', { name: 'Compare' });
  await compare.getByRole('button', { name: 'Compare', exact: true }).click();

  // The waterfall: every option's steps to its end value, real by default, then nominal.
  const named = 'From the money put in to the end value: Apartment, Market';
  const waterfall = compare.getByRole('img', { name: named });
  await expect(waterfall).toBeVisible();
  const readout = (name: string | RegExp) =>
    compare
      .locator('figure')
      .filter({ has: page.getByRole('img', { name }) })
      .locator('figcaption');
  await expect(readout(named)).toContainText(/^End value: Apartment ₪[\d,.]+ · Market ₪/);
  await compare.getByLabel('Steps', { exact: true }).selectOption('grouped');
  await expect(waterfall).toContainText('Taxes');
  await compare.getByLabel('Values', { exact: true }).selectOption('nominal');
  await expect(waterfall).not.toContainText('Inflation');

  // The breakeven map, in the background: a cell reads the difference there.
  await compare.getByRole('button', { name: 'Draw the breakeven map' }).click();
  const mapName = /^Breakeven map: apartment minus market/i;
  const map = compare.getByRole('img', { name: mapName });
  await expect(map).toBeVisible({ timeout: 30_000 });
  await map.locator('rect').nth(100).hover();
  await expect(readout(mapName)).toContainText(/^Appreciation [\d.−]+%, market return [\d.−]+%: /);
  await expect(compare.getByText(/the dot is the plan as typed/)).toBeVisible();

  // Over history: the fan, the odds month by month and the scatter of the starts.
  await compare.getByRole('button', { name: 'Run history' }).click();
  await expect(compare.getByRole('img', { name: /^Net worth by month, real: / })).toBeVisible();
  await expect(
    compare.getByRole('img', { name: /^P\(apartment > market\) by month: / }),
  ).toBeVisible();
  const scatter = compare.getByRole('img', { name: /^End value, real: Apartment across/ });
  await expect(scatter.locator('circle')).toHaveCount(176);
  // A start's paths take the worth chart's place, until Back (the points overlap: on the point).
  await scatter.getByLabel('The start of 15/01/2010').dispatchEvent('click');
  await expect(
    compare.getByRole('heading', { name: 'Net worth along the plan: The start of 15/01/2010' }),
  ).toBeVisible();
  await compare.getByRole('button', { name: 'Back to the plan as typed' }).click();
  await expect(
    compare.getByRole('heading', { name: 'Net worth along the plan', exact: true }),
  ).toBeVisible();

  // The simulation's scatter: a world's paths.
  await compare.getByLabel('Worlds').fill('20');
  await compare.getByRole('button', { name: 'Simulate' }).click();
  const worlds = compare.getByRole('img', { name: /^End value, real: Apartment across/ });
  await expect(worlds.locator('circle')).toHaveCount(20);
  await worlds.getByLabel('World 7', { exact: true }).dispatchEvent('click');
  await expect(
    compare.getByRole('heading', { name: 'Net worth along the plan: World 7' }),
  ).toBeVisible();
});

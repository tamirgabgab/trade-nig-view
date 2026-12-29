import { expect, test, type Locator, type Page } from '@playwright/test';

import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { LEDGER_CSV, seedLedger } from './ledgerSeed.ts';

// What Phase XY's demo steps ask of the portfolio's pages that portfolio.spec.ts does not (the second
// triage, docs/history/demo-triage-2026-12-28.md). The steps' numbers stand beside what holds them.

// The ledger's day is Israel's: the form's is too, at every hour of the run.
test.use({ timezoneId: 'Asia/Jerusalem' });

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test.afterEach(async ({ page }) => {
  await clearLedger(page); // the e2e backend is shared by every spec
});

const portfolio = (page: Page) => page.getByRole('region', { name: 'Portfolio', exact: true });

async function openPortfolio(page: Page, tab?: string): Promise<Locator> {
  await openTab(page, 'Portfolio');
  const region = portfolio(page);
  if (tab !== undefined) await region.getByRole('tab', { name: tab, exact: true }).click();
  return region;
}

async function account(page: Page, name: string, kind = 'brokerage', currency = 'ILS') {
  const made = await page.request.post('/api/ledger/accounts', { data: { name, currency, kind } });
  expect(made.ok()).toBe(true);
  return ((await made.json()) as { id: number }).id;
}

async function write(page: Page, account_id: number, ...rows: Record<string, unknown>[]) {
  for (const row of rows) {
    const added = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(added.ok(), await added.text()).toBe(true);
  }
}

/** The id of the ledger's one sale, as the refusals name it. */
async function sellId(page: Page): Promise<string> {
  const all = (await (await page.request.get('/api/ledger/transactions')).json()) as {
    id: number;
    kind: string;
  }[];
  return String(all.find((t) => t.kind === 'sell')?.id);
}

const usd = { currency: 'USD', symbol: 'AAPL' };
/** About ₪60,000 of a shekel share: most of a small portfolio. */
const teva = {
  kind: 'opening_lot',
  currency: 'ILS',
  symbol: 'TEVA.TA',
  units: 2000,
  amount: 60_000,
  day: '2026-01-05',
};
const number = (text: string) => Number(text.replace(/[₪$%,+]/g, '').replace('−', '-'));

test('the page by its keys, one name an account, a closed day, and a buy a sell rests on', async ({
  page,
}) => {
  // 1523: Alt+Shift+9, and the palette's command.
  await page.keyboard.press('Alt+Shift+Digit9');
  const region = portfolio(page);
  await expect(region).toBeVisible();
  await page.goto('/#/chart');
  await expect(region).toBeHidden();
  await page.keyboard.press('Control+k');
  await page.getByRole('combobox').first().fill('Open portfolio');
  await page.keyboard.press('Enter');
  await expect(region).toBeVisible();

  const dialog = page.getByRole('dialog', { name: 'Add account' });
  const add = async () => {
    await region.getByRole('button', { name: 'Add account' }).first().click();
    await dialog.getByRole('textbox', { name: 'Name' }).fill('Brokerage');
    await dialog.getByRole('button', { name: 'Add account' }).click();
  };
  await add();
  await expect(dialog).toBeHidden();
  await add();
  await expect(dialog.getByRole('alert')).toContainText('An account named Brokerage exists');
  await dialog.getByRole('button', { name: 'Cancel' }).click();

  // 1524: a Saturday's buy is kept and marked; the buy a later sell needs is not deleted.
  const [mine] = (await (await page.request.get('/api/ledger/accounts')).json()) as {
    id: number;
  }[];
  await write(
    page,
    mine?.id ?? 0,
    { ...usd, kind: 'buy', units: 1, price: 90, day: '2026-01-03' },
    { ...usd, kind: 'buy', units: 10, price: 100, day: '2026-01-05' },
    { ...usd, kind: 'sell', units: 11, price: 130, day: '2026-01-07' },
  );
  await reload(page);
  const rows = region.getByRole('table', { name: 'Transactions' }).getByRole('row');
  const saturday = rows.filter({ hasText: '03/01/2026' });
  await expect(saturday.getByText('Closed', { exact: true })).toHaveAttribute(
    'title',
    "AAPL's exchange was closed on 03/01/2026",
  );
  await rows
    .filter({ hasText: '05/01/2026' })
    .getByRole('button', { name: /^Delete the / })
    .click();
  const sale = await sellId(page);
  await expect(page.getByText(`would break transaction ${sale}`)).toBeVisible();
  await expect(rows.filter({ hasText: '05/01/2026' })).toHaveCount(1);

  // 1533: an account's fees are there when the dialog opens again.
  await region.getByRole('combobox', { name: 'Account' }).selectOption({ index: 1 });
  const terms = page.getByRole('dialog', { name: 'Fees & tax: Brokerage' });
  const smallest = terms.getByLabel('Smallest fee (₪)');
  const share = terms.getByLabel('Fee (% of the trade)');
  await region.getByRole('button', { name: 'Fees & tax' }).click();
  await smallest.fill('10');
  await share.fill('0.1');
  await terms.getByRole('button', { name: 'Save fees & tax' }).click();
  await expect(terms).toBeHidden();
  await region.getByRole('button', { name: 'Fees & tax' }).click();
  await expect(smallest).toHaveValue('10');
  await expect(share).toHaveValue('0.1');
});

test('a saved mapping reads the next file, and Undo import is refused once a sell rests on it', async ({
  page,
}) => {
  const id = await account(page, 'Bank');
  const region = await openPortfolio(page);
  const dialog = page.getByRole('dialog', { name: 'Import CSV' });
  const load = async (name: string, text: string) => {
    await region.getByRole('button', { name: 'Import CSV' }).click();
    await dialog
      .getByLabel(/CSV file/)
      .setInputFiles({ name, mimeType: 'text/csv', buffer: Buffer.from(text, 'utf8') });
  };
  const kind = dialog.getByRole('combobox', { name: 'Kind “קנייה”' });

  // 1527: saved by a name with a slash, and picked for the next file.
  await load('first.csv', LEDGER_CSV);
  await kind.selectOption('buy');
  await dialog.getByLabel('Save this mapping as').fill('Leumi 2024/25');
  await dialog.getByRole('button', { name: 'Save mapping' }).click();
  const saved = dialog.getByRole('combobox', { name: 'Saved mapping' });
  await expect(saved.getByRole('option', { name: 'Leumi 2024/25' })).toBeAttached();
  await dialog.getByRole('button', { name: 'Import 2 rows' }).click();
  await expect(page.getByText('Imported 2 rows, skipped 1')).toBeVisible();

  await load('second.csv', LEDGER_CSV.replaceAll('/01/2026', '/02/2026'));
  await expect(kind).toHaveValue('');
  await saved.selectOption('Leumi 2024/25');
  await expect(kind).toHaveValue('buy');
  await dialog.getByRole('button', { name: 'Import 2 rows' }).click();
  await expect(dialog).toBeHidden();

  // The list's own button, refused with the sell that rests on the rows and then done.
  const imports = region.getByRole('region', { name: 'Imports' });
  const undo = (file: string) =>
    imports
      .getByRole('paragraph')
      .filter({ hasText: file })
      .getByRole('button', { name: 'Undo import' });
  await expect(undo('first.csv')).toBeVisible();
  await write(page, id, { ...usd, kind: 'sell', units: 20, price: 130, day: '2026-03-02' });
  await undo('first.csv').click();
  const sale = await sellId(page);
  await expect(page.getByText(`would break transaction ${sale}`)).toBeVisible();
  await expect(imports).toContainText('first.csv');
  await page.request.delete(`/api/ledger/transactions/${sale}`);
  await undo('first.csv').click();
  await expect(imports).not.toContainText('first.csv');
  await expect(imports).toContainText('second.csv');
});

test('Performance: money put in with no deposit, the dollar’s part, a basket off and a check', async ({
  page,
}) => {
  const broker = await account(page, 'Brokerage');
  await write(page, broker, { ...usd, kind: 'buy', units: 10, price: 100, day: '2026-01-05' });
  const region = await openPortfolio(page, 'Performance');
  const chart = region.getByRole('region', { name: 'Value chart' });

  // 1529: both lines by name, and the purchase counted as money put in.
  await expect(chart.getByRole('img', { name: /Value \(ILS\)/ })).toBeVisible();
  await expect(chart.getByText('Put in').first()).toBeVisible();
  await expect(region.getByText(/cash below 0 \(no deposit typed\)/)).toBeVisible();
  const returns = region.getByRole('table', { name: 'Returns by period' });
  const split = returns.getByRole('columnheader', { name: /^From the (prices|dollar)$/ });
  await expect(split).toHaveCount(2);
  const cells = returns.getByRole('row', { name: /Since start/ }).getByRole('cell');
  const [profit, prices, dollar] = (await cells.allInnerTexts()).slice(-3).map(number);
  expect(Math.abs((profit ?? NaN) - (prices ?? 0) - (dollar ?? 0))).toBeLessThan(0.02);
  await region.getByRole('radio', { name: 'USD' }).click();
  await expect(chart.getByRole('img', { name: /Value \(USD\)/ })).toBeVisible();
  await expect(split).toHaveCount(0);

  // 1531: with SPY in the basket the days between the balances move; without it they do not.
  const fund = await account(page, 'Hishtalmut', 'study_fund');
  const balance = (amount: number, day: string) => ({
    kind: 'balance',
    currency: 'ILS',
    amount,
    day,
  });
  await write(page, fund, balance(10_000, '2026-01-05'), balance(11_000, '2026-03-31'));
  // 1532: with securities in the account, a balance is only a check.
  await write(page, broker, balance(5000, '2026-02-02'));
  await reload(page);
  const pick = region.getByRole('combobox', { name: 'Account' });
  await pick.selectOption({ label: 'Hishtalmut (Study fund, ILS)' });
  const gap = async () => {
    const row = region
      .getByRole('table', { name: 'Balances against the value' })
      .getByRole('row')
      .filter({ hasText: '31/03/2026' });
    await expect(row).toBeVisible();
    return row.innerText();
  };
  expect(await gap()).toContain('₪10,000.00');
  const members = { members: [{ symbol: 'SPY', weight: 60 }], cash: 40 };
  await region.getByRole('button', { name: 'Set basket' }).click();
  const basket = page.getByRole('dialog', { name: 'Basket of Hishtalmut' });
  await basket.getByRole('textbox', { name: 'Security 1' }).fill('SPY');
  await basket
    .getByRole('spinbutton', { name: 'Weight of security 1 (%)' })
    .fill(String(members.members[0]?.weight));
  await basket.getByRole('spinbutton', { name: 'Cash (%)' }).fill(String(members.cash));
  await basket.getByRole('button', { name: 'Save basket' }).click();
  await expect(basket).toBeHidden();
  await expect.poll(gap).not.toContain('₪10,000.00');
  await region.getByRole('button', { name: /basket/ }).click();
  await basket.getByRole('button', { name: 'Remove basket' }).click();
  await expect(basket).toBeHidden();
  await expect.poll(gap).toContain('₪10,000.00');

  await pick.selectOption({ label: 'Brokerage (Brokerage, ILS)' });
  await expect(region.getByRole('table', { name: 'Balances against the value' })).toContainText(
    'A check',
  );
});

test('a price typed twice for one day is the second', async ({ page }) => {
  // 1532: of a holding with no bars.
  await seedLedger(page);
  const region = await openPortfolio(page);
  await region.getByRole('button', { name: 'Prices of NOBARS.TA' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Prices of NOBARS.TA' });
  const typed = dialog.getByRole('table', { name: 'Prices of NOBARS.TA' });
  for (const price of ['110', '125']) {
    await dialog.getByRole('spinbutton', { name: 'Price (ILS)' }).fill(price);
    await dialog.getByRole('button', { name: 'Add price' }).click();
    await expect(typed).toContainText(price);
    await expect(dialog.getByRole('spinbutton', { name: 'Price (ILS)' })).toHaveValue('');
  }
  await expect(typed.getByRole('row')).toHaveCount(2); // the header and one day
  await typed.getByRole('button', { name: /^Remove the price of / }).click();
  await expect(typed).toHaveCount(0);
});

test('Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds', async ({
  page,
}) => {
  await write(page, await seedLedger(page), teva);
  await account(page, 'Pension', 'pension');
  const region = await openPortfolio(page, 'Allocation');
  const by = (name: string) => region.getByRole('radio', { name, exact: true }).click();

  // 1534: the holding with no bars has no sector.
  await by('Sector');
  await expect(
    region
      .getByRole('table', { name: 'Allocation by sector' })
      .getByRole('row', { name: /Unclassified/ }),
  ).toBeVisible();

  // 1551: money may go into the broker's account, not into an empty pension.
  const into = region.getByRole('combobox', { name: 'Into' });
  await expect(into.getByRole('option')).toHaveText(['Brokerage']);

  // 1551: the question before an account goes.
  await region.getByRole('tab', { name: 'Holdings', exact: true }).click();
  await region.getByRole('combobox', { name: 'Account' }).selectOption({ index: 1 });
  await region.getByRole('button', { name: 'Delete account' }).click();
  const ask = page.getByRole('alertdialog');
  await expect(ask).toContainText('and the targets by account if they name it');
  await ask.getByRole('button', { name: 'Cancel' }).click();

  // 1537: each holding's part, together the whole.
  await region.getByRole('tab', { name: 'Risk', exact: true }).click();
  const parts = region.getByRole('table', { name: "Each holding's part" });
  await expect(parts).toContainText('AAPL');
  const shares = await parts.locator('tbody tr td:last-child').allInnerTexts();
  expect(shares.map(number).reduce((a, b) => a + b, 0)).toBeCloseTo(100, 0);

  // 1548: the starting numbers; 1549: what moves with them.
  const value = region.getByRole('table', { name: /^VaR/ }).first();
  const before = await value.innerText();
  const rule = region
    .getByRole('table', { name: 'Warning rules' })
    .getByRole('row', { name: /Largest holding/ });
  await expect(rule).toContainText('Above');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Portfolio' }).click();
  const field = (name: string) => settings.getByRole('spinbutton', { name, exact: true });
  for (const [name, start] of [
    ['Smallest trade', '1000'],
    ['Largest fee', '1'],
    ['VaR level', '95'],
    ['One holding above', '20'],
    ['One currency above', '70'],
    ['One sector above', '40'],
    ["One holding's share of the VaR above", '30'],
    ['The five largest together above', '60'],
  ] as const)
    await expect(field(name), name).toHaveValue(start);
  await field('VaR level').fill('99');
  await field('VaR level').press('Enter');
  await field('One holding above').fill('99');
  await field('One holding above').press('Enter');
  await page.keyboard.press('Escape');
  await expect(rule).toContainText('Within');
  await expect
    .poll(async () => number(largest(await value.innerText())))
    .toBeGreaterThan(number(largest(before)));
});

test('a plan by currency converts at the Bank of Israel’s rate; by account it sells nothing', async ({
  page,
}) => {
  // 1536: mostly a shekel share, half of it all wanted in dollars.
  const id = await account(page, 'Brokerage');
  await write(page, id, teva, {
    kind: 'opening_lot',
    ...usd,
    units: 10,
    amount: 1000,
    day: '2026-01-05',
  });
  for (const [by, weights] of [
    ['currency', { USD: 50, ILS: 50 }],
    ['account', { [String(id)]: 100 }],
  ] as const) {
    const saved = await page.request.put(`/api/ledger/targets/${by}`, { data: { weights } });
    expect(saved.ok(), await saved.text()).toBe(true);
  }
  const region = await openPortfolio(page, 'Allocation');
  const plan = region.getByRole('region', { name: 'Rebalancing plan' });
  const make = async (by: string) => {
    await region.getByRole('radio', { name: by, exact: true }).click();
    await plan.getByRole('radio', { name: 'With sales' }).click();
    await plan.getByRole('button', { name: 'Make plan' }).click();
    await expect(plan.getByLabel('Plan cost')).toBeVisible();
  };
  await make('Currency');
  await expect(plan).toContainText(/convert ₪[\d,.]+ to \$[\d,.]+ at the Bank of Israel's rate/);
  await expect(plan.getByRole('table', { name: 'Planned trades' })).toContainText('Buy');
  await make('Account');
  await expect(plan.getByRole('cell', { name: 'Sell', exact: true })).toHaveCount(0);
});

/** The first percent of a table's text. */
const largest = (text: string) => /[\d.]+%/.exec(text)?.[0] ?? 'none';

test('Income & tax: dividends by month, and the carried loss taken out again', async ({ page }) => {
  const id = await seedLedger(page);
  await write(page, id, {
    ...usd,
    kind: 'dividend',
    amount: 20,
    tax: 5,
    day: '2026-02-12',
  });
  const region = await openPortfolio(page, 'Income & tax');
  // 1538: under By month.
  const months = region.getByRole('table', { name: 'Dividends by month' });
  await expect(months).toBeHidden();
  await region.getByText('By month', { exact: true }).click();
  const february = months.getByRole('row', { name: /2026-02/ });
  const [gross, withheld, net] = (await february.getByRole('cell').allInnerTexts()).map(number);
  expect(gross).toBeGreaterThan(40); // $20 in shekels
  expect((withheld ?? 0) / (gross ?? NaN)).toBeCloseTo(0.25, 3);
  expect((net ?? 0) / (gross ?? NaN)).toBeCloseTo(0.75, 3);

  const form = region.getByRole('form', { name: 'Loss carried from before the ledger' });
  await form.getByRole('textbox', { name: 'Loss carried from before the ledger (₪)' }).fill('1000');
  await form.getByRole('textbox', { name: 'Enters the year' }).fill('2025');
  await form.getByRole('button', { name: 'Save carried loss' }).click();
  const years = region.getByRole('table', { name: 'Tax years' });
  await expect(years).toContainText('₪1,000.00');
  await form.getByRole('button', { name: 'Remove' }).click();
  await expect(years).not.toContainText('₪1,000.00');
  await expect(form.getByRole('button', { name: 'Remove' })).toHaveCount(0);
});

test('an account’s holdings as a watchlist, and its trades in the Object tree', async ({
  page,
}) => {
  const id = await seedLedger(page);
  await reload(page);
  const lists = page.getByRole('button', { name: /^Watchlist: / });
  const menu = page.getByRole('menu', { name: 'Watchlists' });
  const held = (list: string, symbol: string) =>
    page.getByRole('grid', { name: list }).getByRole('row').filter({ hasText: symbol });
  await lists.click();
  await menu.getByRole('menuitemradio', { name: 'Holdings: Brokerage' }).click();

  // 1540: read only, with its reason, its prices, and a scan over it.
  await expect(page.getByText('kept in step with the ledger: copy it to change it')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Add symbol to the watchlist' })).toBeDisabled();
  await expect(held('Holdings: Brokerage', 'AAPL')).toContainText(/\d+\.\d{2}/);
  await openTab(page, 'Scan');
  const scanned = page.getByRole('region', { name: 'Scan results' });
  await expect(
    scanned.getByRole('table').getByRole('button', { name: 'AAPL', exact: true }),
  ).toBeVisible();
  await expect(scanned.getByRole('row')).toHaveCount(2); // the header and the one US stock held
  await expect(scanned).toContainText('Left out: TEVA.TA (not a US stock or ETF)');
  await openTab(page, 'Watchlist');
  await lists.click();
  for (const name of ['Rename this list…', 'Add a section…', 'Delete this list…'])
    await expect(menu.getByRole('menuitem', { name })).toBeDisabled();
  await menu.getByRole('menuitem', { name: 'Copy to a new list…' }).click();
  await page.getByRole('dialog').getByRole('textbox').fill('My holdings');
  await page.getByRole('dialog').getByRole('textbox').press('Enter');
  await expect(lists).toHaveAccessibleName('Watchlist: My holdings');
  await expect(held('My holdings', 'AAPL')).toContainText(/\d+\.\d{2}/);

  // Sold in full, it leaves the holdings and stays in the copy.
  await write(page, id, { ...usd, kind: 'sell', units: 3, price: 130, day: '2026-01-08' });
  await reload(page);
  await expect(held('My holdings', 'AAPL')).toHaveCount(1);
  await lists.click();
  await menu.getByRole('menuitemradio', { name: 'Holdings: Brokerage' }).click();
  await expect(held('Holdings: Brokerage', 'TEVA.TA')).toHaveCount(1);
  await expect(held('Holdings: Brokerage', 'AAPL')).toHaveCount(0);

  // 1539: hidden and shown again from the tree.
  await openTab(page, 'Object tree');
  const tree = page.getByRole('region', { name: 'Object tree' });
  await tree.getByRole('button', { name: 'Hide My real trades and cost' }).click();
  await tree.getByRole('button', { name: 'Show My real trades and cost' }).click();
  await expect(tree.getByRole('button', { name: 'Hide My real trades and cost' })).toBeVisible();
});

test('the Planner starts from the portfolio and runs; Net worth beside the Apartment tab’s home', async ({
  page,
}) => {
  await seedLedger(page);
  await page.goto('/#/planner/market');
  const market = page.getByRole('tabpanel', { name: 'Market' });
  await market.getByRole('button', { name: 'Start from my portfolio' }).click();
  const start = page.getByRole('dialog', { name: 'Start from my portfolio' });
  await expect(start.getByRole('checkbox', { name: 'Brokerage' })).toBeChecked();
  await start.getByRole('button', { name: 'Fill the plan' }).click();

  // 1544: the message's amount is the portfolio's value, and the plan runs.
  const said = page.getByText(/^Filled from the portfolio: ₪[\d,.]+\./);
  await expect(said).toBeVisible();
  await expect(said).toContainText('NOBARS.TA');
  const { total } = (await (await page.request.get('/api/ledger/allocation')).json()) as {
    total: number;
  };
  const amount = number(/₪[\d,.]+\d/.exec(await said.innerText())?.[0] ?? '');
  expect(Math.abs(amount - total)).toBeLessThan(1);
  await market.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(market.getByText('Net value').first()).toBeVisible({ timeout: 30_000 });

  // 1546: the Apartment tab's home as it stands, and the parts.
  await page.goto('/#/planner/home');
  const home = page.getByRole('tabpanel', { name: 'Apartment' });
  const price = number(await home.getByLabel('Price ₪').inputValue());
  await page.goto('/#/portfolio/net-worth');
  const region = portfolio(page);
  const chart = region.getByRole('region', { name: 'Net worth chart' });
  await expect(chart.getByRole('img', { name: /^Net worth by its parts/ })).toBeVisible();
  await expect(chart.getByText('Portfolio').first()).toBeVisible();
  await region
    .getByRole('combobox', { name: 'Apartment' })
    .selectOption('The Planner’s Apartment tab');
  const rows = region.getByRole('table', { name: 'Net worth today' }).getByRole('row');
  await expect(rows.filter({ hasText: 'Mortgage balance' })).toBeVisible();
  expect(price).toBeGreaterThan(0);
  const cell = rows.filter({ hasText: 'Apartment' }).first().getByRole('cell');
  expect(number(await cell.innerText())).toBeGreaterThan(0.5 * price);
});

import { expect, test, type Locator, type Page } from '@playwright/test';

import { clearLedger, freshStart, openTab } from './fixtures.ts';
import { LEDGER_CSV, seedLedger, seedPapers, seedYearEnd, taxYear } from './ledgerSeed.ts';

// The ledger's day is Israel's: the form's is too, at every hour of the run.
test.use({ timezoneId: 'Asia/Jerusalem' });

/** The real portfolio's ledger (XY12, ADR 0190): an account and its transactions typed in the
 *  form, the holdings against a hand computation, and a CSV import undone as one. */

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await page.goto('/');
});

test.afterEach(async ({ page }) => {
  await clearLedger(page); // the e2e backend is shared by every spec
});

async function openPortfolio(page: Page): Promise<Locator> {
  await openTab(page, 'Portfolio');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  await region.waitFor();
  return region;
}

/** The two columns of the cost in the transaction's currency, off at first (QW4): the last two. */
async function showCosts(page: Page, region: Locator) {
  await region.getByRole('button', { name: 'Holdings columns' }).click();
  for (const name of ['Average cost', 'Cost'])
    await page.getByRole('menuitemcheckbox', { name, exact: true }).click();
  await page.keyboard.press('Escape');
}

const SELECTS = new Set(['Account', 'Kind', 'Currency']);
const TEXTS = new Set(['Symbol', 'Trade date', 'Note']);

/** A form field by its label: a list, a text box or a number box. */
function field(dialog: Locator, name: string): Locator {
  const role = SELECTS.has(name) ? 'combobox' : TEXTS.has(name) ? 'textbox' : 'spinbutton';
  return dialog.getByRole(role, { name, exact: true });
}

async function addTransaction(page: Page, region: Locator, fields: Record<string, string>) {
  await region.getByRole('button', { name: 'Add transaction' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add transaction' });
  for (const [name, value] of Object.entries(fields)) {
    if (SELECTS.has(name)) await field(dialog, name).selectOption(value);
    else await field(dialog, name).fill(value);
  }
  await dialog.getByRole('button', { name: 'Add transaction' }).click();
  await expect(dialog).toBeHidden();
}

test('an account and its trades make holdings at their first-in-first-out cost', async ({
  page,
}) => {
  const region = await openPortfolio(page);
  await expect(region).toContainText('add an account, then type its transactions');
  await expect(region.getByText('Real', { exact: true })).toBeVisible();
  await region.getByRole('button', { name: 'Add account' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Add account' });
  await dialog.getByRole('textbox', { name: 'Name' }).fill('ברוקר');
  await dialog.getByRole('button', { name: 'Add account' }).click();

  const buy = { Kind: 'buy', Currency: 'USD', Symbol: 'AAPL' };
  await addTransaction(page, region, {
    ...buy,
    'Trade date': '05/01/2026',
    Units: '10',
    'Price per unit': '100',
    Commission: '5',
  });
  await addTransaction(page, region, {
    ...buy,
    'Trade date': '06/01/2026',
    Units: '5',
    'Total amount (instead of the price)': '600',
  });
  await addTransaction(page, region, {
    ...buy,
    Kind: 'sell',
    'Trade date': '07/01/2026',
    Units: '12',
    'Price per unit': '130',
    Commission: '3',
  });

  // By hand: the sell takes the first lot (10 units, 1,005) and 2 of the second's 5 (240):
  // 3 units are left at 360, an average of 120.
  const row = region.getByRole('table', { name: 'Holdings' }).getByRole('row').nth(1);
  await expect(row).toContainText('AAPL');
  await showCosts(page, region);
  await expect(row.getByRole('cell').nth(1)).toHaveText('3.00');
  await expect(row.getByRole('cell').nth(8)).toHaveText('$120.00');
  await expect(row.getByRole('cell').nth(9)).toHaveText('$360.00');
  // In shekels at 2026-01-06's Bank of Israel rate of the second lot.
  const rate = (await (await page.request.get('/api/ledger/holdings')).json()) as {
    holdings: { cost_ils: number }[];
  };
  expect(rate.holdings[0]?.cost_ils).toBeGreaterThan(360);
  // Cash: −1,005 − 600 + (1,560 − 3).
  const cash = region.getByRole('table', { name: 'Cash and balances' });
  await expect(cash).toContainText('−$48.00');

  // A sell of more than held is refused with its reason.
  await region.getByRole('button', { name: 'Add transaction' }).click();
  const form = page.getByRole('dialog', { name: 'Add transaction' });
  await field(form, 'Kind').selectOption('sell');
  await field(form, 'Currency').selectOption('USD');
  await field(form, 'Symbol').fill('AAPL');
  await field(form, 'Units').fill('4');
  await field(form, 'Price per unit').fill('130');
  await form.getByRole('button', { name: 'Add transaction' }).click();
  await expect(form.getByRole('alert')).toContainText('more than the 3 held');
  await form.getByRole('button', { name: 'Cancel' }).click();
});

test('a CSV import is previewed, saved as one import and undone as one', async ({ page }) => {
  await page.request.post('/api/ledger/accounts', {
    data: { name: 'Bank', currency: 'ILS', kind: 'brokerage' },
  });
  const region = await openPortfolio(page);
  await region.getByRole('button', { name: 'Import CSV' }).click();
  const dialog = page.getByRole('dialog', { name: 'Import CSV' });
  await dialog.getByLabel(/CSV file/).setInputFiles({
    name: 'bank.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(LEDGER_CSV, 'utf8'),
  });
  await expect(dialog.getByRole('combobox', { name: 'Date column', exact: true })).toHaveValue(
    'תאריך',
  );
  await dialog.getByRole('combobox', { name: 'Kind “קנייה”' }).selectOption('buy');
  const preview = dialog.getByRole('table', { name: 'Import preview' });
  await expect(preview).toContainText("the kind 'העברה פנימית' is not mapped");
  await expect(preview).toContainText('$1,000.00');
  await dialog.getByRole('button', { name: 'Import 2 rows' }).click();
  await expect(dialog).toBeHidden();

  const row = region.getByRole('table', { name: 'Holdings' }).getByRole('row').nth(1);
  await showCosts(page, region);
  await expect(row.getByRole('cell').nth(1)).toHaveText('15.00');
  await expect(row.getByRole('cell').nth(9)).toHaveText('$1,605.00'); // 1,000 + 5 + 600
  await expect(region.getByRole('region', { name: 'Imports' })).toContainText('bank.csv');

  await page.getByRole('button', { name: 'Undo', exact: true }).click();
  await expect(region.getByText('Nothing is held here:')).toBeVisible();
  await expect(region.getByRole('region', { name: 'Imports' })).toHaveCount(0);
  const left = (await (await page.request.get('/api/ledger/transactions')).json()) as unknown[];
  expect(left).toEqual([]);
});

test('a fund’s balances, its basket and a holding’s own price make its value and returns', async ({
  page,
}) => {
  // XY13: a study fund of two balances, 10,000 then 11,000: by hand +10.00% time-weighted.
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Study fund', currency: 'ILS', kind: 'study_fund' },
  });
  const id = ((await made.json()) as { id: number }).id;
  for (const [day, amount] of [
    ['2026-01-05', 10_000],
    ['2026-02-02', 11_000],
  ] as const) {
    await page.request.post('/api/ledger/transactions', {
      data: { account_id: id, kind: 'balance', currency: 'ILS', amount, day },
    });
  }
  const region = await openPortfolio(page);
  await region
    .getByRole('combobox', { name: 'Account' })
    .selectOption({ label: 'Study fund (Study fund, ILS)' });
  await region.getByRole('tab', { name: 'Performance' }).click();
  const returns = region.getByRole('table', { name: 'Returns by period' });
  const since = returns.getByRole('row', { name: /Since start/ });
  await expect(since.getByRole('cell').nth(1)).toHaveText('10.00%');
  const balances = region.getByRole('table', { name: 'Balances against the value' });
  await expect(balances).toContainText('The new value');
  await expect(balances).toContainText('₪11,000.00');

  // A basket of all cash: between the balances the value stays, so the returns are the same.
  await region.getByRole('button', { name: 'Set basket' }).click();
  const basket = page.getByRole('dialog', { name: 'Basket of Study fund' });
  await basket.getByRole('textbox', { name: 'Security 1' }).fill('SPY');
  await basket.getByRole('spinbutton', { name: 'Weight of security 1 (%)' }).fill('60');
  await expect(basket.getByRole('button', { name: 'Save basket' })).toBeDisabled();
  await basket.getByRole('spinbutton', { name: 'Cash (%)' }).fill('40');
  await basket.getByRole('button', { name: 'Save basket' }).click();
  await expect(basket).toBeHidden();
  const saved = (await (await page.request.get('/api/ledger/baskets')).json()) as Record<
    string,
    { members: { symbol: string; weight: number }[]; fee_balance: number }
  >;
  expect(saved[String(id)]).toMatchObject({
    members: [{ symbol: 'SPY', weight: 60 }],
    fee_balance: 0.55,
  });
});

test('targets, a rebalancing plan, the risk warnings and the tax by year', async ({ page }) => {
  // XY14 and XY15: $2,000 in and 10 AAPL at $100; targets of 80% AAPL and 20% cash.
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Broker', currency: 'USD', kind: 'brokerage' },
  });
  const id = ((await made.json()) as { id: number }).id;
  for (const data of [
    { kind: 'deposit', currency: 'USD', amount: 2000, day: '2026-01-05' },
    { kind: 'buy', currency: 'USD', symbol: 'AAPL', units: 10, amount: 1000, day: '2026-01-05' },
  ]) {
    const added = await page.request.post('/api/ledger/transactions', {
      data: { account_id: id, ...data },
    });
    expect(added.ok()).toBe(true);
  }
  const region = await openPortfolio(page);
  await region.getByRole('tab', { name: 'Allocation' }).click();
  const table = region.getByRole('table', { name: 'Allocation by holding' });
  await expect(table).toContainText('AAPL');
  await expect(table).toContainText('Cash');
  await expect(region.getByRole('button', { name: 'Make plan' })).toBeDisabled();

  await region.getByRole('button', { name: 'Edit targets' }).click();
  const dialog = page.getByRole('dialog', { name: 'Targets by holding' });
  await dialog.getByRole('textbox', { name: 'Target for AAPL' }).fill('80');
  await dialog.getByRole('textbox', { name: 'Target for Cash' }).fill('10');
  await expect(dialog.getByRole('button', { name: 'Save targets' })).toBeDisabled();
  await dialog.getByRole('textbox', { name: 'Target for Cash' }).fill('20');
  await dialog.getByRole('button', { name: 'Save targets' }).click();
  await expect(dialog).toBeHidden();
  await expect(table.getByRole('row', { name: /AAPL/ })).toContainText('80.00%');

  await region.getByRole('textbox', { name: 'New money (₪)' }).fill('1000');
  await region.getByRole('button', { name: 'Make plan' }).click();
  const trades = region.getByRole('table', { name: 'Planned trades' });
  await expect(trades).toContainText('Buy');
  await expect(trades).toContainText('AAPL');
  await expect(region).toContainText('A list to read: nothing is sent anywhere.');
  expect(((await (await page.request.get('/api/ledger/transactions')).json()) as []).length).toBe(
    2,
  );

  await region.getByRole('tab', { name: 'Risk' }).click();
  const rules = region.getByRole('table', { name: 'Warning rules' });
  await expect(rules.getByRole('row', { name: /Largest holding/ })).toContainText('AAPL');
  await expect(rules.getByRole('row', { name: /Largest currency/ })).toContainText('Above');

  await region.getByRole('tab', { name: 'Income & tax' }).click();
  const taxes = region.getByRole('region', { name: 'Tax by year' });
  await expect(taxes.getByText('Estimated', { exact: true })).toBeVisible();
  await region
    .getByRole('textbox', { name: 'Loss carried from before the ledger (₪)' })
    .fill('500');
  await region.getByRole('textbox', { name: 'Enters the year' }).fill('2025');
  await region.getByRole('button', { name: 'Save carried loss' }).click();
  const years = region.getByRole('table', { name: 'Tax years' });
  await expect(years.getByRole('row', { name: /2025/ })).toContainText('₪500.00');
});

/** Its tables whose header stands over their first row, and by how much. */
const covered = (box: Locator) =>
  box.evaluate((el) =>
    [...el.querySelectorAll('table')].flatMap((t) => {
      const [head, row] = [t.querySelector('thead th'), t.querySelector('tbody tr')];
      if (head === null || row === null || !t.checkVisibility()) return [];
      const over = head.getBoundingClientRect().bottom - row.getBoundingClientRect().top;
      return over > 1 ? [`${t.getAttribute('aria-label') ?? '?'}: ${String(over)}px`] : [];
    }),
  );

test('no table’s header covers its first row in a tab with a row of sections (UI2)', async ({
  page,
}) => {
  await seedYearEnd(page, await seedLedger(page));
  await seedPapers(page);
  const region = await openPortfolio(page);
  // Each tab's tables in a box of their own, the ones the row of sections could reach into.
  for (const [name, boxed] of [
    ['Holdings', ['Holdings', 'Theses']],
    ['Decisions', ['Each sale', 'My rules']],
    ['Income & tax', ['What it costs']],
    ['Stress', ['Past episodes']],
    ['Risk', ["Today's holdings on the past", 'The portfolio as it was']],
  ] as const) {
    await region.getByRole('tab', { name, exact: true }).click();
    await region.getByRole('navigation', { name: `${name} sections` }).waitFor();
    for (const table of boxed)
      await region.getByRole('table', { name: table, exact: true }).waitFor();
    expect(await covered(region), name).toEqual([]);
  }
});

test('a tab’s row of sections is not moved aside by a tooltip at the page’s edge (UI2)', async ({
  page,
}) => {
  await seedLedger(page);
  const region = await openPortfolio(page);
  await region
    .getByRole('button', { name: /^Delete the/ })
    .first()
    .waitFor();
  const aside = await region
    .getByRole('navigation', { name: 'Holdings sections' })
    .evaluate((row) => {
      let box: Element = row;
      while (getComputedStyle(box).overflowY !== 'auto' || box === row)
        box = box.parentElement ?? document.documentElement;
      return box.scrollWidth - box.clientWidth;
    });
  expect(aside).toBe(0);
});

test('a table wider than the page scrolls in its own frame, not the page with its tabs (QW7)', async ({
  page,
}) => {
  await seedYearEnd(page, await seedLedger(page));
  await seedPapers(page);
  await page.setViewportSize({ width: 960, height: 900 });
  const region = await openPortfolio(page);
  // How far the nearest box that scrolls lets an element be moved aside: the page for the tabs.
  const aside = (inner: Locator) =>
    inner.evaluate((el) => {
      let box = el.parentElement ?? el;
      while (!/auto|scroll/.test(getComputedStyle(box).overflowY)) {
        box = box.parentElement ?? document.documentElement;
        if (box === document.documentElement) break;
      }
      return box.scrollWidth - box.clientWidth;
    });
  for (const [tab, name] of [
    ['Decisions', 'Gains and losses sold'],
    ['Stress', 'Past episodes'],
    ['Income & tax', 'Tax years'],
  ] as const) {
    await region.getByRole('tab', { name: tab, exact: true }).click();
    const table = region.getByRole('table', { name, exact: true });
    await table.waitFor();
    expect(await aside(table), name).toBeGreaterThan(0);
    expect(await aside(region.getByRole('tablist').first()), tab).toBe(0);
  }
  // The tax year's two halves side by side (TX2): a long name of an account gives way first.
  const name = region.getByText(/: withheld by the bank, about$/).first();
  await name.evaluate((el) => {
    el.textContent = `A bank with a very long name ${'and a branch '.repeat(6)}: withheld`;
  });
  expect(await aside(region.getByRole('table', { name: 'What was realized' }))).toBe(0);
  expect(await aside(region.getByRole('tablist').first())).toBe(0);
});

test('a list of sales longer than the screen is whole on paper (RM3)', async ({ page }) => {
  const year = String(taxYear() - 1);
  const { abroad } = await seedPapers(page);
  const row = { account_id: abroad, currency: 'USD', symbol: 'NVDA' };
  for (let lot = 1; lot <= 40; lot += 1) {
    const day = `${year}-02-${String((lot % 28) + 1).padStart(2, '0')}`;
    await page.request.post('/api/ledger/transactions', {
      data: { ...row, kind: 'buy', units: 1, price: 90, day },
    });
  }
  await page.request.post('/api/ledger/transactions', {
    data: { ...row, kind: 'sell', units: 40, price: 115, day: `${year}-10-06` },
  });
  await page.reload();
  const region = await openPortfolio(page);
  await region.getByRole('tab', { name: 'Income & tax' }).click();
  const papers = region.getByRole('region', { name: 'Tax papers' });
  await papers.getByRole('combobox', { name: 'Tax year' }).selectOption(year);
  await page.evaluate(() => {
    window.print = () => undefined; // the sheet stays up
  });
  await papers.getByRole('button', { name: 'Print tax papers' }).click();
  await page.emulateMedia({ media: 'print' });
  const sheet = page.getByRole('article', { name: 'Tax papers' });
  const sales = sheet.getByRole('table', { name: new RegExp(`July–December ${year}`) });
  await expect(sales.getByRole('row')).toHaveCount(1 + 1 + 40 + 1); // the head, SPY, NVDA's lots, the sum
  const bottom = async (of: Locator) => {
    const box = await of.boundingBox();
    return (box?.y ?? 0) + (box?.height ?? 0);
  };
  // A frame that scrolls would end the sheet above the table's last row.
  expect(await bottom(sales)).toBeLessThanOrEqual(await bottom(sheet));
  const pdf = (await page.pdf({ preferCSSPageSize: true })).toString('latin1');
  expect(pdf).toMatch(/MediaBox \[0 0 84\d(\.\d+)? 59\d(\.\d+)?\]/); // A4 on its side
});

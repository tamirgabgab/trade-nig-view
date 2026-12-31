import { expect, test, type Locator, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab, reload, shown } from './fixtures.ts';
import {
  israelToday,
  seedDecisions,
  seedMonthly,
  seedPapers,
  seedSales,
  taxYear,
} from './ledgerSeed.ts';

// The ledger's day is Israel's: the form's is too, at every hour of the run.
test.use({ timezoneId: 'Asia/Jerusalem' });

/** An SPY, an AAPL and a TEVA.TA (its prices start in April 2022) with cash in both currencies. */
async function seedStress(page: Page) {
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Main', currency: 'ILS', kind: 'brokerage' },
  });
  const account_id = ((await made.json()) as { id: number }).id;
  const usd = { currency: 'USD', day: '2026-01-05' };
  const ils = { currency: 'ILS', day: '2026-01-05' };
  for (const row of [
    { kind: 'deposit', ...usd, amount: 60_000 },
    { kind: 'buy', ...usd, symbol: 'SPY', units: 100, price: 300 },
    { kind: 'buy', ...usd, symbol: 'AAPL', units: 500, price: 20 },
    { kind: 'deposit', ...ils, amount: 50_000 },
    { kind: 'buy', ...ils, symbol: 'TEVA.TA', units: 500, price: 30 },
  ]) {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  }
}

/**
 * Phase RM's demo on the E2E data (docs/RM_PLAN.md), a test per round. `scripts/demo-videos RM`
 * records it.
 */

test.afterEach(saveDemo);

test('the tax ground: securities, their issuers and the loss rules (RM0)', async ({
  page,
}, info) => {
  await freshStart(page);
  await clearLedger(page);
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
  });
  const account_id = ((await made.json()) as { id: number }).id;
  // An American share sold at a loss that paid a dividend, and an Israeli one sold at a gain.
  // What a security is stays after its account: a retry takes two that are still Not checked.
  const [abroad, home] = info.retry === 0 ? ['AAPL', 'TEVA.TA'] : ['MSFT', 'LUMI.TA'];
  const usd = { currency: 'USD', symbol: abroad };
  const ils = { currency: 'ILS', symbol: home };
  for (const row of [
    { kind: 'deposit', currency: 'USD', amount: 20_000, day: '2026-01-02' },
    { kind: 'buy', ...usd, units: 100, price: 100, day: '2026-01-05' },
    { kind: 'dividend', ...usd, amount: 1_200, tax: 300, day: '2026-01-06' },
    { kind: 'sell', ...usd, units: 100, price: 70, day: '2026-01-07' },
    { kind: 'opening_lot', ...ils, units: 50, amount: 3_000, day: '2025-03-02' },
    { kind: 'sell', ...ils, units: 50, amount: 20_000, day: '2026-01-07' },
  ]) {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  }
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const year = region
      .getByRole('table', { name: 'Tax years' })
      .getByRole('row', { name: /^2026/ });
    const rules = region.getByText(/^Loss rules: /);
    /** What the year still owes tax on, in the table's Taxable column. */
    const taxable = async () => {
      const head = await region
        .getByRole('table', { name: 'Tax years' })
        .getByRole('columnheader')
        .allTextContents();
      const cells = year.locator('th, td');
      const text = await cells.nth(head.indexOf('Taxable')).textContent();
      return Number((text ?? '').replace(/[₪,]/g, ''));
    };
    let byLaw = 0;

    await demoStep(
      page,
      '1731',
      'Income & tax: each security’s kind and its issuer’s country, Not checked until you confirm',
      async () => {
        const table = region.getByRole('table', { name: 'Securities' });
        await table.scrollIntoViewIfNeeded();
        await expect(table.getByText('Not checked')).toHaveCount(2);
        await expect(table.getByLabel(`Issuer's country of ${abroad}`)).toHaveValue('US');
        await expect(table.getByLabel(`Issuer's country of ${home}`)).toHaveValue('IL');
        await region.getByRole('button', { name: 'Confirm all' }).click();
        await expect(table.getByText('Not checked')).toHaveCount(0);
        await expect(rules).toContainText('By the law');
        byLaw = await taxable();
        expect(byLaw).toBeGreaterThan(0);
        // An Israeli company that trades in New York: its loss no longer goes to the dividend first.
        await table.getByLabel(`Issuer's country of ${abroad}`).selectOption('Israel');
        await expect.poll(taxable).toBeLessThan(byLaw);
        await table.getByLabel(`Issuer's country of ${abroad}`).selectOption('United States');
        await expect.poll(taxable).toBe(byLaw);
      },
    );

    await demoStep(
      page,
      '1732',
      'Settings › Tax: Lenient, By the law, Strict or your own mix; the year follows at once',
      async () => {
        const choose = async (then: () => Promise<void>) => {
          await region.getByRole('button', { name: 'Change tax rules' }).click();
          await then();
          await page.keyboard.press('Escape');
        };
        const dialog = page.getByRole('dialog', { name: 'Settings' });
        await choose(() => dialog.getByRole('radio', { name: 'Lenient' }).click());
        await expect(rules).toContainText('Lenient');
        await expect.poll(taxable).toBeLessThan(byLaw);
        await choose(async () => {
          await dialog.getByRole('radio', { name: 'Strict' }).click();
          await dialog.getByRole('checkbox', { name: 'Set losses against gains' }).uncheck();
        });
        await expect(rules).toContainText('Strict');
        await expect.poll(taxable).toBeGreaterThan(byLaw);
        await choose(() => dialog.getByRole('radio', { name: 'By the law' }).click());
        await expect.poll(taxable).toBe(byLaw);
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the sale simulator, and the portfolio if sold today (RM1)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
  });
  const account_id = ((await made.json()) as { id: number }).id;
  // A share far above its cost, one far below it, and a gain already made this year.
  const year = taxYear();
  const usd = { currency: 'USD' };
  for (const row of [
    { kind: 'deposit', ...usd, amount: 60_000, day: '2025-01-02' },
    { kind: 'buy', ...usd, symbol: 'AAPL', units: 500, price: 5, day: '2025-01-06' },
    { kind: 'buy', ...usd, symbol: 'AAPL', units: 500, price: 10, day: '2025-02-03' },
    { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 1_500, day: '2025-01-06' },
    { kind: 'sell', ...usd, symbol: 'AAPL', units: 100, price: 20, day: `${String(year)}-01-05` },
  ]) {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  }
  await page.request.put(`/api/ledger/accounts/${String(account_id)}/terms`, {
    data: { fee_min: 10, fee_pct: 0.1, tax_exempt: null },
  });
  const dialog = page.getByRole('dialog', { name: 'Simulate a sale: AAPL' });
  const number = (text: string | null) =>
    Number((text ?? '').replace(/[₪,]/g, '').replace('−', '-').replace('saves ', '-'));
  /** A row's first number in the dialog's table: today's. */
  const stays = async (row: RegExp) =>
    number(
      await dialog
        .getByRole('table', { name: 'What stays' })
        .getByRole('row', { name: row })
        .getByRole('cell')
        .first()
        .textContent(),
    );
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const holdings = region.getByRole('table', { name: 'Holdings' });

    await demoStep(
      page,
      '1745',
      'Holdings: each holding’s value, gain and tax if sold; Simulate sale shows today beside January',
      async () => {
        await region.getByRole('button', { name: 'Holdings columns' }).click();
        await page.getByRole('menuitemcheckbox', { name: 'Tax if sold (₪)' }).click();
        await page.keyboard.press('Escape');
        const cells = holdings.getByRole('row', { name: /MSFT/ }).getByRole('cell');
        await expect(cells.nth(-2)).toHaveText(/^−₪/); // the loss would save tax
        await holdings.getByRole('button', { name: 'Simulate sale of AAPL' }).click();
        await expect(dialog.getByLabel('Units (of 900)')).toHaveValue('900');
        await expect.poll(() => stays(/^Tax it adds/)).toBeGreaterThan(0);
        expect(await stays(/^What stays/)).toBeCloseTo(
          (await stays(/^Proceeds/)) - (await stays(/^Fee/)) - (await stays(/^Tax it adds/)),
          1,
        );
        await expect(
          dialog.getByRole('columnheader', { name: `January ${String(year + 1)}` }),
        ).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1746',
      'Money I need: the units that leave it after the fee and the tax, from every holding',
      async () => {
        await dialog.getByRole('radio', { name: 'Money I need' }).click();
        await dialog.getByLabel('Needed after the fee and the tax (₪)').fill('20000');
        const others = dialog.getByRole('table', { name: 'The same money from each holding' });
        await expect(others.getByRole('row')).toHaveCount(3);
        await expect(others.getByRole('row', { name: /MSFT/ })).toContainText('saves ₪');
        expect(await stays(/^What stays/)).toBeGreaterThanOrEqual(20_000);
        await page.keyboard.press('Escape');
        await expect(dialog).toBeHidden();
      },
    );

    await demoStep(
      page,
      '1747',
      'Net worth: the tax and the fees waiting in the portfolio, and what is left if all were sold',
      async () => {
        await region.getByRole('tab', { name: 'Net worth' }).click();
        const table = region.getByRole('table', { name: 'Net worth today' });
        const value = async (row: RegExp) =>
          number(await table.getByRole('row', { name: row }).getByRole('cell').textContent());
        await expect(table.getByRole('row', { name: /^If all were sold today/ })).toBeVisible();
        const left = await value(/^If all were sold today/);
        expect(left).toBeCloseTo(
          (await value(/^Net worth/)) +
            (await value(/^Portfolio’s tax/)) +
            (await value(/^Portfolio’s fees/)),
          1,
        );
      },
    );

    await demoStep(
      page,
      '1748',
      'Settings › Tax: a yearly income above the threshold adds the surtax to the year and the sale',
      async () => {
        await region.getByRole('tab', { name: 'Income & tax' }).click();
        const years = region.getByRole('table', { name: 'Tax years' });
        await expect(years.getByRole('columnheader', { name: 'Surtax' })).toHaveCount(0);
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const income = page
          .getByRole('dialog', { name: 'Settings' })
          .getByLabel('Yearly income besides the portfolio');
        await income.fill('900000');
        await income.press('Enter');
        await page.keyboard.press('Escape');
        await expect(years.getByRole('columnheader', { name: 'Surtax' })).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1749',
      'The chart of a held symbol: a right click offers the same simulator, the surtax in it',
      async () => {
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await page
          .getByTestId('chart-canvas')
          .click({ button: 'right', position: { x: 300, y: 200 } });
        await page.getByRole('menuitem', { name: 'Simulate a sale of AAPL' }).click();
        await expect(
          dialog
            .getByRole('table', { name: 'What stays' })
            .getByRole('row', { name: /the surtax/ }),
        ).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the year-end list, and a loss bought back (RM2)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const open = async (name: string) => {
    const made = await page.request.post('/api/ledger/accounts', {
      data: { name, currency: 'ILS', kind: 'brokerage' },
    });
    return ((await made.json()) as { id: number }).id;
  };
  const [bank, broker] = [await open('Bank'), await open('Broker')];
  // A gain already made this year, two shares below their cost, and one of them bought again in
  // the other account today.
  const today = israelToday();
  const year = String(taxYear());
  const usd = { currency: 'USD' };
  for (const [account_id, row] of [
    [bank, { kind: 'deposit', ...usd, amount: 90_000, day: '2025-01-02' }],
    [bank, { kind: 'buy', ...usd, symbol: 'AAPL', units: 1_000, price: 5, day: '2025-01-06' }],
    [bank, { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 1_500, day: '2025-01-06' }],
    [bank, { kind: 'buy', ...usd, symbol: 'SPY', units: 20, price: 1_500, day: '2025-01-06' }],
    [bank, { kind: 'sell', ...usd, symbol: 'AAPL', units: 1_000, price: 60, day: `${year}-01-01` }],
    [broker, { kind: 'deposit', ...usd, amount: 9_000, day: '2025-01-02' }],
    [broker, { kind: 'buy', ...usd, symbol: 'MSFT', units: 10, price: 100, day: today }],
  ] as const) {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  }
  const shekels = (text: string | null) =>
    Number(/₪([\d,.]+)/.exec(text ?? '')?.[1]?.replace(/,/g, ''));
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const list = region.getByRole('region', { name: 'Year-end list' });
    const line = (symbol: string) =>
      list
        .getByRole('table', { name: /would lower this year's tax/ })
        .getByRole('row', { name: new RegExp(symbol) });
    const together = list.getByRole('status', { name: 'The checked ones together' });
    const settings = async (then: (dialog: Locator) => Promise<void>) => {
      await region.getByRole('button', { name: 'Change tax rules' }).click();
      await then(page.getByRole('dialog', { name: 'Settings' }));
      await page.keyboard.press('Escape');
    };

    await demoStep(
      page,
      '1769',
      'Income & tax: the holdings at a loss, the tax each would save this year, and together',
      async () => {
        await expect(together).toContainText('2 together would save');
        const both = shekels(await together.textContent());
        await line('SPY')
          .getByRole('checkbox', { name: 'Count SPY (Bank) in the joint saving' })
          .uncheck();
        await expect(together).toContainText('1 together would save');
        const one = shekels(await together.textContent());
        expect(one).toBeLessThan(both);
        await expect(line('MSFT').getByRole('cell').nth(6)).toContainText(
          one.toLocaleString('en-US', { minimumFractionDigits: 2 }),
        );
        await expect(list.getByText(/to 31 December|Today is 31 December/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1770',
      'Bought again within 7 days in another account: Loss at risk, and the saving without it',
      async () => {
        await expect(line('MSFT')).toContainText(
          /Loss at risk ₪[\d,.]+; saves ₪[\d,.]+ without it/,
        );
        await expect(line('SPY')).not.toContainText('Loss at risk');
        await line('MSFT').getByRole('button', { name: 'Simulate sale of MSFT' }).click();
        const stays = page
          .getByRole('dialog', { name: 'Simulate a sale: MSFT' })
          .getByRole('table', { name: 'What stays' });
        await expect(
          stays.getByRole('row', { name: /^Loss at risk: bought again within 7 days/ }),
        ).toBeVisible();
        await page.keyboard.press('Escape');
      },
    );

    await demoStep(
      page,
      '1771',
      'Settings › Tax: a loss bought back counted, marked or not counted; the list follows',
      async () => {
        const before = shekels(await line('MSFT').getByRole('cell').nth(6).textContent());
        const choice = /bought again near the sale/;
        await settings(async (dialog) => {
          await dialog.getByLabel(choice).selectOption('Not counted');
        });
        await expect(line('MSFT')).toContainText('Not counted');
        expect(shekels(await line('MSFT').getByRole('cell').nth(6).textContent())).toBeLessThan(
          before,
        );
        // A mode of the loss rules sets it too.
        await settings(async (dialog) => {
          await dialog.getByRole('radio', { name: 'Lenient' }).click();
          await expect(dialog.getByLabel(choice)).toHaveValue('count');
          await dialog.getByRole('radio', { name: 'By the law' }).click();
          await expect(dialog.getByLabel(choice)).toHaveValue('mark');
        });
        await expect(line('MSFT')).toContainText('Loss at risk');
      },
    );

    await demoStep(
      page,
      '1772',
      'Today, in December only: how many holdings would lower the tax and the days left',
      async () => {
        await page.clock.setFixedTime(new Date(`${year}-12-05T10:00:00Z`));
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await page.getByRole('button', { name: 'Open today' }).click();
        const told = page.getByRole('button', { name: /^2 holdings at a loss would lower/ });
        await expect(told).not.toContainText('₪');
        await told.click();
        await expect(together).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the papers for the tax return: Form 1325 and the half-year report (RM3)', async ({
  page,
}) => {
  await freshStart(page);
  await clearLedger(page);
  await seedPapers(page);
  const year = String(taxYear() - 1);
  const shekels = (text: string | null) =>
    Number(/₪([\d,.]+)/.exec(text ?? '')?.[1]?.replace(/,/g, ''));
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const papers = region.getByRole('region', { name: 'Tax papers' });
    await papers.getByRole('combobox', { name: 'Tax year' }).selectOption(year);
    const second = papers.getByRole('group', { name: `July–December ${year}` });
    const amount = async (name: string) =>
      shekels(await second.locator('dl > div').filter({ hasText: name }).textContent());

    await demoStep(
      page,
      '1785',
      'Income & tax: the half-year reports of sales with no Israeli tax withheld, and Form 1325',
      async () => {
        await expect(
          papers.getByText('The sales and the income from abroad of: Abroad.'),
        ).toBeVisible();
        const first = papers.getByRole('group', { name: `January–June ${year}` });
        await expect(first).toContainText('Report by');
        const sales = papers.getByRole('table', {
          name: `Form 1325: July–December ${year}, issuers abroad`,
        });
        await sales.scrollIntoViewIfNeeded();
        await expect(sales.getByRole('row', { name: /^SPY/ })).toBeVisible();
        // The first half-year's loss, not used in it, lowers the second one's net gain.
        expect(await amount('Net after losses')).toBeLessThan(await amount('Gains'));
        expect(await amount('Advance')).toBeCloseTo((await amount('Net after losses')) / 4, 1);
      },
    );

    await demoStep(
      page,
      '1786',
      'Settings › Tax: Lenient counts the loss at the Israeli bank in the advance too',
      async () => {
        const before = await amount('Advance');
        const less = shekels(await second.getByText(/less if the assessing officer/).textContent());
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        const choice = settings.getByLabel('Losses the half-year advance counts');
        await choice.scrollIntoViewIfNeeded();
        await choice.selectOption('lenient');
        await page.keyboard.press('Escape');
        await expect(second.getByText(/less if the assessing officer/)).toBeHidden();
        expect(await amount('Advance')).toBeCloseTo(before - less, 1);
      },
    );

    await demoStep(
      page,
      '1787',
      'Mark as reported with the paid advance: the tax by year shows what is left',
      async () => {
        await second.getByRole('textbox', { name: /Advance paid/ }).fill('1000');
        await second.getByRole('button', { name: 'Mark as reported' }).click();
        await expect(second.getByText('Paid: ₪1,000.00')).toBeVisible();
        const row = region
          .getByRole('table', { name: 'Tax years' })
          .getByRole('row', { name: new RegExp(`^${year}`) });
        await expect(row).toContainText('₪1,000.00');
        await expect(region.getByRole('columnheader', { name: 'Left to pay' })).toBeAttached();
        await second.getByRole('button', { name: 'Unmark as reported' }).click();
        await expect(second.getByRole('button', { name: 'Mark as reported' })).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1788',
      'The papers as a CSV file and on paper, and the report dates in the Calendar',
      async () => {
        const [file] = await Promise.all([
          page.waitForEvent('download'),
          papers.getByRole('button', { name: 'Download CSV: Form 1325' }).click(),
        ]);
        expect(file.suggestedFilename()).toMatch(new RegExp(`^form-1325_${year}_.*\\.csv$`));
        await page.evaluate(() => {
          window.print = () => {
            document.body.dataset['printed'] = 'yes';
            window.dispatchEvent(new Event('afterprint'));
          };
        });
        await papers.getByRole('button', { name: 'Print tax papers' }).click();
        await expect(page.locator('body')).toHaveAttribute('data-printed', 'yes');
        await expect(page.getByRole('article', { name: 'Tax papers' })).toHaveCount(0);
        await page.clock.setFixedTime(new Date(`${String(taxYear())}-01-12T10:00:00Z`));
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await page.getByRole('button', { name: 'Open calendar' }).click();
        const calendar = page.getByRole('region', { name: 'Calendar' });
        await calendar.getByRole('button', { name: 'This month' }).click();
        await expect(calendar.getByRole('button', { name: /^Half-year tax report/ })).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the guard: rules that speak once, US assets and the ledger’s health (RM4)', async ({
  page,
}, info) => {
  await freshStart(page);
  await clearLedger(page);
  await page.request.delete('/api/inbox');
  // A symbol with no bars; a price typed for it stays after its account, so a retry takes another.
  const priceless = `NOPRICE${String(info.retry)}.TA`;
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Abroad', currency: 'USD', kind: 'brokerage' },
  });
  const account_id = ((await made.json()) as { id: number }).id;
  const usd = { currency: 'USD', day: '2026-01-05' };
  const ils = { currency: 'ILS', day: '2026-01-05' };
  for (const row of [
    { kind: 'deposit', ...usd, amount: 70_000 },
    { kind: 'buy', ...usd, symbol: 'MSFT', units: 110, price: 500 },
    { kind: 'deposit', ...ils, amount: 50_000 },
    { kind: 'opening_lot', ...ils, symbol: priceless, units: 10, amount: 1_000 },
  ]) {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  }
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const health = region.getByRole('region', { name: 'Ledger health' });
    const rules = region.getByRole('table', { name: 'Warning rules' });

    await demoStep(
      page,
      '1807',
      'Holdings lists what makes the numbers wrong: a holding with no price is fixed from its line',
      async () => {
        await health.getByText(/^Ledger health: /).click();
        await expect(health.getByText(`${priceless} has no price`)).toBeVisible();
        await health.getByRole('button', { name: `Type a price: ${priceless}` }).click();
        const prices = page.getByRole('dialog', { name: `Prices of ${priceless}` });
        await prices.getByLabel('Price (ILS)').fill('120');
        await prices.getByRole('button', { name: 'Add price' }).click();
        await prices.getByRole('button', { name: 'Close', exact: true }).last().click();
        await expect(health.getByText(`${priceless} has no price`)).toBeHidden();
      },
    );

    await demoStep(
      page,
      '1808',
      'A crossed rule writes one message, which opens the Risk tab; a second check writes none',
      async () => {
        await region.getByRole('tab', { name: 'Risk' }).click();
        await expect(rules.getByRole('row', { name: /Largest holding/ })).toContainText(
          /Above\s*On/,
        );
        await region.getByRole('button', { name: 'Check now' }).click();
        await expect(page.getByText('Checked: 3 new messages')).toBeVisible();
        await expect(rules.getByRole('row', { name: /Largest holding/ })).toContainText('Sent');
        await expect(rules.getByRole('row', { name: /Largest currency/ })).toContainText('Off');
        await region.getByRole('button', { name: 'Check now' }).click();
        await expect(page.getByText('Checked: no new message')).toBeVisible();
        await region.getByRole('tab', { name: 'Holdings' }).click();
        await page.getByRole('button', { name: /^Notifications/ }).click();
        const centre = page.getByRole('dialog', { name: 'Notifications' });
        const message = centre.getByRole('button', { name: /One holding above 20\.00%/ });
        await expect(message).toContainText('MSFT');
        await expect(message).not.toContainText(/[$₪]/);
        await message.click();
        await expect(region.getByRole('tab', { name: 'Risk' })).toHaveAttribute(
          'aria-selected',
          'true',
        );
      },
    );

    await demoStep(
      page,
      '1809',
      'US assets against $60,000, and a US broker’s dollar cash beside the sum',
      async () => {
        const us = region.getByRole('region', { name: 'US assets' });
        await expect(us.getByRole('row', { name: /^MSFT/ })).toContainText('US');
        await expect(rules.getByRole('row', { name: /US assets/ })).toContainText('$60,000.00');
        await expect(us.getByText(/US broker: \$0\.00/)).toBeVisible();
        await region.getByRole('tab', { name: 'Holdings' }).click();
        await region.getByRole('combobox', { name: 'Account' }).selectOption({ index: 1 });
        await region.getByRole('button', { name: 'Fees & tax' }).click();
        const terms = page.getByRole('dialog', { name: 'Fees & tax: Abroad' });
        await terms.getByRole('checkbox', { name: 'A US broker holds it' }).check();
        await terms.getByRole('button', { name: 'Save fees & tax' }).click();
        await region.getByRole('tab', { name: 'Risk' }).click();
        await expect(us.getByText(/US broker: \$15,000\.00, not in the sum/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1810',
      'The cash that waits: its share and what a year of the shekels would earn',
      async () => {
        const idle = region.getByRole('region', { name: 'Idle cash' });
        await idle.scrollIntoViewIfNeeded();
        await expect(idle).toContainText('₪50,000.00 in shekels');
        await expect(idle).toContainText(/Bank of Israel’s rate, \d+\.\d\d%, is ₪\d/);
      },
    );

    await demoStep(
      page,
      '1811',
      'Settings: a switch for each rule, and Telegram off until it is turned on',
      async () => {
        await region.getByRole('button', { name: 'Change rules' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        const largest = settings.getByRole('checkbox', { name: 'Largest holding' });
        await largest.scrollIntoViewIfNeeded();
        await expect(largest).toBeChecked();
        await expect(settings.getByRole('checkbox', { name: 'Largest sector' })).not.toBeChecked();
        await expect(settings.getByRole('checkbox', { name: 'Telegram too' })).not.toBeChecked();
        await largest.uncheck();
        await page.keyboard.press('Escape');
        await expect(rules.getByRole('row', { name: /Largest holding/ })).toContainText(
          /Above\s*Off/,
        );
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
    await page.request.delete('/api/inbox');
  }
});

test('stress: past episodes, shocks, stand-ins and hedging the dollar (RM5)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  await seedStress(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const episodes = region.getByRole('table', { name: 'Past episodes' });
    const month = region.getByRole('table', { name: 'The month', exact: true });
    const row = (name: string) => month.getByRole('row', { name: new RegExp(`^${name}`) });

    await demoStep(
      page,
      '1833',
      'What 2022 would do to today’s holdings, in shekels, and which of them leaned on a stand-in',
      async () => {
        await region.getByRole('tab', { name: 'Stress' }).click();
        await expect(episodes.getByRole('row', { name: /^1973-74/ })).toContainText('Not computed');
        const crisis = episodes.getByRole('row', { name: /^2022/ });
        await expect(crisis).toContainText(/%.*₪.*%/);
        await crisis.getByRole('button', { name: /^Each holding in/ }).click();
        const holdings = region.getByRole('table', { name: /^Holdings in 2022/ });
        // Its prices start in April 2022.
        await expect(holdings.getByRole('row', { name: /^TEVA\.TA/ })).toContainText(
          /SPY at a beta of/,
        );
        await expect(holdings.getByRole('row', { name: /^AAPL/ })).toContainText('—');
      },
    );

    await demoStep(page, '1834', 'A period of your own, by two dates', async () => {
      await region.getByRole('textbox', { name: 'Your period from' }).fill('01/01/2024');
      await page.keyboard.press('Enter');
      await region.getByRole('textbox', { name: 'Your period to' }).fill('30/06/2024');
      await page.keyboard.press('Enter');
      await expect(episodes.getByRole('row', { name: /^Your period/ })).toContainText('₪');
    });

    await demoStep(
      page,
      '1835',
      'SPY falls 20% in a month: the dollar follows as it did, or stays with the switch off',
      async () => {
        const all = row('All months');
        await all.scrollIntoViewIfNeeded();
        await expect(all).toContainText('−20.00%');
        await expect(row('SPY’s worst fifth of months')).toContainText('−20.00%');
        await region.getByRole('checkbox', { name: /follows the other/ }).uncheck();
        await expect(all).toContainText(/−20\.00%0\.00%/);
        await region.getByRole('spinbutton', { name: 'Dollar moves' }).fill('-10');
        await expect(all).toContainText(/−20\.00%−10\.00%/);
        const spy = region
          .getByRole('table', { name: 'Each holding in the month' })
          .getByRole('row', { name: /^SPY/ });
        await expect(spy).toContainText('−28.00%'); // 0.8 × 0.9 − 1
      },
    );

    await demoStep(
      page,
      '1836',
      'Net worth after each of them, with the Planner’s apartment 10% lower',
      async () => {
        await region
          .getByRole('combobox', { name: 'Apartment' })
          .selectOption({ label: 'The Planner’s Apartment tab' });
        const after = region.getByRole('table', { name: 'Net worth after' });
        await expect(after.getByRole('row', { name: /^Today/ })).toContainText('₪');
        await region.getByRole('spinbutton', { name: 'Apartment’s change' }).fill('-10');
        await after.scrollIntoViewIfNeeded();
        await expect(after.getByRole('row', { name: /^The shocked month/ })).toContainText('−');
      },
    );

    await demoStep(
      page,
      '1837',
      'Hedging the dollar: the volatility without it, and the hedge that makes it least',
      async () => {
        const hedging = region.getByRole('table', { name: 'Hedging the dollar' });
        await hedging.scrollIntoViewIfNeeded();
        await expect(hedging.getByRole('row', { name: /^The portfolio/ })).toContainText('%');
        await expect(hedging.getByRole('row', { name: /^TEVA/ })).toHaveCount(0);
      },
    );

    await demoStep(
      page,
      '1838',
      'Another security stands for TEVA.TA, then the suggestion again',
      async () => {
        const teva = region
          .getByRole('table', { name: 'Stand-ins' })
          .getByRole('row', { name: /^TEVA\.TA/ });
        await expect(teva).toContainText('Suggested');
        await teva.getByRole('button', { name: /^Change the stand-in/ }).click();
        const dialog = page.getByRole('dialog', { name: 'Stand-in of TEVA.TA' });
        await dialog.getByRole('textbox', { name: 'Security' }).fill('AAPL');
        await dialog.getByRole('combobox', { name: 'How it is used' }).selectOption('hedged');
        await dialog.getByRole('button', { name: 'Save stand-in' }).click();
        await expect(teva).toContainText(/AAPL, hedged, to .*You/);
        await teva.getByRole('button', { name: /^Change the stand-in/ }).click();
        await dialog.getByRole('button', { name: 'Use the suggestion' }).click();
        await expect(teva).toContainText('Suggested');
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the VaR on the past, and what would lose an amount (RM6)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  await seedStress(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const past = region.getByRole('table', { name: "Today's holdings on the past" });
    const lose = region.getByRole('region', { name: 'Losing an amount' });
    const scenarios = lose.getByRole('table', { name: 'What would lose it' });

    await demoStep(
      page,
      '1864',
      'What a bad day, week and month cost, each beside how that number did on the past',
      async () => {
        await region.getByRole('tab', { name: 'Risk' }).click();
        const numbers = region.getByRole('table', { name: 'VaR and ES' });
        for (const [ahead, verdict] of [
          ['A day', /Holds|Too/],
          ['A week', /Holds|Too/],
          ['A month', /Too few to tell/],
        ] as const)
          await expect(
            numbers.getByRole('row', { name: new RegExp(`^${ahead} Normal`) }),
          ).toContainText(verdict, { timeout: 30_000 });
        await numbers.scrollIntoViewIfNeeded();
      },
    );

    await demoStep(
      page,
      '1865',
      'The tests: today’s holdings since 2000 or in the last 1,000 days, and the portfolio as it was',
      async () => {
        await past.scrollIntoViewIfNeeded();
        await expect(past.getByRole('row')).toHaveCount(7);
        const day = past.getByRole('row', { name: /^A day Normal/ });
        const long = (await day.textContent()) ?? '';
        await region.getByRole('radio', { name: 'Last 1,000 days' }).click();
        await expect(day).not.toHaveText(long, { timeout: 30_000 });
        await expect(
          region
            .getByRole('table', { name: 'The portfolio as it was' })
            .getByRole('row', { name: /^A day Normal/ }),
        ).toContainText('05/01/2026');
      },
    );

    await demoStep(
      page,
      '1866',
      'Losing 20% in a year: the likeliest way, SPY alone and the dollar alone, and how likely',
      async () => {
        await region.getByRole('tab', { name: 'Stress' }).click();
        await lose.scrollIntoViewIfNeeded();
        await expect(scenarios.getByRole('row', { name: /^The likeliest/ })).toContainText(
          /−20\.00%−₪/,
        );
        await expect(scenarios.getByRole('row', { name: /^SPY alone/ })).toBeVisible();
        await expect(scenarios.getByRole('row', { name: /^The dollar alone/ })).toBeVisible();
        await expect(lose.getByText(/^How likely: .*% by the formula .* Since /)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1867',
      'The same loss in shekels, and over a month instead of a year',
      async () => {
        const amount = lose.getByRole('spinbutton', { name: 'Lose' });
        await lose.getByRole('radio', { name: '₪' }).click();
        await expect(amount).not.toHaveValue('20');
        await amount.fill('10000');
        await expect(scenarios.getByRole('row', { name: /^The likeliest/ })).toContainText(
          '−₪10,000.00',
        );
        await lose.getByRole('radio', { name: 'A month' }).click();
        await expect(lose.getByText(/of the months/)).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('decisions: the same money in SPY, left untouched, after tax, and skill or luck (RM7)', async ({
  page,
}) => {
  await freshStart(page);
  await clearLedger(page);
  await seedDecisions(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const same = region.getByRole('table', { name: 'The same money elsewhere' });
    const luck = region.getByRole('table', { name: 'Skill or luck' });

    await demoStep(
      page,
      '1849',
      'Every deposit of yours made in SPY instead: what you have, what you would have, the gap',
      async () => {
        await region.getByRole('tab', { name: 'Decisions' }).click();
        await expect(same.getByRole('row', { name: /^SPY ₪/ })).toContainText(/₪.*₪.*₪.*%/);
        await expect(same.getByRole('row', { name: /^Left untouched/ })).toContainText(
          'Not computed', // nothing was held before the first day
        );
        await expect(same.getByRole('row', { name: /after tax/ })).toContainText('₪');
      },
    );

    await demoStep(
      page,
      '1850',
      'From the first day of 2025: against the portfolio nobody touched since',
      async () => {
        await region.getByRole('textbox', { name: 'Or from' }).fill('01/01/2025');
        await page.keyboard.press('Enter');
        await expect(
          same.getByRole('row', { name: /^Left untouched since 01\/01\/2025/ }),
        ).toContainText(/₪.*₪.*₪.*%/);
        await region.getByRole('figure', { name: /than untouched/ }).scrollIntoViewIfNeeded();
      },
    );

    await demoStep(
      page,
      '1851',
      'Skill or luck: the gap a year, its range, and the years it takes to tell',
      async () => {
        await region.getByRole('radio', { name: 'Since start' }).click();
        await expect(region.getByRole('textbox', { name: 'Or from' })).toHaveValue('');
        await luck.scrollIntoViewIfNeeded();
        await expect(luck.getByRole('row', { name: /^SPY/ })).toContainText(/%.* to .*%/);
        await expect(luck.getByRole('row', { name: /^Left untouched/ })).toContainText(/luck/);
        // A few months say nothing a year. Not Year to date: on 31 December it has its 12 months.
        const from = new Date(Date.now() - 120 * 86_400_000).toISOString().slice(0, 10);
        await region.getByRole('textbox', { name: 'Or from' }).fill(shown(from));
        await page.keyboard.press('Enter');
        await expect(luck.getByRole('row', { name: /^SPY/ })).toContainText('Not enough yet');
      },
    );

    await demoStep(
      page,
      '1852',
      'What made the profit: each holding, its price, the dollar, its dividends and its costs',
      async () => {
        await region.getByRole('radio', { name: 'Since start' }).click();
        const made = region.getByRole('table', { name: 'What made the profit' });
        await made.scrollIntoViewIfNeeded();
        await expect(made.getByRole('row', { name: /^AAPL/ })).toContainText('₪');
        await expect(made.getByRole('row', { name: /^Study fund/ })).toContainText('₪');
        await expect(
          made.getByRole('row', { name: /^The period’s profit|^The period's profit/ }),
        ).toContainText('₪');
      },
    );

    await demoStep(
      page,
      '1853',
      'Year by year, another index, gross dividends, and the securities without the funds',
      async () => {
        const years = region.getByRole('table', { name: 'Year by year' });
        await years.scrollIntoViewIfNeeded();
        await expect(years.getByRole('row', { name: /^2023/ })).toContainText('—');
        await expect(years.getByRole('row', { name: /^2025/ })).toContainText(/₪.*₪/);
        const before = await same.getByRole('row', { name: /^SPY ₪/ }).textContent();
        await region.getByRole('checkbox', { name: 'With the funds' }).uncheck();
        await expect(same.getByRole('row', { name: /^SPY ₪/ })).not.toHaveText(before ?? '');
        await region.getByRole('checkbox', { name: 'Tax its dividends' }).uncheck();
        const index = region.getByRole('textbox', { name: 'Compare with' });
        await index.fill('AAPL');
        await index.press('Enter');
        await expect(same.getByRole('row', { name: /^AAPL ₪/ })).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('after each sale, and what it all costs (RM8)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  await seedSales(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const together = region.getByRole('table', { name: 'The sales together' });
    const each = region.getByRole('table', { name: 'Each sale' });

    await demoStep(
      page,
      '1878',
      'Each sale against what its money bought and against SPY, 1, 3, 6 and 12 months on',
      async () => {
        await region.getByRole('tab', { name: 'Decisions' }).click();
        await each.scrollIntoViewIfNeeded();
        await expect(each.getByRole('row')).toHaveCount(2 + 11);
        await expect(each.getByRole('row', { name: /^AAPL, 03\/04\/2023/ })).toContainText(
          /NVDA [\d.]+%, cash [\d.]+%.*₪.*₪.*(%.*){8}/,
        );
      },
    );

    await demoStep(
      page,
      '1879',
      'The averages with their range, and how many of the sales stand apart; under ten: not enough',
      async () => {
        await together.scrollIntoViewIfNeeded();
        await expect(
          together.getByRole('row', { name: /^What you bought 1 month / }),
        ).toContainText(/%.*to.*%11 \(11 apart\)/);
        await expect(
          together.getByRole('row', { name: /^What you bought 12 months / }),
        ).toContainText(/11 \(2 apart\)/);
        // SPY itself was sold twice: nine are left to set against it.
        await expect(together.getByRole('row', { name: /^SPY 12 months / })).toContainText(
          'Not enough yet: 9 of 10',
        );
        const index = region.getByRole('textbox', { name: 'Compare with' });
        await index.fill('AAPL');
        await index.press('Enter');
        await expect(together.getByRole('row', { name: /^AAPL 1 month / })).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1880',
      'Are gains sold more readily than losses: against a random pick, and without December',
      async () => {
        const habit = region.getByRole('table', { name: 'Gains and losses sold' });
        await habit.scrollIntoViewIfNeeded();
        await expect(habit.getByRole('row', { name: /^All/ })).toContainText(/\d+ of \d+ \(.*%\)/);
        await expect(habit.getByRole('row', { name: /^Without December/ })).toBeVisible();
      },
    );

    const costs = region.getByRole('table', { name: 'What it costs' });
    await demoStep(
      page,
      '1881',
      'Income & tax: commissions, conversions and fees by year, their share, and the tax apart',
      async () => {
        await region.getByRole('tab', { name: 'Income & tax' }).click();
        await costs.scrollIntoViewIfNeeded();
        for (const name of ['Commissions', 'Conversions', 'Account fees', 'Fees inside the funds'])
          await expect(costs.getByRole('row', { name: new RegExp(`^${name}`) })).toContainText('₪');
        await expect(costs.getByRole('row', { name: /^Of what you held/ })).toContainText('%');
        await expect(costs.getByRole('row', { name: /^Apart: tax on sales/ })).toContainText('₪');
        await expect(region.getByText(/no management fee: Study fund/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1882',
      'The funds’ yearly fees: the suggestions to confirm, and one that is typed because it is not known',
      async () => {
        const table = region.getByRole('table', { name: "Funds' yearly fees" });
        await table.scrollIntoViewIfNeeded();
        const unknown = table.getByRole('row', { name: /^HRL-F4/ });
        await expect(unknown).toContainText('Not known');
        const fee = unknown.getByRole('spinbutton');
        await fee.fill('0.25');
        await fee.press('Enter');
        await expect(unknown).toContainText('Checked');
        await region.getByRole('button', { name: 'Confirm all fees' }).click();
        await expect(table.getByText('Not checked')).toHaveCount(0);
      },
    );
  } finally {
    await page.request.put('/api/ledger/fund-fees', { data: { 'HRL-F4.TA': null, SPY: null } });
    await clearLedger(page); // the e2e backend is shared
  }
});

test('your theses and your own rules (RM9)', async ({ page }) => {
  await freshStart(page);
  await seedMonthly(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const theses = region.getByRole('table', { name: 'Theses' });
    const add = page.getByRole('dialog', { name: 'Add transaction' });
    /** Opens the form with a trade of today typed in it. */
    const trade = async (kind: 'buy' | 'sell', symbol: string, units: number, fee: number) => {
      await region.getByRole('button', { name: 'Add transaction' }).click();
      await add.getByRole('combobox', { name: 'Kind' }).selectOption(kind);
      await add.getByRole('textbox', { name: 'Symbol' }).fill(symbol);
      await add.getByRole('spinbutton', { name: 'Units' }).fill(String(units));
      await add.getByRole('spinbutton', { name: 'Price per unit' }).fill('100');
      await add.getByRole('spinbutton', { name: 'Commission' }).fill(String(fee));
    };

    await demoStep(
      page,
      '1908',
      'Why you bought each symbol, what would make you sell it, and when to look at that again',
      async () => {
        const nvda = theses.getByRole('row', { name: /^NVDA/ });
        await nvda.scrollIntoViewIfNeeded();
        await expect(nvda).toContainText('None written');
        await nvda.getByRole('button', { name: 'Write the thesis of NVDA' }).click();
        const dialog = page.getByRole('dialog', { name: 'Thesis of NVDA' });
        await dialog
          .getByRole('textbox', { name: 'Why I buy it' })
          .fill('Its chips lead the market');
        await dialog
          .getByRole('textbox', { name: 'What would make me sell' })
          .fill('Its margin falls two years in a row');
        await dialog.getByRole('button', { name: 'Save thesis' }).click();
        await expect(nvda).toContainText('Its margin falls two years in a row');
        await expect(nvda).toContainText('After the buy');
      },
    );

    const rules = region.getByRole('table', { name: 'My rules' });
    const costs = region.getByRole('table', { name: 'What breaking a rule cost' });
    await demoStep(
      page,
      '1909',
      'A rule of your own: the trades that kept and broke it, and what breaking it cost',
      async () => {
        await region.getByRole('tab', { name: 'Decisions' }).click();
        await rules.scrollIntoViewIfNeeded();
        await expect(rules.getByRole('checkbox', { checked: true })).toHaveCount(0);
        const rise = rules.getByRole('row', { name: /^Largest rise/ });
        await rise.getByRole('checkbox').click(); // checked once the server is asked, not at once
        const limit = rise.getByRole('spinbutton');
        await limit.fill('5');
        await limit.press('Enter');
        // Since it was set: none yet. Before it: every buy, by today's limit.
        await expect(rise).toContainText(/%.*0001[0-9]1[0-9]0$/);
        const cost = costs.getByRole('row', { name: /^Largest rise/ });
        await expect(cost).toContainText('Not enough yet: 0 kept and 0 broken');
        await region.getByRole('radio', { name: 'Before it' }).click();
        await region.getByRole('radio', { name: '1 month', exact: true }).click();
        await expect(cost).toContainText(/%.*%.*%.* to .*(Cannot be told|More than luck)/);
      },
    );

    const breaches = region.getByRole('table', { name: 'Trades that broke a rule' });
    await demoStep(
      page,
      '1910',
      'A buy that breaks two rules: marked, a thesis takes one away, and why is asked for the other',
      async () => {
        await rules.getByRole('checkbox', { name: /^A thesis written/ }).click();
        await rules.getByRole('checkbox', { name: /^Largest commission/ }).click();
        await expect(rules.getByRole('checkbox', { checked: true })).toHaveCount(3);
        await trade('buy', 'JPM', 10, 20);
        const breaks = add.getByRole('status', { name: 'Your rules it breaks' });
        await expect(breaks).toContainText('No thesis by the day of the buy');
        await expect(breaks).toContainText('Commission of 2.00% of the trade (at most 0.50%)');
        await add.getByText('Write why you buy JPM (you can skip it)').click();
        await add.getByRole('textbox', { name: 'Why I buy it' }).fill('The best run bank');
        await add
          .getByRole('textbox', { name: 'What would make me sell' })
          .fill('It cuts its dividend');
        await expect(breaks).not.toContainText('No thesis');
        await add.getByRole('textbox', { name: /^Why, in a line/ }).fill('A small first order');
        await add.getByRole('button', { name: 'Add transaction' }).click();
        await expect(add).toBeHidden();
        await region.getByRole('radio', { name: 'Since each rule' }).click();
        const jpm = breaches.getByRole('row', { name: /^Buy of JPM/ });
        await jpm.scrollIntoViewIfNeeded();
        await expect(jpm).toContainText('Commission of 2.00%');
        await expect(jpm.getByRole('textbox')).toHaveValue('A small first order');
      },
    );

    await demoStep(
      page,
      '1911',
      'Selling it: the simulator and the form show what you wrote and what it breaks; the answer is counted',
      async () => {
        await rules.getByRole('checkbox', { name: /^Fewest days held/ }).click();
        await expect(rules.getByRole('checkbox', { checked: true })).toHaveCount(4);
        await region.getByRole('tab', { name: 'Holdings' }).click();
        await region.getByRole('button', { name: 'Simulate sale of JPM' }).click();
        const sale = page.getByRole('dialog', { name: 'Simulate a sale: JPM' });
        await expect(sale.getByLabel('Your thesis')).toContainText('It cuts its dividend');
        await expect(sale.getByRole('status', { name: 'Your rules it breaks' })).toContainText(
          'Held 0 days (at least 90)',
        );
        await page.keyboard.press('Escape');
        await expect(sale).toBeHidden();
        await trade('sell', 'JPM', 5, 0);
        await expect(add.getByText(/would make you sell JPM: It cuts its dividend/)).toBeVisible();
        await add.getByRole('combobox', { name: 'Is this the reason?' }).selectOption('No');
        await add.getByRole('button', { name: 'Add transaction' }).click();
        await expect(add).toBeHidden();
        await region.getByRole('tab', { name: 'Decisions' }).click();
        const counted = region.getByText(/^Sold for the reason you had written/);
        await counted.scrollIntoViewIfNeeded();
        await expect(counted).toContainText('0 yes, 1 no, 0 not answered');
      },
    );

    await demoStep(
      page,
      '1912',
      'Today says whose thesis is due a look; Still holds asks again in a year',
      async () => {
        const due = await page.request.post('/api/ledger/theses/NVDA', {
          data: { why: 'Its chips lead the market', sell_when: '', review: israelToday() },
        });
        expect(due.ok()).toBe(true);
        await page.reload();
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await page.getByRole('button', { name: 'Open today' }).click();
        const line = page.getByRole('button', { name: /what you wrote .* still hold\? NVDA$/ });
        await line.click();
        const nvda = theses.getByRole('row', { name: /^NVDA/ });
        await nvda.scrollIntoViewIfNeeded();
        await expect(nvda).toContainText('Due');
        await nvda.getByRole('button', { name: /still holds$/ }).click();
        await expect(nvda).not.toContainText('Due');
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await page.getByRole('button', { name: 'Open today' }).click();
        await expect(line).toHaveCount(0);
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('the employer’s shares, the whole exposure and a dated goal (RM10)', async ({ page }) => {
  await freshStart(page);
  await seedStress(page);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    const shares = region.getByRole('table', { name: 'Employer’s shares' });

    await demoStep(
      page,
      '1928',
      'The employer’s shares: a grant typed once shows what vested, what did not, and the tax if sold today',
      async () => {
        await region.getByRole('button', { name: 'Add a grant or a purchase' }).click();
        const dialog = page.getByRole('dialog', { name: 'Add employer’s shares' });
        await dialog.getByRole('textbox', { name: 'Symbol' }).fill('AAPL');
        await dialog.getByRole('textbox', { name: 'Granted on' }).fill('15/05/2024');
        await dialog.getByRole('spinbutton', { name: 'Units', exact: true }).fill('160');
        await dialog.getByRole('button', { name: 'Save shares' }).click();
        const grant = shares.getByRole('row', { name: /^AAPL RSU/ });
        await grant.scrollIntoViewIfNeeded();
        await expect(grant).toContainText('15/05/2024');
        await expect(grant).toContainText('15/05/2026'); // the 24 months' end
        await expect(region.getByText(/^Held: ₪.*Sold today: tax of ₪.* left/)).toBeVisible();
        await expect(region.getByText(/taxed at the top rate, with no surtax/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '1929',
      'Or filled from the Planner’s Equity tab: a proposal to choose from, written only on Add',
      async () => {
        await page.getByRole('button', { name: 'Planner', exact: true }).click();
        const planner = page.getByRole('region', { name: 'Planner' });
        await planner.getByRole('tab', { name: 'Equity' }).click();
        const equity = planner.getByRole('tabpanel', { name: 'Equity' });
        await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
        await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
        await equity.getByLabel('Gross salary ₪ a month').fill('40000');
        await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2025');
        await page.getByRole('button', { name: 'Chart', exact: true }).click();
        await openTab(page, 'Portfolio');
        await region.getByRole('button', { name: 'Fill from the Equity tab' }).click();
        const dialog = page.getByRole('dialog', { name: 'Fill from the Equity tab' });
        const proposed = dialog.getByRole('table', { name: 'Proposed shares' });
        await expect(proposed.locator('tbody tr')).toHaveCount(3);
        await proposed.getByRole('checkbox').last().click();
        await dialog.getByRole('button', { name: 'Add 2' }).click();
        await expect(dialog).toBeHidden();
        await expect(shares.getByRole('row', { name: /^AAPL ESPP/ })).toHaveCount(2);
      },
    );

    await demoStep(
      page,
      '1930',
      'How much of everything the employer is, and the shares in Net worth and in Stress',
      async () => {
        await region.getByRole('tab', { name: 'Allocation' }).click();
        const exposure = region.getByRole('table', { name: 'Exposure to your employer' });
        await exposure.scrollIntoViewIfNeeded();
        const cells = exposure
          .getByRole('row', { name: /^The employer \(AAPL\)/ })
          .getByRole('cell');
        const share = async (i: number) => parseFloat(await cells.nth(i).innerText());
        await expect(cells).toHaveCount(3);
        expect(await share(0)).toBeLessThan(await share(1));
        expect(await share(1)).toBeLessThan(await share(2));
        await region.getByRole('tab', { name: 'Net worth' }).click();
        const worth = region.getByRole('table', { name: 'Net worth today' });
        await expect(worth.getByRole('row', { name: /^Employer’s shares’ tax/ })).toContainText(
          '−₪',
        );
        await expect(worth.getByRole('row', { name: /not vested yet, not counted/ })).toBeVisible();
        await region.getByRole('tab', { name: 'Stress' }).click();
        const crash = region.getByRole('table', { name: 'Past episodes' }).getByRole('row').nth(2);
        await expect(crash).toBeVisible();
        const before = await crash.innerText();
        await region.getByRole('checkbox', { name: 'With your employer’s shares' }).click();
        await expect(crash).not.toHaveText(before);
      },
    );

    const table = region.getByRole('table', { name: 'Odds of Home' });
    const cautious = table.getByRole('row', { name: /^Cautious/ });
    await demoStep(
      page,
      '1931',
      'A goal: its odds by history and with a lower average, and the deposit that gives 80%',
      async () => {
        await region.getByRole('tab', { name: 'Goals' }).click();
        await region.getByRole('button', { name: 'Add a goal' }).click();
        const dialog = page.getByRole('dialog', { name: 'Add a goal' });
        await dialog.getByRole('textbox', { name: 'Name' }).fill('Home');
        await dialog.getByRole('textbox', { name: 'By' }).fill('01/12/2036');
        await dialog.getByRole('spinbutton', { name: 'Amount after tax (₪)' }).fill('900000');
        await dialog.getByRole('checkbox', { name: /^Main/ }).click();
        // The account's own deposits of the last year are offered; none for this one.
        await dialog.getByRole('spinbutton', { name: 'Deposit a month (₪)' }).fill('0');
        await dialog.getByRole('button', { name: 'Save goal' }).click();
        await expect(cautious).toContainText('%');
        await expect(table.getByRole('row', { name: /^By history/ })).toContainText('₪');
      },
    );

    await demoStep(
      page,
      '1932',
      'With that deposit the cautious odds are 80%; the odds you want are yours in Settings',
      async () => {
        const odds = async () => parseFloat(await cautious.getByRole('cell').nth(1).innerText());
        const needs = async () =>
          Number((await cautious.getByRole('cell').last().innerText()).replace(/[₪,]/g, ''));
        expect(await odds()).toBeLessThan(80);
        const deposit = await needs();
        await region.getByRole('button', { name: 'Edit Home' }).click();
        const dialog = page.getByRole('dialog', { name: 'Edit Home' });
        await dialog.getByRole('spinbutton', { name: 'Deposit a month (₪)' }).fill(String(deposit));
        await dialog.getByRole('button', { name: 'Save goal' }).click();
        await expect.poll(odds).toBeGreaterThanOrEqual(80);
        await region.getByRole('button', { name: 'Change goal settings' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        const wanted = settings.getByRole('spinbutton', { name: 'Odds a goal should have' });
        await wanted.fill('95');
        await wanted.press('Enter');
        await page.keyboard.press('Escape');
        await expect(table).toContainText('Deposit for 95.00% odds');
        await expect.poll(needs).toBeGreaterThan(deposit);
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('interest, Form 1324 and the way to a goal (RM11)', async ({ page }) => {
  await freshStart(page);
  const { abroad } = await seedPapers(page);
  const year = String(taxYear() - 1);
  try {
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const received = region.getByRole('table', { name: 'Dividends by year' });
    const taxed = region
      .getByRole('table', { name: 'Tax years' })
      .getByRole('row', { name: new RegExp(`^${year}`) });

    await demoStep(
      page,
      '1971',
      'Interest on cash is a transaction of its own, and counts in the year’s income',
      async () => {
        const cell = received.getByRole('row', { name: new RegExp(`^${year}`) }).getByRole('cell');
        await expect(cell.last()).toHaveText(/^₪/);
        const before = await cell.last().innerText();
        await region.getByRole('button', { name: 'Add transaction' }).click();
        const dialog = page.getByRole('dialog', { name: 'Add transaction' });
        await dialog.getByRole('combobox', { name: 'Account' }).selectOption(String(abroad));
        await dialog.getByRole('combobox', { name: 'Kind' }).selectOption('interest');
        await dialog.getByRole('textbox', { name: 'Trade date' }).fill(`30/11/${year}`);
        await dialog.getByRole('combobox', { name: 'Currency' }).selectOption('USD');
        await dialog.getByRole('spinbutton', { name: 'Gross interest' }).fill('300');
        await dialog.getByRole('button', { name: 'Add transaction' }).click();
        await expect(dialog).toBeHidden();
        await expect(cell.last()).not.toHaveText(before);
      },
    );

    await demoStep(
      page,
      '1972',
      'What Israel is still owed on dividends and interest from abroad, by your own rates',
      async () => {
        await expect(
          region.getByRole('columnheader', { name: 'Still owed on dividends and interest' }),
        ).toBeAttached();
        await taxed.scrollIntoViewIfNeeded();
        const before = await taxed.innerText();
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        const rate = settings.getByRole('spinbutton', { name: 'Interest tax, dollars %' });
        await rate.scrollIntoViewIfNeeded();
        await rate.fill('15');
        await rate.press('Enter');
        await page.keyboard.press('Escape');
        await expect(taxed).not.toHaveText(before);
      },
    );

    await demoStep(
      page,
      '1973',
      'The year’s income from abroad by the lines of Form 1324, as a file too',
      async () => {
        const papers = region.getByRole('region', { name: 'Tax papers' });
        await papers.getByRole('combobox', { name: 'Tax year' }).selectOption(year);
        const form = papers.getByRole('table', { name: `Form 1324: Income from abroad, ${year}` });
        await form.scrollIntoViewIfNeeded();
        await expect(form.getByRole('row', { name: /^Dividends/ })).toContainText('(462)');
        await expect(form.getByRole('row', { name: /^Interest/ })).toContainText('(460)');
        await expect(
          form.getByRole('row', { name: /^Listed securities, total of the sales/ }),
        ).toContainText('(439)');
        const [file] = await Promise.all([
          page.waitForEvent('download'),
          papers.getByRole('button', { name: 'Download CSV: Form 1324' }).click(),
        ]);
        expect(file.suggestedFilename()).toMatch(new RegExp(`^form-1324_${year}_.*\\.csv$`));
      },
    );

    // The year before: a dividend of $600 with $90 withheld abroad, and a loss of $400 (ADR 0250).
    const earlier = Number(year) - 1;
    const row = { account_id: abroad, currency: 'USD', day: `${earlier}-03-03` };
    for (const more of [
      { kind: 'deposit', amount: 20_000 },
      { kind: 'buy', symbol: 'MSFT', units: 100, price: 100 },
      { kind: 'dividend', symbol: 'MSFT', amount: 600, tax: 90 },
      { kind: 'sell', symbol: 'MSFT', units: 100, price: 96 },
    ]) {
      const added = await page.request.post('/api/ledger/transactions', {
        data: { ...row, ...more },
      });
      expect(added.ok()).toBe(true);
    }
    await reload(page);
    await region.getByRole('tab', { name: 'Income & tax' }).click();

    await demoStep(
      page,
      '1989',
      'The tax withheld abroad counts whole after a loss, and what is left of it has five years',
      async () => {
        const header = region.getByRole('columnheader', { name: 'Foreign tax left' });
        const before = region
          .getByRole('table', { name: 'Tax years' })
          .getByRole('row', { name: new RegExp(`^${earlier}`) });
        await before.scrollIntoViewIfNeeded();
        await expect(header).toBeAttached();
        await expect(before).toContainText(`(until ${earlier + 5})`);
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        await settings
          .getByRole('checkbox', {
            name: 'Credit foreign tax only on the part of a dividend the losses left',
          })
          .check();
        await page.keyboard.press('Escape');
        await expect(header).toHaveCount(0);
      },
    );

    await clearLedger(page);
    await seedStress(page);
    const accounts = (await (await page.request.get('/api/ledger/accounts')).json()) as {
      id: number;
    }[];
    const saved = await page.request.post('/api/ledger/goals', {
      data: {
        name: 'Home',
        day: '2036-12-01',
        amount: 900_000,
        deposit: 2_000,
        accounts: accounts.map((a) => a.id),
      },
    });
    expect(saved.ok()).toBe(true);
    await reload(page);

    await demoStep(
      page,
      '1974',
      'The way to a goal: what would be left on each day, by history or cautious, against its line',
      async () => {
        await region.getByRole('tab', { name: 'Goals' }).click();
        await region.getByRole('button', { name: 'Show the way to Home' }).click();
        const chart = region.getByRole('img', { name: /^The way to Home/ });
        await chart.scrollIntoViewIfNeeded();
        await expect(chart).toBeVisible();
        const drawn = await chart.innerHTML();
        await region.getByRole('radio', { name: 'Cautious' }).click();
        await expect.poll(() => chart.innerHTML()).not.toBe(drawn);
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

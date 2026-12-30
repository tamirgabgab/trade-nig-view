import { copyFileSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { seedEmployer, seedIncome, seedLedger } from './ledgerSeed.ts';

/** Phase DH's demo (docs/DH_PLAN.md) on the E2E data. `scripts/demo-videos DH` records it. */

test.use({ timezoneId: 'Asia/Jerusalem' });
test.beforeEach(async ({ page }) => {
  await freshStart(page);
});
test.afterEach(async ({ page }) => {
  await clearLedger(page);
});
test.afterEach(saveDemo);

const portfolio = (page: Page) => page.getByRole('region', { name: 'Portfolio', exact: true });
const percent = (text: string) => Number(text.replace('−', '-').replace('%', ''));

test('the portfolio’s falls, its warnings, the apartment’s name and a plan with no trade (DH0)', async ({
  page,
}) => {
  const id = await seedLedger(page);
  // Mostly shekels, against a target of half in dollars.
  const added = await page.request.post('/api/ledger/transactions', {
    data: {
      account_id: id,
      kind: 'deposit',
      currency: 'ILS',
      amount: 60_000,
      day: '2026-02-02',
    },
  });
  expect(added.ok(), await added.text()).toBe(true);
  const saved = await page.request.put('/api/ledger/targets/currency', {
    data: { weights: { USD: 50, ILS: 50 } },
  });
  expect(saved.ok(), await saved.text()).toBe(true);
  await reload(page);
  await openTab(page, 'Portfolio');
  const region = portfolio(page);
  const tab = (name: string) => region.getByRole('tab', { name, exact: true }).click();
  await tab('Performance');

  await demoStep(
    page,
    '2325',
    'Performance: how far the portfolio is from its peak, and its five deepest falls beside the benchmark',
    async () => {
      const benchmark = region.getByRole('textbox', { name: 'Benchmark' });
      await benchmark.fill('SPY');
      await benchmark.press('Enter');
      const falls = region.getByRole('region', { name: 'Deepest falls' });
      await expect(falls.getByRole('columnheader', { name: 'SPY' })).toBeVisible();
      await falls.scrollIntoViewIfNeeded();
      const rows = falls.getByRole('table', { name: 'Deepest falls' }).locator('tbody tr');
      const depths = (await rows.locator('td:nth-child(4)').allInnerTexts()).map(percent);
      expect(depths.length).toBeGreaterThan(0);
      expect(depths.length).toBeLessThanOrEqual(5);
      expect(depths).toEqual([...depths].sort((a, b) => a - b));
      await expect(falls.getByLabel('Below the peak')).toContainText(
        `The deepest fall was ${(await rows.first().locator('td:nth-child(4)').innerText()).trim()}`,
      );
    },
  );

  await demoStep(
    page,
    '2326',
    'The prices carried from an earlier day are one line that opens; a holding at its cost stays in sight',
    async () => {
      await tab('Allocation');
      const fold = region.getByText(/^\d+ prices carried from /);
      await expect(fold).toBeVisible();
      await expect(region.getByText('NOBARS.TA: no price, counted at its cost')).toBeVisible();
      const one = region.getByText(/^AAPL: price carried from /);
      await expect(one).toBeHidden();
      await fold.click();
      await expect(one).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2327',
    'A rebalancing plan with no trade says how far the portfolio is, and why there is none',
    async () => {
      await region.getByRole('radio', { name: 'Currency', exact: true }).click();
      const plan = region.getByRole('region', { name: 'Rebalancing plan' });
      await plan.getByRole('button', { name: 'Make plan' }).click();
      await expect(
        plan.getByText(/^No trade, and \w+ is at [\d.]+% against a target of 50\.00%: /),
      ).toContainText('does not convert the cash an account already has');
    },
  );

  await demoStep(
    page,
    '2328',
    'Net worth: the Planner’s tab is called Apartment there too',
    async () => {
      await tab('Net worth');
      await region
        .getByRole('combobox', { name: 'Apartment' })
        .selectOption('The Planner’s Apartment tab');
      await expect(
        region.getByRole('table', { name: 'Net worth today' }).getByText('Mortgage balance'),
      ).toBeVisible();
    },
  );
});

test('the second folder’s backups, encrypted (DH1)', async ({ page }) => {
  const second = mkdtempSync(join(tmpdir(), 'chartlab-second-'));
  try {
    // A copy from before there was a password, as the second folder of an older version holds.
    const made = (await (await page.request.post('/api/backups')).json()) as {
      folder: string;
      backups: { kind: string; name: string }[];
    };
    const today = made.backups.find((b) => b.kind === 'app')?.name ?? '';
    const yesterday = new Date(Date.now() - 86_400_000).toISOString().slice(0, 10);
    const old = today.replace(/\d{8}/, yesterday.replaceAll('-', ''));
    copyFileSync(join(made.folder, today), join(second, old));

    await page.getByRole('button', { name: 'Settings', exact: true }).click();
    const settings = page.getByRole('dialog', { name: 'Settings' });
    await settings.getByRole('tab', { name: 'Storage' }).click();
    const backups = settings.getByRole('group', { name: 'Backups' });

    await demoStep(
      page,
      '2331',
      'Settings › Storage: the second folder says that its copies are encrypted, and that an older one is not',
      async () => {
        const folder = settings.getByLabel('Second backup folder');
        await folder.fill(second);
        await folder.press('Enter');
        await settings.getByRole('button', { name: 'Back up now' }).click();
        await expect(backups).toContainText(', encrypted');
        await expect(backups).toContainText('An older copy in the second folder is not encrypted.');
      },
    );

    await demoStep(
      page,
      '2332',
      'Encrypt the old copies: each is deleted only once its encrypted one was opened',
      async () => {
        await settings.getByRole('button', { name: 'Encrypt the old copies' }).click();
        await expect(backups).not.toContainText('older copy');
        const files = readdirSync(second);
        expect(files).toContain(`${old}.enc`);
        expect(files.every((name) => name.endsWith('.enc'))).toBe(true);
        for (const name of files) {
          expect(readFileSync(join(second, name)).includes('SQLite format')).toBe(false);
        }
      },
    );

    await demoStep(
      page,
      '2333',
      'Settings › Keys & privacy: the backup password is set, and is not shown',
      async () => {
        await settings.getByRole('tab', { name: 'Keys & privacy' }).click();
        await expect(settings.getByText('Backup password')).toBeVisible();
        await expect(settings).not.toContainText('made-up-for-the-tests');
      },
    );
  } finally {
    const { settings, revision } = (await (await page.request.get('/api/settings')).json()) as {
      settings: { storage: { backup_dir: string | null } };
      revision: number;
    };
    settings.storage.backup_dir = null;
    await page.request.put('/api/settings', { data: { settings, revision } });
    rmSync(second, { recursive: true, force: true });
  }
});

test('a page opened first brings no chart, and asks for it when it needs it (DH2)', async ({
  page,
}) => {
  const bars: string[] = [];
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/bars')) bars.push(r.url());
  });
  const charts = page.locator('#chart-main canvas');
  await page.goto('about:blank');
  bars.length = 0;

  await demoStep(
    page,
    '2337',
    'The calendar opened first loads no chart under it; the chart comes with its first visit and stays',
    async () => {
      await page.goto('/#/calendar');
      await expect(page.getByRole('region', { name: 'Calendar', exact: true })).toBeVisible();
      await page.waitForLoadState('networkidle');
      expect(bars).toEqual([]);
      await expect(charts).toHaveCount(0);
      await page.keyboard.press('Alt+Shift+1');
      await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d\d/);
      const once = bars.length;
      await page.goBack();
      await page.goForward();
      await expect(charts.first()).toBeVisible();
      expect(bars).toHaveLength(once);
    },
  );

  await demoStep(
    page,
    '2338',
    'On a page, Create alert… still knows the chart’s last price: the chart loads for it',
    async () => {
      await page.goto('about:blank');
      await page.goto('/#/calendar');
      await expect(page.getByRole('region', { name: 'Calendar', exact: true })).toBeVisible();
      await page.keyboard.press('Control+k');
      await page.keyboard.type('Create alert');
      await page.getByRole('option', { name: 'Create alert…' }).click();
      const level = page.getByRole('dialog', { name: /Create alert/ }).getByRole('spinbutton');
      await expect(level.first()).toHaveValue(/^\d+\.\d\d$/);
    },
  );
});

test('Tel Aviv’s days off, the US releases, and prices from a file (DH3)', async ({ page }) => {
  await page.goto('/#/calendar');
  const calendar = page.getByRole('region', { name: 'Calendar', exact: true });
  // March 2027, from whatever month it is.
  const step = new Date() < new Date('2027-03-01') ? 'Next month' : 'Previous month';
  const march = calendar.getByText('Mar 2027', { exact: true });

  await demoStep(
    page,
    '2341',
    'Calendar, March 2027: Tel Aviv’s Purim beside New York’s Good Friday, and the US releases with their time and source',
    async () => {
      while (!(await march.isVisible())) await calendar.getByRole('button', { name: step }).click();
      const day = (n: string) =>
        calendar.getByRole('cell').filter({ has: page.getByText(n, { exact: true }) });
      await expect(day('23')).toContainText('Tel Aviv closed: Purim');
      await expect(day('26')).toContainText('Market closed: Good Friday');
      await expect(day('17')).toContainText('Fed rate decision, 14:00 NY');
      await expect(day('10').first()).toContainText('US CPI, 08:30 NY');
      await expect(
        calendar.getByRole('button', { name: /^US jobs report.*BLS, read/ }).first(),
      ).toBeVisible();
    },
  );

  await demoStep(page, '2342', 'One filter, US macro, hides the five releases', async () => {
    await calendar.getByRole('checkbox', { name: 'US macro' }).uncheck();
    await expect(calendar.getByText('US CPI', { exact: false })).toHaveCount(0);
    await expect(calendar.getByText('Tel Aviv closed: Purim')).toBeVisible();
    await calendar.getByRole('checkbox', { name: 'US macro' }).check();
  });

  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Bank', currency: 'ILS', kind: 'brokerage' },
  });
  const { id } = (await made.json()) as { id: number };
  const bought = await page.request.post('/api/ledger/transactions', {
    data: {
      account_id: id,
      kind: 'buy',
      currency: 'ILS',
      symbol: 'MYFUND',
      units: 100,
      price: 120,
      day: '2026-01-05',
    },
  });
  expect(bought.ok(), await bought.text()).toBe(true);

  await demoStep(
    page,
    '2343',
    'Portfolio: a fund with no bars takes its prices from a file in agorot, after a look at each, and Undo takes them back',
    async () => {
      await page.goto('/#/portfolio');
      await reload(page);
      const region = portfolio(page);
      await region.getByRole('button', { name: 'Prices of MYFUND' }).first().click();
      const dialog = page.getByRole('dialog', { name: 'Prices of MYFUND' });
      await dialog.getByRole('button', { name: 'From a CSV file…' }).click();
      await dialog.getByLabel(/^CSV file/).setInputFiles({
        name: 'fund.csv',
        mimeType: 'text/csv',
        buffer: Buffer.from(
          'תאריך,שער\n31/10/2026,"12,840.5"\n30/11/2026,"13,012.0"\n31/11/2026,1\n',
        ),
      });
      await expect(dialog.getByRole('status')).toContainText('Is the file in agorot?');
      await expect(dialog).toContainText('2 new, 0 that replace a price of the same day');
      await expect(dialog).toContainText("Skipped: '31/11/2026' is not a date");
      const save = dialog.getByRole('button', { name: 'Save 2 prices' });
      await expect(save).toBeDisabled();
      await dialog.getByRole('radio', { name: 'Agorot' }).check();
      await expect(dialog.getByRole('cell', { name: /^₪130\.12/ })).toBeVisible();
      await save.click();
      const kept = dialog.getByRole('table', { name: 'Prices of MYFUND' });
      await expect(kept.getByRole('row')).toHaveCount(3);
      await page.getByRole('button', { name: 'Undo' }).click();
      await expect(kept).toHaveCount(0);
    },
  );
});

test('the whole net worth: assets, loans and what it is made of (DH4)', async ({ page }) => {
  await seedLedger(page);
  await page.goto('/#/portfolio/net-worth');
  await reload(page);
  const region = portfolio(page);
  const today = region.getByRole('table', { name: 'Net worth today' });
  const amount = async (name: RegExp) =>
    Number(
      (await today.getByRole('row', { name }).getByRole('cell').innerText())
        .replace('−', '-')
        .replace(/[₪,]/g, ''),
    );
  const before = await amount(/^Net worth/);
  const dialog = page.getByRole('dialog');

  await demoStep(
    page,
    '2346',
    'Net worth: a car worth ₪80,000 at the start of the year that loses 12% a year',
    async () => {
      await region.getByRole('button', { name: 'Add an asset' }).click();
      await dialog.getByRole('textbox', { name: 'Name' }).fill('Car');
      await dialog.getByRole('combobox', { name: 'Kind' }).selectOption('Vehicles');
      await dialog.getByRole('spinbutton', { name: /^Change a year/ }).fill('-12');
      await dialog.getByRole('textbox', { name: 'Day of row 1' }).fill('01/01/2026');
      await dialog.getByRole('spinbutton', { name: 'Value (₪), row 1' }).fill('80000');
      await dialog.getByRole('button', { name: 'Save asset' }).click();
      await expect(dialog).toHaveCount(0);
      const car = await amount(/^Vehicles/);
      expect(car).toBeGreaterThan(50_000);
      expect(car).toBeLessThan(80_000);
      expect(await amount(/^Net worth/)).toBeCloseTo(before + car, 0);
    },
  );

  const loans = region.getByRole('table', { name: 'Loans' });
  await demoStep(
    page,
    '2347',
    'A loan of ₪100,000 for 5 years at 6%: its balance comes down each month, and the net worth has it',
    async () => {
      await region.getByRole('button', { name: 'Add a loan' }).click();
      await dialog.getByRole('textbox', { name: 'Name' }).fill('Bank loan');
      await dialog.getByRole('textbox', { name: 'Taken on', exact: true }).fill('01/01/2026');
      await dialog.getByRole('spinbutton', { name: 'Amount (₪)' }).fill('100000');
      await dialog.getByRole('spinbutton', { name: 'Months' }).fill('60');
      await dialog.getByRole('spinbutton', { name: 'Rate a year (%)' }).fill('6');
      await dialog.getByRole('button', { name: 'Save loan' }).click();
      await expect(loans.getByRole('row', { name: /^Bank loan/ })).toContainText('₪1,933.28');
      expect(await amount(/^Loans/)).toBeGreaterThan(-100_000);
    },
  );

  await demoStep(
    page,
    '2348',
    'The bank says ₪70,000 today: it takes the place of the computed balance, and the payment follows it',
    async () => {
      await region.getByRole('button', { name: 'Edit Bank loan' }).click();
      await dialog.getByRole('button', { name: 'Add a day' }).click();
      await dialog.getByRole('spinbutton', { name: 'Balance (₪), row 1' }).fill('70000');
      await dialog.getByRole('button', { name: 'Save loan' }).click();
      await expect(loans.getByRole('row', { name: /^Bank loan/ })).toContainText('₪70,000.00');
      expect(await amount(/^Loans/)).toBe(-70_000);
    },
  );

  await demoStep(
    page,
    '2349',
    'What it is made of: each part by day, what is owed under the line of 0, and the change since the year began',
    async () => {
      const chart = region.getByRole('region', { name: 'Net worth chart' });
      await chart.scrollIntoViewIfNeeded();
      const picture = chart.getByRole('img', { name: /^Net worth by its parts/ });
      await picture.hover();
      await expect(chart).toContainText(/Net worth −?₪[\d,.]+ · Portfolio/);
      const parts = chart.getByRole('table', { name: 'Net worth by its parts' });
      await expect(parts.getByRole('row', { name: /^Loans/ })).toContainText('−₪70,000.00');
    },
  );

  await demoStep(
    page,
    '2350',
    'The Planner’s apartment with the mortgage’s balance from the bank, here and in Stress',
    async () => {
      const choice = 'The Planner’s Apartment tab';
      await region.getByRole('combobox', { name: 'Apartment' }).selectOption(choice);
      await region.getByRole('button', { name: /^Mortgage balance from the bank/ }).click();
      await dialog.getByRole('button', { name: 'Add a day' }).click();
      await dialog.getByRole('spinbutton', { name: 'Balance (₪), row 1' }).fill('123456');
      await dialog.getByRole('button', { name: 'Save balances' }).click();
      await expect(today.getByRole('row', { name: /^Mortgage/ })).toContainText('−₪123,456.00');
      await region.getByRole('tab', { name: 'Stress' }).click();
      await region.getByRole('combobox', { name: 'Apartment' }).selectOption(choice);
      const after = region.getByRole('table', { name: 'Net worth after' });
      await after.scrollIntoViewIfNeeded();
      await expect(after.getByRole('row', { name: /^Today/ })).toContainText('−₪123,456.00');
      await expect(
        after.getByRole('columnheader', { name: 'Other assets less loans' }),
      ).toBeVisible();
    },
  );
});

test('the allocation over time and the income by month (DH5)', async ({ page }) => {
  const account_id = await seedLedger(page);
  await seedIncome(page, account_id);
  await page.goto('/#/portfolio/allocation');
  await reload(page);
  const region = portfolio(page);
  const over = region.getByRole('region', { name: 'Allocation over time' });

  await demoStep(
    page,
    '2354',
    'Allocation over time: each holding’s share of every day, and what changed since the year began; then the same in shekels',
    async () => {
      const table = over.getByRole('table', { name: /^Since the year began/ });
      await expect(table.getByRole('row', { name: /^SPY/ })).toContainText('%');
      await over.scrollIntoViewIfNeeded();
      await over.getByRole('img').hover();
      await expect(over).toContainText(/\d+\/\d+\/\d+ · .*SPY [\d.]+%/);
      // The last day is the table's above.
      const today = region.getByRole('table', { name: 'Allocation by holding', exact: true });
      const weight = await today
        .getByRole('row', { name: /^SPY/ })
        .getByRole('cell')
        .nth(1)
        .innerText();
      await expect(table.getByRole('row', { name: /^SPY/ }).getByRole('cell').nth(1)).toHaveText(
        weight,
      );
      await over.getByRole('radio', { name: 'Shekels' }).click();
      await expect(table.getByRole('row', { name: /^SPY/ })).toContainText('₪');
    },
  );

  await demoStep(
    page,
    '2355',
    'By currency, the chart follows the table: how much of the money was in dollars',
    async () => {
      await region.getByRole('radio', { name: 'Currency' }).click();
      await over.getByRole('radio', { name: 'Percent' }).click();
      const table = over.getByRole('table', { name: 'Since the year began, by currency' });
      await expect(table.getByRole('row', { name: /^USD/ })).toContainText('%');
    },
  );

  await demoStep(
    page,
    '2356',
    'Income & tax: the dividends and the interest by month, the tax withheld on top, the average month as a line; then by year',
    async () => {
      await region.getByRole('tab', { name: 'Income & tax' }).click();
      const chart = region.getByRole('region', { name: 'Income over time' });
      await expect(chart.locator('[data-bar="2026-06"] rect')).toHaveCount(2);
      await expect(chart).toContainText('Average month of the last 12');
      await chart.scrollIntoViewIfNeeded();
      await chart.locator('[data-bar="2026-06"] rect').first().hover();
      await expect(chart).toContainText(
        /06\/2026 · Received ₪[\d,.]+ \(dividends .* interest ₪76.50\)/,
      );
      await chart.getByRole('radio', { name: 'Year' }).click();
      await expect(chart.locator('[data-bar="2025"] rect')).toHaveCount(2);
    },
  );
});

test('Today as a home page: the portfolio, what is ahead and the goals, in your order (DH6)', async ({
  page,
}) => {
  await freshStart(page);
  await seedLedger(page);
  await seedEmployer(page);
  await reload(page);
  await page.goto('/#/portfolio');
  const headline = portfolio(page).getByRole('region', { name: 'Portfolio value' });
  const value = (await headline.locator('dd').first().innerText()).split('\n')[0]?.trim() ?? '';
  expect(value).toMatch(/^₪[\d,]+\.\d\d$/);
  await portfolio(page).getByRole('tab', { name: 'Goals', exact: true }).click();
  const odds = await portfolio(page)
    .getByRole('table', { name: /^Odds of / })
    .getByRole('row', { name: /^By history/ })
    .getByRole('cell')
    .nth(1)
    .innerText();
  await page.goto('/#/today');
  const today = page.getByRole('region', { name: 'Today', exact: true });
  const cards = today.getByRole('group');

  await demoStep(
    page,
    '2359',
    'Today opens with what you have: the portfolio’s value and chart, what is ahead, and each goal’s odds',
    async () => {
      const card = cards.filter({ has: page.getByRole('radio', { name: 'Growth' }) });
      await expect(card).toContainText(value);
      await expect(
        card.getByRole('img', { name: /Value \(ILS\) ended at .* Put in at/ }),
      ).toBeVisible();
      await card.getByRole('radio', { name: 'Growth' }).click();
      await card.getByRole('radio', { name: 'All' }).click();
      await expect(card.getByRole('img', { name: /Portfolio ended at/ })).toBeVisible();
      await expect(today.getByRole('group', { name: /^Coming up/ })).toBeVisible();
      await expect(today.getByRole('group', { name: 'Goals' })).toContainText(odds);
    },
  );

  await demoStep(
    page,
    '2360',
    'Customize: Goals moves to the top, Movers goes; a second window and F5 have the same',
    async () => {
      await today.getByRole('button', { name: 'Customize' }).click();
      const dialog = page.getByRole('dialog', { name: 'Customize Today' });
      await dialog.getByRole('button', { name: 'Move Goals up' }).click();
      await dialog.getByRole('button', { name: 'Move Goals up' }).click();
      await dialog.getByRole('checkbox', { name: 'Movers' }).uncheck();
      await dialog.getByRole('button', { name: 'Done' }).click();
      await expect(cards.first()).toHaveAccessibleName('Goals');
      await expect(today.getByRole('group', { name: /^Movers/ })).toHaveCount(0);
      await expect(today).not.toContainText('Movers');
      await page.reload();
      const other = await page.context().newPage();
      await other.goto('/#/today');
      for (const window of [other, page]) {
        const there = window.getByRole('region', { name: 'Today', exact: true });
        await expect(there.getByRole('group').first()).toHaveAccessibleName('Goals');
        await expect(there.getByRole('group', { name: /^Movers/ })).toHaveCount(0);
        // The chart's choice too.
        await expect(there.getByRole('radio', { name: 'Growth' })).toBeChecked();
      }
      await other.close();
    },
  );

  await demoStep(
    page,
    '2361',
    'Hide amounts: the new cards hide their shekels and keep the odds and the growth; Reset puts the cards back',
    async () => {
      await page.getByRole('button', { name: 'Hide amounts' }).click();
      await expect(today).not.toContainText('₪');
      await expect(today.getByRole('group', { name: 'Goals' })).toContainText(odds);
      await expect(today.getByRole('img', { name: /Portfolio ended at \d/ })).toBeVisible();
      await page.getByRole('button', { name: 'Hide amounts' }).click();
      await today.getByRole('button', { name: 'Customize' }).click();
      const dialog = page.getByRole('dialog', { name: 'Customize Today' });
      await dialog.getByRole('button', { name: 'Reset the cards' }).click();
      await dialog.getByRole('button', { name: 'Done' }).click();
      await expect(cards.first()).toHaveAccessibleName(/^Portfolio/);
      await expect(today.getByRole('group', { name: /^Movers/ })).toBeVisible();
    },
  );
});

/** Picks `symbol` in the search of `window`. */
async function chartSymbol(window: Page, symbol: string): Promise<void> {
  await window.getByRole('button', { name: /^Symbol search/ }).click();
  await window.keyboard.type(symbol);
  await window
    .getByRole('option', { name: new RegExp(`^${symbol}\\b`) })
    .first()
    .click();
}

/** Runs the first command of Ctrl+K on `text`, which opens another window. */
async function openWindow(page: Page, text: string): Promise<Page> {
  await page.keyboard.press('Control+k');
  await page.keyboard.type(text);
  const opened = page.context().waitForEvent('page');
  await page.keyboard.press('Enter');
  return opened;
}

test('a chart on another screen follows the main window’s symbol, in its own look (DH7)', async ({
  page,
}) => {
  await freshStart(page);
  const legend = (window: Page) => window.getByLabel('Price legend');
  let second: Page = page;

  await demoStep(
    page,
    '2364',
    'Ctrl+K › Open a chart that follows this one: another window, and a symbol picked here comes there too',
    async () => {
      second = await openWindow(page, 'follows this one');
      await expect(legend(second)).toContainText('Apple Inc.');
      const follow = second.getByRole('button', { name: 'Follow the main window' });
      await expect(follow).toHaveText(/Following/);
      await chartSymbol(page, 'NVDA');
      await expect(legend(page)).toContainText('NVIDIA');
      await expect(legend(second)).toContainText('NVIDIA');
    },
  );

  await demoStep(
    page,
    '2365',
    'Its look is its own: weekly bars there, daily here, and both stay after F5',
    async () => {
      await second.getByRole('button', { name: '1 week', exact: true }).click();
      await expect(legend(second)).toContainText('1W');
      await expect(legend(page)).toContainText('1D');
      await second.waitForTimeout(1500); // both windows save their layouts
      for (const window of [second, page]) await window.reload();
      await expect(legend(second)).toContainText('NVIDIA');
      await expect(legend(second)).toContainText('1W');
      await expect(legend(page)).toContainText('1D');
      await expect(second.getByRole('button', { name: 'Follow the main window' })).toHaveText(
        /Following/,
      );
    },
  );

  await demoStep(
    page,
    '2366',
    'A symbol picked in the second window stops it, and the main one stays; a click follows again',
    async () => {
      const follow = second.getByRole('button', { name: 'Follow the main window' });
      await chartSymbol(second, 'MSFT');
      await expect(follow).toHaveText(/Not following/);
      await expect(legend(second)).toContainText('Microsoft');
      await expect(legend(page)).toContainText('NVIDIA');
      await follow.click();
      await expect(legend(second)).toContainText('NVIDIA');
    },
  );

  await demoStep(
    page,
    '2367',
    'A page on the second screen: a symbol clicked there goes to the main window’s chart, and the page stays',
    async () => {
      const markets = await openWindow(page, 'markets in a new window');
      const region = markets.getByRole('region', { name: 'Markets' });
      await region.getByRole('button', { name: /^MSFT/ }).first().click();
      await expect(legend(page)).toContainText('Microsoft');
      await expect(legend(second)).toContainText('Microsoft');
      await expect(region).toBeVisible();
      await expect(markets.getByText('MSFT sent to the main window’s chart')).toBeVisible();
      await markets.close();
    },
  );
  await second.close();
});

test('a page of what works in the background, and a month of the portfolio on paper (DH8)', async ({
  page,
}) => {
  await seedLedger(page);
  await reload(page);
  const status = page.getByRole('region', { name: 'Status', exact: true });

  await demoStep(
    page,
    '2369',
    'The dot in the top bar opens Status: each background service with its state, and where it is set',
    async () => {
      await page
        .getByRole('button', { name: 'Open the status of the background services' })
        .click();
      await expect(status.getByText(/^Every background service works/)).toBeVisible();
      const always = status.getByRole('group', { name: 'All the time' });
      await expect(always.getByRole('listitem')).toHaveCount(9);
      await always.getByRole('button', { name: 'Open Settings › Storage' }).click();
      const settings = page.getByRole('dialog', { name: 'Settings' });
      await expect(settings.getByRole('button', { name: 'Back up now' })).toBeVisible();
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '2370',
    'A service that fails (here the test makes News fail): the dot is amber with a count, and the page says why and what to do',
    async () => {
      await page.route('**/api/health', async (route) => {
        const body = (await (await route.fetch()).json()) as object;
        await route.fulfill({ json: { ...body, attention: 1 } });
      });
      await page.route('**/api/status', async (route) => {
        const body = (await (await route.fetch()).json()) as { services: { id: string }[] };
        const failed = {
          state: 'failed',
          detail: '',
          error: 'The connection timed out',
          help: 'It tries again by itself. If it goes on, check the internet connection',
          since: Date.now() / 1000 - 1200,
        };
        const services = body.services.map((s) => (s.id === 'news' ? { ...s, ...failed } : s));
        await route.fulfill({ json: { ...body, attention: 1, services } });
      });
      await expect(
        page.getByRole('button', { name: /^1 background service needs attention/ }),
      ).toBeVisible({ timeout: 15_000 });
      const bad = status.getByRole('group', { name: 'Needs attention' });
      await expect(bad.getByText('The connection timed out')).toBeVisible({ timeout: 15_000 });
      await expect(bad.getByText(/check the internet connection/)).toBeVisible();
      await page.unrouteAll({ behavior: 'ignoreErrors' });
    },
  );

  await demoStep(
    page,
    '2371',
    'Portfolio › Monthly report: a month, the parts ticked, and Print; the ticks are there the next time',
    async () => {
      await page
        .getByRole('navigation', { name: 'Views' })
        .getByRole('button', { name: 'Chart' })
        .click();
      await openTab(page, 'Portfolio');
      const open = portfolio(page).getByRole('button', { name: 'Monthly report' });
      await open.click();
      const dialog = page.getByRole('dialog', { name: 'Monthly report' });
      await dialog.getByLabel('Month').selectOption('2026-01');
      await dialog.getByRole('checkbox', { name: 'Goals' }).uncheck();
      await page.evaluate(() => {
        window.print = () => {
          document.body.dataset['printed'] = 'yes';
        };
      });
      await dialog.getByRole('button', { name: 'Print', exact: true }).click();
      await expect(page.locator('body')).toHaveAttribute('data-printed', 'yes');
      const sheet = page.locator('article[aria-label="Monthly report"]');
      await expect(sheet.locator('h1')).toHaveText('January 2026 · every real account');
      await expect(sheet.locator('table[aria-label="Transactions"] tbody tr')).toHaveCount(4);
      await page.evaluate(() => {
        window.dispatchEvent(new Event('afterprint'));
      });
      await expect(sheet).toHaveCount(0);
      await page.keyboard.press('Escape');
      await open.click();
      await expect(dialog.getByRole('checkbox', { name: 'Goals' })).not.toBeChecked();
      await dialog.getByRole('checkbox', { name: 'Goals' }).check(); // as it was
    },
  );
});

test('two windows that keep up with each other (DH9)', async ({ page }) => {
  await seedLedger(page);
  await reload(page);
  const other = await openWindow(page, 'portfolio in a new window');
  const total = (window: Page) =>
    portfolio(window).getByRole('region', { name: 'Portfolio value' });
  await openTab(page, 'Portfolio');
  await expect(total(other)).toContainText(/₪\d/);

  await demoStep(
    page,
    '2376',
    'Hide amounts here: the portfolio’s window on the other screen hides them at once, and shows them again',
    async () => {
      const hide = page.getByRole('button', { name: 'Hide amounts', exact: true });
      await hide.click();
      await expect(total(other)).toContainText('••••');
      await hide.click();
      await expect(total(other)).toContainText(/₪\d/);
    },
  );

  await demoStep(
    page,
    '2377',
    'A deposit typed in one window is in the value of the other, with no reload',
    async () => {
      const before = await total(page).innerText();
      await portfolio(other).getByRole('button', { name: 'Add transaction' }).click();
      const dialog = other.getByRole('dialog', { name: 'Add transaction' });
      await dialog.getByRole('combobox', { name: 'Kind' }).selectOption('deposit');
      await dialog.getByRole('spinbutton', { name: 'Amount', exact: true }).fill('50000');
      await dialog.getByRole('button', { name: 'Add transaction' }).click();
      await expect(dialog).toBeHidden();
      await expect.poll(() => total(page).innerText()).not.toBe(before);
      expect(await total(page).innerText()).toBe(await total(other).innerText());
    },
  );
  await other.close();
});

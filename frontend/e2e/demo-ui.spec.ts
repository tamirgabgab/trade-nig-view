import { expect, test } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';

/**
 * Phase UI's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos UI` records it. UI1 (ADR 0255): 2041 to 2048. UI2 (ADR 0256): 2052 to
 * 2059.
 */

// The ledger's day is Israel's: the browser's is too, at every hour of the run.
test.use({ timezoneId: 'Asia/Jerusalem' });

test.afterEach(async ({ page }, info) => {
  await clearLedger(page); // the e2e backend is shared by every spec
  await saveDemo({ page }, info);
});

const STALE = 'The inputs changed since this run.';

test('a plan changed and run again', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Market' }).click();
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  const amount = market.getByLabel('Deposit amount 1');
  const net = market.getByText('Net value on 02/01/2025').locator('..');
  const change = net.locator('dd').nth(1);

  await demoStep(
    page,
    '2041',
    'Planner › Market: the account along the plan, its value, what was deposited and the value in real shekels',
    async () => {
      await market.getByRole('button', { name: 'Run', exact: true }).click();
      const chart = market.getByRole('img', { name: /^The account along the plan: / });
      await expect(chart).toHaveAccessibleName(/Value, Deposited and Value, real$/);
      await expect(chart.locator('polyline')).toHaveCount(3);
      await chart.scrollIntoViewIfNeeded();
      const box = await chart.boundingBox();
      if (box === null) throw new Error('no chart');
      await page.mouse.move(box.x + box.width * 0.4, box.y + box.height / 2);
      await expect(market.locator('figcaption').first()).toContainText(
        /^\d{2}\/\d{2}\/\d{4} · Value ₪[\d,.]+ · Deposited ₪[\d,.]+ · Value, real ₪[\d,.]+/,
      );
    },
  );

  await demoStep(
    page,
    '2042',
    'Change the first deposit: the results are dimmed under a line that says so, until the value is back',
    async () => {
      await amount.fill('20000');
      await amount.blur();
      await expect(market.getByText(STALE)).toBeVisible();
      await expect(market.locator('[data-stale]')).toHaveCSS('opacity', '0.7');
      await amount.fill('10000');
      await amount.blur();
      await expect(market.getByText(STALE)).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2043',
    'Ctrl+Enter in the field runs it: under each headline number, its difference from the previous run',
    async () => {
      await amount.fill('20000');
      await page.keyboard.press('Control+Enter');
      await expect(market.getByText(/the difference from the previous run/)).toBeVisible();
      await expect(change).toHaveText(/^\+₪[\d,]+\.\d{2}$/);
      await expect(market.getByText(STALE)).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2044',
    'Keep as baseline: the next runs are set against this one, also after a reload, until Clear baseline',
    async () => {
      await market.getByRole('button', { name: 'Keep as baseline' }).click();
      await expect(market.getByText(/^This run is the baseline, kept on /)).toBeVisible();
      await amount.fill('10000');
      await page.keyboard.press('Control+Enter');
      await expect(change).toHaveText(/^−₪[\d,]+\.\d{2}$/);
      const before = await change.innerText();
      await reload(page);
      await market.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(market.getByText(/the difference from the baseline kept on /)).toBeVisible();
      await expect(change).toHaveText(before);
      await market.getByRole('button', { name: 'Clear baseline' }).click();
      await expect(change).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2045',
    'The deposits, a row a year with its sums; a year opens to its deposits, and the CSV keeps every one',
    async () => {
      const table = market.getByRole('table', { name: 'Deposits' });
      await expect(table.locator('tbody tr')).toHaveCount(10);
      await table.getByRole('button', { name: '2016' }).click();
      await expect(table.locator('tbody tr')).toHaveCount(22);
      await expect(market.getByRole('button', { name: 'Download CSV: deposits' })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2046',
    'Planner › Apartment: its value, the mortgage balance and the net worth if sold, from the purchase to the sale',
    async () => {
      await planner.getByRole('tab', { name: 'Apartment' }).click();
      const home = planner.getByRole('tabpanel', { name: 'Apartment' });
      await home.getByRole('button', { name: 'Run', exact: true }).click();
      const chart = home.getByRole('img', { name: /^The apartment along the plan: / });
      await expect(chart).toHaveAccessibleName(/Value, Mortgage balance and Net worth if sold$/);
      await chart.scrollIntoViewIfNeeded();
      const schedule = home.getByRole('table', { name: 'Mortgage schedule' });
      await schedule.getByRole('button').first().click();
      await expect(schedule.getByRole('button').first()).toHaveAttribute('aria-expanded', 'true');
    },
  );
});

test('a backtest whose form changed', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 90_000);
  await freshStart(page);
  await openTab(page, 'Strategy');
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });

  await demoStep(
    page,
    '2047',
    'Strategy: a click on a section in the menu marks that section, not the one above it',
    async () => {
      const menu = tab.getByRole('navigation', { name: 'Strategy sections' });
      for (const name of ['Evaluate', 'Backtest']) {
        await menu.getByRole('button', { name }).click();
        await expect(menu.getByRole('button', { name })).toHaveAttribute(
          'aria-current',
          'location',
        );
      }
    },
  );

  await demoStep(
    page,
    '2048',
    'Run backtest is the blue button; a capital changed after the run dims its results until Run again',
    async () => {
      const run = tab.getByRole('button', { name: 'Run backtest' });
      await expect(run).toHaveAttribute('data-variant', 'primary');
      await run.click();
      const panel = page.getByRole('region', { name: 'Results panel' });
      const equity = panel.getByRole('img').first();
      await expect(equity).toHaveAccessibleName(/strategy ended at/, { timeout: 30_000 });
      await tab.getByLabel('Capital').fill('50000');
      await tab.getByLabel('Capital').blur();
      const stale = panel.getByText(/^The strategy, its costs or its dates changed/);
      await expect(stale).toBeVisible();
      await panel.getByRole('button', { name: 'Run again' }).click();
      await expect(stale).toBeHidden();
      await expect(equity).toHaveAccessibleName(/strategy ended at/, { timeout: 30_000 });
    },
  );
});

/** A broker's file of two years: a deposit, twelve monthly buys, a sale and a dividend. */
const BROKER_CSV = [
  'Date,Action,Symbol,Units,Total',
  '02/01/2025,Deposit,,,20000',
  ...Array.from(
    { length: 12 },
    (_, i) => `10/${String(i + 1).padStart(2, '0')}/2025,Buy,AAPL,2,${String(400 + 10 * i)}`,
  ),
  '05/01/2026,Sell,AAPL,24,7200',
  '06/01/2026,Dividend,MSFT,,30',
].join('\n');

test('a ledger put right, and a screen to start from', async ({ page }) => {
  page.setDefaultTimeout(15_000);
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.request.post('/api/ledger/accounts', {
    data: { name: 'Broker', currency: 'USD', kind: 'brokerage' },
  });
  await openTab(page, 'Portfolio');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  const importFile = async () => {
    await region.getByRole('button', { name: 'Import CSV' }).click();
    const dialog = page.getByRole('dialog', { name: 'Import CSV' });
    await dialog.getByLabel(/CSV file/).setInputFiles({
      name: 'broker-2025.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(BROKER_CSV, 'utf8'),
    });
    await dialog
      .getByRole('combobox', { name: 'Currency of rows without one' })
      .selectOption('USD');
    return dialog;
  };
  await (await importFile()).getByRole('button', { name: 'Import 15 rows' }).click();
  const list = region.getByRole('region', { name: 'Transactions' });
  const rows = list.getByRole('table', { name: 'Transactions' }).locator('tbody tr');
  const jumps = region.getByRole('navigation', { name: 'Holdings sections' });
  // The rail's pages open from the chart.
  const toChart = () =>
    page.getByRole('navigation', { name: 'Views' }).getByRole('button', { name: 'Chart' }).click();

  await demoStep(
    page,
    '2052',
    'Holdings: a row of its sections stays at the top; a click on Transactions goes there',
    async () => {
      await jumps.getByRole('button', { name: 'Transactions' }).click();
      const heading = list.getByRole('heading', { name: 'Transactions' });
      await expect(heading).toBeFocused();
      await expect(jumps.getByRole('button', { name: 'Transactions' })).toHaveAttribute(
        'aria-current',
        'location',
      );
      // Not 1: half a pixel under the page's bar was measured once, and is not seen (docs/FLAKES.md).
      await expect(jumps).toBeInViewport({ ratio: 0.95 });
    },
  );

  await demoStep(
    page,
    '2053',
    'The transactions by year, the newest open; filtered to the buys, every year with one is open',
    async () => {
      await expect(rows).toHaveCount(4); // two years, and 2026's two
      await list.getByRole('button', { name: '2025', exact: true }).click();
      await expect(rows).toHaveCount(17);
      await list.getByRole('button', { name: '2025', exact: true }).click();
      await list.getByRole('combobox', { name: 'Kind' }).selectOption('buy');
      await expect(list.getByRole('status')).toHaveText('12 of 15 transactions');
      await expect(rows).toHaveCount(13);
    },
  );

  const bought = rows.filter({ hasText: '10/12/2025' });
  await demoStep(
    page,
    '2054',
    'The pencil opens a buy in the form: 3 units instead of 2, saved in its place and marked Edited; Undo',
    async () => {
      await list.getByRole('button', { name: 'Edit the buy of 10/12/2025' }).click();
      const form = page.getByRole('dialog', { name: 'Edit transaction' });
      await expect(form.getByRole('spinbutton', { name: 'Units' })).toHaveValue('2');
      await form.getByRole('spinbutton', { name: 'Units' }).fill('3');
      await form.getByRole('button', { name: 'Save changes' }).click();
      await expect(form).toBeHidden();
      await expect(bought).toContainText('3.00');
      await expect(bought.getByText('Edited')).toBeVisible();
      await page.getByRole('button', { name: 'Undo', exact: true }).click();
      await expect(bought).toContainText('2.00');
      await expect(bought.getByText('Edited')).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2055',
    'With 1 unit a later sale could not be: the form is refused and names that sale; 3 units are saved',
    async () => {
      await list.getByRole('button', { name: 'Edit the buy of 10/12/2025' }).click();
      const form = page.getByRole('dialog', { name: 'Edit transaction' });
      await form.getByRole('spinbutton', { name: 'Units' }).fill('1');
      await form.getByRole('button', { name: 'Save changes' }).click();
      await expect(form.getByRole('alert')).toContainText(/the ledger cannot hold .*05\/01\/2026/);
      await form.getByRole('spinbutton', { name: 'Units' }).fill('3');
      await form.getByRole('button', { name: 'Save changes' }).click();
      await expect(form).toBeHidden();
      await expect(bought.getByText('Edited')).toBeVisible();
      await list.getByRole('button', { name: 'Show all' }).click();
    },
  );

  await demoStep(
    page,
    '2056',
    'The same file again: every row is Already in the ledger, the edited one too, and none is imported',
    async () => {
      const dialog = await importFile();
      await expect(dialog.getByText('Already in the ledger')).toHaveCount(15);
      await expect(dialog.getByRole('button', { name: 'Import 0 rows' })).toBeDisabled();
      await dialog.getByRole('checkbox', { name: 'Import line 2 too' }).check();
      await expect(dialog.getByRole('button', { name: 'Import 1 rows' })).toBeEnabled();
      await page.keyboard.press('Escape');
      await expect(dialog).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2057',
    'Today: the whole file is one line with its name and account; a click opens its transactions',
    async () => {
      await toChart();
      await page.getByRole('button', { name: 'Open today' }).click();
      const block = page
        .getByRole('region', { name: 'Today' })
        .getByRole('group', { name: /^Portfolio · / });
      const line = block.getByText('Imported 15 transactions');
      await expect(block).toContainText('broker-2025.csv, Broker');
      await expect(block.getByRole('button', { name: /^Added / })).toHaveCount(0);
      await line.click();
      await expect(block.getByRole('button', { name: /^Added / })).toHaveCount(15);
    },
  );

  const screener = page.getByRole('region', { name: 'Screener' });
  await demoStep(
    page,
    '2058',
    'Screener › Start from › A dip in an uptrend: two rows filled in, yours to change, and nothing runs yet',
    async () => {
      await toChart();
      await openTab(page, 'Screener');
      await screener.getByRole('button', { name: 'A dip in an uptrend' }).click();
      await expect(screener.getByRole('group', { name: /^Row / })).toHaveCount(2);
      await expect(screener.getByRole('table', { name: 'Screen results' })).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2059',
    'Each of the four ready-made screens runs on the trading universe',
    async () => {
      const start = screener.getByRole('group', { name: 'Start from' });
      await expect(start.getByRole('button')).toHaveCount(4);
      for (const name of [
        'Near the year’s high',
        'Unusual volume',
        'A dip in an uptrend',
        'Quiet before a move',
      ]) {
        await start.getByRole('button', { name }).click();
        const ran = page.waitForResponse((r) => r.request().method() === 'POST');
        await screener.getByRole('button', { name: 'Run screen' }).click();
        expect((await ran).ok()).toBe(true);
        await expect(screener.getByText(/of \d+ symbols pass/)).toBeVisible();
        await expect(screener.getByRole('alert')).toHaveCount(0);
      }
    },
  );
});

import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab } from './fixtures.ts';
import { israelToday, taxYear } from './ledgerSeed.ts';

/**
 * Phase TX's demo: one tax year on a page (TX2), who takes its tax, what could still lower it,
 * what 31 December ends, and the last day to sell by exchange with the bank's answer (TX1).
 * `scripts/demo-videos TX` records it. It makes its own ledger and holds on any day of the year.
 */

test.afterEach(saveDemo);

/** The first amount of a text, in shekels. */
const shekels = (text: string | null) => {
  const [, minus, digits = ''] = /(−?)₪([\d,.]+)/.exec(text ?? '') ?? [];
  return Number(digits.replace(/,/g, '')) * (minus ? -1 : 1);
};

test('one tax year on a page, and the last day to sell in it (TX1, TX2)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const open = async (name: string, withheld: boolean) => {
    const made = await page.request.post('/api/ledger/accounts', {
      data: { name, currency: 'ILS', kind: 'brokerage' },
    });
    const { id } = (await made.json()) as { id: number };
    const terms = { fee_min: 0, fee_pct: 0, tax_exempt: null, tax_withheld: withheld };
    const kept = await page.request.put(`/api/ledger/accounts/${String(id)}/terms`, {
      data: terms,
    });
    expect(kept.ok()).toBe(true);
    return id;
  };
  const [bank, broker] = [await open('Bank', true), await open('Broker', false)];
  const [year, last] = [String(taxYear()), String(taxYear() - 1)];
  const usd = { currency: 'USD', day: '2025-01-06' };
  const add = async (account_id: number, row: object) => {
    const saved = await page.request.post('/api/ledger/transactions', {
      data: { account_id, ...row },
    });
    expect(saved.ok()).toBe(true);
  };
  try {
    // The bank: a gain this year, and a share far below its cost that is still held. The broker: a
    // smaller gain. And a sale of last year's last day.
    await add(bank, { kind: 'deposit', ...usd, amount: 90_000 });
    await add(bank, { kind: 'buy', ...usd, symbol: 'AAPL', units: 1_000, price: 5 });
    await add(bank, { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 3_000 });
    const sold = { kind: 'sell', ...usd, symbol: 'AAPL', price: 60 };
    await add(bank, { ...sold, units: 100, day: `${last}-12-31` });
    await add(bank, { ...sold, units: 900, day: `${year}-01-01` });
    await add(broker, { kind: 'deposit', ...usd, amount: 9_000 });
    await add(broker, { kind: 'buy', ...usd, symbol: 'SPY', units: 10, price: 100 });
    await add(broker, { ...sold, symbol: 'SPY', units: 10, price: 300, day: `${year}-01-01` });
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const tax = region.getByRole('region', { name: 'The tax year', exact: true });
    const made = tax.getByRole('table', { name: 'What was realized' });
    const takes = tax.getByRole('table', { name: "Who takes the year's tax" });
    const days = tax.getByRole('table', { name: 'The last day to sell in the year' });
    const due = made.getByRole('row', { name: /^The year's tax/ }).getByRole('cell');

    await demoStep(
      page,
      '2450',
      'Income & tax opens on this tax year: what was realized, its tax, and where the tax comes from',
      async () => {
        await expect(
          tax.getByRole('heading', { name: `The tax year ${year}, so far` }),
        ).toBeVisible();
        expect(shekels(await due.textContent())).toBeGreaterThan(0);
        await due.getByText('₪').click({ modifiers: ['Alt'] });
        const why = page.getByRole('dialog').filter({ hasText: `The tax of ${year}` });
        await expect(why.getByText(/Taxable gains/).first()).toBeVisible();
        await page.keyboard.press('Escape');
      },
    );

    await demoStep(
      page,
      '2451',
      'Who takes it: about what the bank should withhold, and apart from it what is yours to pay',
      async () => {
        const cells = (name: RegExp) =>
          takes.getByRole('row', { name }).getByRole('cell').allInnerTexts();
        const [atBank = ''] = await cells(/^Bank: withheld by the bank/);
        const [atBroker = '', , left = ''] = await cells(/^Broker: no tax withheld/);
        expect(shekels(atBank) + shekels(atBroker)).toBeCloseTo(
          shekels(await due.textContent()),
          1,
        );
        expect(left).toBe(atBroker);
      },
    );

    await demoStep(
      page,
      '2452',
      'What could still lower it is the year-end list’s own sum, from nothing to all of it',
      async () => {
        const line = tax.getByText(/holding at a loss, sold today, would take/);
        await expect(line).toBeVisible();
        const list = region.getByRole('region', { name: 'Year-end list' });
        const together = list.getByRole('status', { name: 'The checked ones together' });
        expect(shekels(await line.textContent())).toBe(shekels(await together.textContent()));
        await expect(tax.getByText(/^Doing nothing costs between ₪0\.00 and ₪/)).toBeVisible();
        await tax.getByRole('button', { name: 'See the year-end list' }).click();
        await expect(list.getByRole('heading')).toBeFocused();
      },
    );

    await demoStep(
      page,
      '2453',
      'The last day to sell by exchange; Settings › Tax keeps what your bank counts a sale by',
      async () => {
        const york = days.getByRole('row', { name: /^New York/ });
        const both = await york.getByRole('cell').allInnerTexts();
        expect(both[3]).toBe('MSFT');
        await expect(days.getByRole('row', { name: /^An Israeli mutual fund/ })).toContainText(
          'Ask your bank',
        );
        await tax.getByRole('button', { name: 'Set your bank’s answer' }).click();
        await page
          .getByRole('dialog', { name: 'Settings' })
          .getByLabel('Your bank counts a sale by')
          .selectOption('The day of the trade');
        await page.keyboard.press('Escape');
        await expect(days.getByRole('columnheader')).toHaveCount(4); // one last day, not two
        await expect(york.getByRole('cell').first()).toHaveText(both[2] ?? '');
      },
    );

    await demoStep(
      page,
      '2454',
      'With a yearly income in Settings › Tax: how much is left until the surtax',
      async () => {
        await expect(tax.getByText(/left until the surtax/)).toHaveCount(0);
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const income = page
          .getByRole('dialog', { name: 'Settings' })
          .getByLabel('Yearly income besides the portfolio');
        await income.fill('300000');
        await income.blur();
        await page.keyboard.press('Escape');
        const left = tax.getByText(/left until the surtax/);
        await expect(left).toBeVisible();
        expect(shekels(await left.textContent())).toBeLessThan(421_560);
      },
    );

    await demoStep(
      page,
      '2455',
      'A loss larger than the gains: what is left of it, filed or not, and the gain with no tax',
      async () => {
        await add(bank, {
          kind: 'sell',
          ...usd,
          symbol: 'MSFT',
          units: 20,
          price: 1,
          day: israelToday(),
        });
        await page.reload();
        await expect(tax.getByText(/^A gain of up to/)).toContainText('would add no tax');
        await expect(due).toHaveText('₪0.00');
        await expect(
          tax.getByText(`If you file a yearly return for ${year}, they go on to later gains`),
        ).toContainText('if not, they end on 31 December');
      },
    );

    await demoStep(
      page,
      '2456',
      'An earlier year is a summary, and a sale of its last day is named with the day it settled',
      async () => {
        await tax.getByRole('button', { name: 'Change your bank’s answer' }).click();
        await page
          .getByRole('dialog', { name: 'Settings' })
          .getByLabel('Your bank counts a sale by')
          .selectOption('Not known');
        await page.keyboard.press('Escape');
        await tax.getByRole('combobox', { name: 'Year' }).selectOption(last);
        await expect(tax.getByRole('heading', { name: `The tax year ${last}` })).toBeVisible();
        await expect(tax.getByText('What could still lower it')).toHaveCount(0);
        await expect(days).toHaveCount(0);
        await expect(tax.getByText(`Sold in ${last} and settled in ${year}`)).toBeVisible();
        await expect(tax.getByText(/^AAPL in Bank, sold on/)).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

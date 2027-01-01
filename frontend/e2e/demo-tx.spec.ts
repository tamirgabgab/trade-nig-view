import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab } from './fixtures.ts';
import { israelToday, taxYear } from './ledgerSeed.ts';

/**
 * Phase TX's demo: one tax year on a page (TX2), who takes its tax, what could still lower it,
 * what 31 December ends, and the last day to sell by exchange with the bank's answer (TX1); and a
 * sale today beside one on the next day that changes its tax (TX3); and the learn page that works
 * one year out by hand (TX4); and an income of its own for each year (TX5).
 * `scripts/demo-videos TX` records it. It makes its own ledger and holds on any day of the year.
 */

test.afterEach(saveDemo);

/** The first amount of a text, in shekels. */
const shekels = (text: string | null) => {
  const [, minus, digits = ''] = /(−?)₪([\d,.]+)/.exec(text ?? '') ?? [];
  return Number(digits.replace(/,/g, '')) * (minus ? -1 : 1);
};

/** An account with no fee, whose bank withholds the tax or not; its id. */
const open = async (page: Page, name: string, withheld: boolean) => {
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name, currency: 'ILS', kind: 'brokerage' },
  });
  const { id } = (await made.json()) as { id: number };
  const terms = { fee_min: 0, fee_pct: 0, tax_exempt: null, tax_withheld: withheld };
  const kept = await page.request.put(`/api/ledger/accounts/${String(id)}/terms`, { data: terms });
  expect(kept.ok()).toBe(true);
  return id;
};

const adder = (page: Page) => async (account_id: number, row: object) => {
  const saved = await page.request.post('/api/ledger/transactions', {
    data: { account_id, ...row },
  });
  expect(saved.ok()).toBe(true);
};

test('one tax year on a page, and the last day to sell in it (TX1, TX2)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const [bank, broker] = [await open(page, 'Bank', true), await open(page, 'Broker', false)];
  const [year, last] = [String(taxYear()), String(taxYear() - 1)];
  const usd = { currency: 'USD', day: '2025-01-06' };
  const add = adder(page);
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
        await expect(tax.getByText(/^Doing nothing costs at most ₪/)).toBeVisible();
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
      'With an income of this year in Settings › Tax: how much is left until the surtax',
      async () => {
        await expect(tax.getByText(/left until the surtax/)).toHaveCount(0);
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const income = page
          .getByRole('dialog', { name: 'Settings' })
          .getByLabel(`Income in ${year}`);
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
        await expect(tax.getByText(`Sold in ${last}, to settle in ${year}`)).toBeVisible();
        await expect(tax.getByText(/^AAPL in Bank, sold on/)).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});

test('a sale now, or on the next day that changes its tax (TX3)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const [bank, broker] = [await open(page, 'Bank', true), await open(page, 'Broker', false)];
  const usd = { currency: 'USD', day: '2025-01-06' };
  const add = adder(page);
  try {
    // The bank: a gain this year and a share far below its cost. The broker: a large gain held.
    await add(bank, { kind: 'deposit', ...usd, amount: 90_000 });
    await add(bank, { kind: 'buy', ...usd, symbol: 'AAPL', units: 1_000, price: 5 });
    await add(bank, { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 3_000 });
    const sold = {
      ...usd,
      symbol: 'AAPL',
      units: 1_000,
      price: 90,
      day: `${String(taxYear())}-01-01`,
    };
    await add(bank, { kind: 'sell', ...sold });
    await add(broker, { kind: 'deposit', ...usd, amount: 20_000 });
    await add(broker, { kind: 'buy', ...usd, symbol: 'SPY', units: 1_000, price: 20 });
    await page.reload();
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const tax = region.getByRole('region', { name: 'The tax year', exact: true });
    const waits = tax.getByRole('table', { name: 'Now, or wait', exact: true });
    const next = String(taxYear() + 1);
    const loss = waits.getByRole('row', { name: /^MSFT \(Bank\)/ });
    const gain = waits.getByRole('row', {
      name: new RegExp(`^SPY \\(Broker\\).*in ${next}’s tax`),
    });

    await demoStep(
      page,
      '2462',
      'A loss this year’s gains would use: what waiting for January costs, and the price it needs',
      async () => {
        await expect(loss).toContainText(`in ${next}’s tax`);
        const cells = await loss.getByRole('cell').allInnerTexts();
        expect(cells[1]).toMatch(/^−₪[\d,.]+, or ₪0\.00$/);
        expect(cells[2]).toMatch(/^\$[\d,.]+ \(\+/);
        expect(cells[3]).toMatch(/^\d+\.\d\d% of [\d,]+ periods$/);
      },
    );

    await demoStep(
      page,
      '2463',
      'Both sides of it, for the units you type: half of it has half the proceeds',
      async () => {
        await loss.getByRole('button', { name: /^Both sides of MSFT/ }).click();
        const sides = tax.getByRole('region', { name: 'Both sides of MSFT (Bank)' });
        const proceeds = sides
          .getByRole('row', { name: /^Proceeds/ })
          .getByRole('cell')
          .first();
        const whole = shekels(await proceeds.textContent());
        await expect(sides.getByRole('row', { name: /^Tax it adds/ })).toContainText('saves ₪');
        await sides.getByRole('textbox', { name: /^Units/ }).fill('10');
        await expect
          .poll(async () => shekels(await proceeds.textContent()))
          .toBeCloseTo(whole / 2, 1);
      },
    );

    await demoStep(
      page,
      '2464',
      'No tax withheld: its advance waits half a year, and the rate beside the table says what for',
      async () => {
        const rate = tax.getByRole('spinbutton', { name: 'Yearly rate for an advance put off' });
        await expect(rate).toHaveAttribute('placeholder', /\d/); // the Bank of Israel's
        await rate.fill('4');
        await rate.press('Enter');
        await expect(gain).toContainText('of interest');
        await expect(tax.getByText(/at 4\.00% a year/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '2465',
      'With another income next year in Settings › Tax: the surtax that waiting saves, and the fall it covers',
      async () => {
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        const settings = page.getByRole('dialog', { name: 'Settings' });
        for (const [label, typed] of [
          [`Income in ${taxYear()}`, '1000000'],
          [`Income in ${taxYear() + 1}`, '0'],
        ] as const) {
          const field = settings.getByLabel(label);
          await field.fill(typed);
          await field.press('Enter');
        }
        await page.keyboard.press('Escape');
        await expect(settings).toBeHidden();
        await expect(gain.getByRole('cell').nth(1)).toHaveText(/^\+₪/);
        await expect(gain.getByRole('cell').nth(2)).toHaveText(/^\$[\d,.]+ \(−/);
        await expect(tax.getByText('₪0.00 of income next year')).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page);
  }
});

test('a year that is over keeps its surtax (TX5)', async ({ page }) => {
  await freshStart(page);
  await clearLedger(page);
  const [year, last] = [taxYear(), taxYear() - 1];
  const bank = await open(page, 'Bank', true);
  const add = adder(page);
  const usd = { currency: 'USD', day: `${last}-01-06` };
  const row = { ...usd, symbol: 'AAPL', units: 1_000 };
  try {
    await add(bank, { kind: 'deposit', ...usd, amount: 5_000 });
    await add(bank, { kind: 'buy', ...row, price: 5 });
    await add(bank, { kind: 'sell', ...row, price: 60, day: `${last}-03-03` });
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const tax = region.getByRole('region', { name: 'The tax year' });
    const due = tax.getByRole('row', { name: /The year's tax/ }).getByRole('cell');
    const settings = page.getByRole('dialog', { name: 'Settings' });
    const type = async (income: number, typed: string) => {
      const field = settings.getByLabel(`Income in ${income}`);
      await field.fill(typed);
      await field.press('Enter');
      await page.keyboard.press('Escape');
      await expect(settings).toBeHidden();
    };
    let without = 0;

    await demoStep(
      page,
      '2471',
      'The tax year › last year: no income is typed for it, and its button opens Settings › Tax, where its income adds the surtax',
      async () => {
        await tax.getByRole('combobox', { name: 'Year' }).selectOption(String(last));
        await expect(tax.getByText(`no income is typed for ${last}`)).toBeVisible();
        without = shekels(await due.textContent());
        await tax.getByRole('button', { name: `Type your income of ${last}` }).click();
        await type(last, '1000000');
        await expect(tax.getByText(`the surtax, with your income of ${last}`)).toBeVisible();
        await expect.poll(async () => shekels(await due.textContent())).toBeGreaterThan(without);
      },
    );

    await demoStep(
      page,
      '2472',
      'This year takes last year’s income until it has its own, and typing it moves nothing of last year',
      async () => {
        const surtaxed = await due.textContent();
        await tax.getByRole('combobox', { name: 'Year' }).selectOption(String(year));
        await expect(
          tax.getByText(`the surtax, with your income of ${last}`).first(),
        ).toBeVisible();
        await tax.getByRole('button', { name: `Type your income of ${year}` }).click();
        await expect(settings.getByLabel(`Income in ${year}`)).toHaveAttribute(
          'placeholder',
          `As in ${last}`,
        );
        await type(year, '300000');
        await expect(
          tax.getByText(`the surtax, with your income of ${year}`).first(),
        ).toBeVisible();
        await tax.getByRole('combobox', { name: 'Year' }).selectOption(String(last));
        await expect(due).toHaveText(surtaxed ?? '');
      },
    );

    await demoStep(
      page,
      '2473',
      'An income taken off in Settings › Tax is off after the app is opened again, and so is its surtax',
      async () => {
        await region.getByRole('button', { name: 'Change tax rules' }).click();
        await expect(settings.getByLabel(`Income in ${last}`)).toHaveValue('1000000');
        const saved = page.waitForResponse(
          (r) => r.url().endsWith('/api/settings') && r.request().method() === 'PUT' && r.ok(),
        );
        await type(last, '');
        await saved;
        await page.reload();
        await tax.getByRole('combobox', { name: 'Year' }).selectOption(String(last));
        await expect(tax.getByText(`no income is typed for ${last}`)).toBeVisible();
        expect(shekels(await due.textContent())).toBe(without);
      },
    );
  } finally {
    await clearLedger(page);
  }
});

test('one tax year worked out by hand (TX4)', async ({ page }) => {
  await freshStart(page);
  await openTab(page, 'Portfolio');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  await demoStep(
    page,
    '2470',
    'From the Portfolio’s chapter of the guide, a learn page works one tax year out by hand: a sale today, and the same one in January',
    async () => {
      await region.getByRole('button', { name: 'Open its guide section' }).first().click();
      const title = 'One tax year: sell now, or in January';
      await page.getByRole('complementary').getByRole('link', { name: title }).first().click();
      const learn = page.getByRole('complementary', { name: title });
      const example = learn.getByRole('heading', { name: 'Worked example' });
      await example.scrollIntoViewIfNeeded();
      await expect(example).toBeInViewport();
      await expect(learn.getByText('Only in a yearly return').first()).toBeAttached();
    },
  );
});

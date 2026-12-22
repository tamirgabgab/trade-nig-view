import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart, openTab } from './fixtures.ts';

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
  const year = new Date().getUTCFullYear();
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
      '1737',
      'Holdings: each holding’s value, gain and tax if sold; Simulate sale shows today beside January',
      async () => {
        const cells = holdings.getByRole('row', { name: /MSFT/ }).getByRole('cell');
        await expect(cells.nth(10)).toHaveText(/^−₪/); // the loss would save tax
        await holdings.getByRole('button', { name: 'Simulate a sale of AAPL' }).click();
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
      '1738',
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
      '1739',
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
      '1740',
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
      '1741',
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

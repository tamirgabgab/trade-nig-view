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
      '1726',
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
      '1727',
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

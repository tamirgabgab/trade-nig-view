import type { Page } from '@playwright/test';

/** A broker's CSV as an Israeli bank exports it: Hebrew headers and kinds, a total with a comma. */
export const LEDGER_CSV =
  'תאריך,סוג פעולה,נייר,כמות,סכום,עמלה,מטבע\n' +
  '05/01/2026,קנייה,AAPL,10,"1,000.00",5,$\n' +
  '06/01/2026,קנייה,AAPL,5,600,0,$\n' +
  '07/01/2026,העברה פנימית,,1,1,0,$\n';

/** An account with a deposit, two buys and a sell (XY12) and a holding with no bars (XY13), through
 *  the API: its id. */
export async function seedLedger(page: Page): Promise<number> {
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
  });
  const id = ((await made.json()) as { id: number }).id;
  const rows = [
    { kind: 'deposit', currency: 'USD', amount: 5000, day: '2026-01-02' },
    {
      kind: 'buy',
      currency: 'USD',
      symbol: 'AAPL',
      units: 10,
      price: 100,
      fee: 5,
      day: '2026-01-05',
    },
    { kind: 'buy', currency: 'USD', symbol: 'AAPL', units: 5, price: 120, day: '2026-01-06' },
    {
      kind: 'sell',
      currency: 'USD',
      symbol: 'AAPL',
      units: 12,
      price: 130,
      fee: 3,
      day: '2026-01-07',
    },
    {
      kind: 'opening_lot',
      currency: 'ILS',
      symbol: 'TEVA.TA',
      units: 50,
      amount: 3000,
      day: '2025-03-02',
    },
    // XY13: a holding with no bars, valued by the prices typed for it.
    {
      kind: 'opening_lot',
      currency: 'ILS',
      symbol: 'NOBARS.TA',
      units: 10,
      amount: 1000,
      day: '2025-03-02',
    },
  ];
  for (const row of rows) {
    await page.request.post('/api/ledger/transactions', { data: { account_id: id, ...row } });
  }
  return id;
}

/** This tax year: Israel's, two hours ahead of UTC on 31 December, as the backend counts it. */
export const taxYear = () => new Date(Date.now() + 2 * 3_600_000).getUTCFullYear();

/** A gain made this year in the seeded account, and a share far below its cost: the year-end list
 *  then has a line (RM2). A page already open reads the ledger again at its next change. */
export async function seedYearEnd(page: Page, account_id: number): Promise<void> {
  const year = String(taxYear());
  const usd = { currency: 'USD', day: '2025-01-06' };
  for (const row of [
    { kind: 'deposit', ...usd, amount: 80_000 },
    { kind: 'buy', ...usd, symbol: 'SPY', units: 100, price: 100 },
    { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 1_500 },
    { kind: 'sell', ...usd, symbol: 'SPY', units: 100, price: 300, day: `${year}-01-01` },
  ]) {
    await page.request.post('/api/ledger/transactions', { data: { account_id, ...row } });
  }
}

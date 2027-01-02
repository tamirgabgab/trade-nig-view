import type { LedgerIncome, LedgerSales, LedgerTransaction } from '../api/ledger.ts';
import { expectedTable, salesTable, taxYearsTable, transactionsTable } from './ledgerTables.ts';

const accountOf = (id: number) => `Account ${String(id)}`;

describe('the portfolio’s tables as files (DP1)', () => {
  it('writes a conversion with both its amounts, and a split with its ratio', () => {
    const t = {
      account_id: 2,
      day: '2026-01-05',
      symbol: null,
      units: null,
      price: null,
      fee: 0,
      tax: 0,
      ratio: null,
      note: 'a note',
    };
    const fx = {
      kind: 'fx',
      amount: 1000.123,
      currency: 'ILS',
      to_amount: 300,
      to_currency: 'USD',
    };
    const split = {
      kind: 'split',
      symbol: 'AAPL',
      ratio: 4,
      amount: null,
      currency: 'USD',
      to_amount: null,
      to_currency: null,
    };
    const rows = [
      { ...t, ...fx },
      { ...t, ...split },
    ] as LedgerTransaction[];
    const table = transactionsTable(rows, accountOf);
    const row = (i: number) =>
      Object.fromEntries(table.headers.map((h, k) => [h, table.rows[i]?.[k]]));
    expect(row(0)).toMatchObject({
      day: '2026-01-05',
      account: 'Account 2',
      amount: 1000.123,
      currency: 'ILS',
      to_amount: 300,
      to_currency: 'USD',
    });
    expect(row(1)).toMatchObject({ kind: 'split', symbol: 'AAPL', ratio: 4, amount: null });
  });

  it('flattens a sale’s two-row header: what each side made less what was sold made', () => {
    const sale = {
      symbol: 'AAPL',
      day: '2025-01-02',
      account_id: 1,
      amount: 500,
      into: [{ symbol: 'MSFT', share: 1 }],
      back: false,
      fee: 1,
      tax: null,
      after: [
        { months: 1, sold: 0.25, into: 0.5, index: null },
        { months: 3, sold: null, into: 0.5, index: 0.1 },
      ],
      sell_when: null,
      as_written: null,
    } as LedgerSales['sales'][number];
    const { headers, rows } = salesTable([sale], 'USD', accountOf, () => 'MSFT 100.00%');
    expect(headers.slice(-4)).toEqual(['into_1m', 'into_3m', 'index_1m', 'index_3m']);
    expect(rows).toEqual([
      [
        'AAPL',
        '2025-01-02',
        'Account 1',
        500,
        'USD',
        'MSFT 100.00%',
        false,
        1,
        null,
        null,
        0.25,
        null,
        null,
        null,
      ],
    ]);
    expect(salesTable([], 'USD', accountOf, () => '').rows).toEqual([]);
  });

  it('puts the newest tax year first, and a dividend’s days as they are', () => {
    const years = [{ year: 2025 }, { year: 2026 }] as LedgerIncome['years'];
    expect(taxYearsTable(years).rows.map((r) => r[0])).toEqual([2026, 2025]);
    const day = { day: '2026-02-09', pay_date: null, symbol: 'AAPL' } as unknown;
    expect(expectedTable([day] as LedgerIncome['expected']).rows[0]?.slice(0, 3)).toEqual([
      '2026-02-09',
      null,
      'AAPL',
    ]);
  });
});

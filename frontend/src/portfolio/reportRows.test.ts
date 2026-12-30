import type { LedgerAccount } from '../api/ledger.ts';
import { fit, linesOf, monthsOf, ROWS, type MonthLine } from './reportRows.ts';

const line = (kind: MonthLine['kind'], name: string, value: number): MonthLine => ({
  kind,
  name,
  account_id: null,
  value,
  total: 0,
  price: 0,
  dollar: 0,
  dividends: 0,
  fees: 0,
});
const account = (id: number, kind: LedgerAccount['kind']) =>
  ({ id, kind, name: '', currency: 'ILS' }) as LedgerAccount;

it('puts everything on paper while it fits, and cuts the transactions first', () => {
  expect(fit(20, 60, 10)).toEqual({ holdings: 20, transactions: 60 });
  expect(fit(20, 200, 10)).toEqual({ holdings: 20, transactions: ROWS - 30 });
  // Too many holdings leave the transactions ten rows.
  expect(fit(300, 200, 12)).toEqual({ holdings: ROWS - 22, transactions: 10 });
  expect(fit(300, 3, 12)).toEqual({ holdings: ROWS - 15, transactions: 3 });
});

it('orders the lines by value and never cuts the cash or the costs', () => {
  const lines = [
    line('holding', 'SOLD', 0),
    line('holding', 'SMALL', 10),
    line('fund', '', 500),
    line('holding', 'BIG', 900),
    line('cash', '', 40),
    line('costs', '', 0),
  ];
  const names = (count: number) => linesOf(lines, count).map((c) => c.name || c.kind);
  expect(names(6)).toEqual(['BIG', 'fund', 'SMALL', 'SOLD', 'cash', 'costs']);
  expect(names(4)).toEqual(['BIG', 'fund', 'cash', 'costs']);
});

it('offers the months from the first transaction, a Model portfolio’s in its own report', () => {
  const accounts = [account(1, 'brokerage'), account(2, 'model')];
  const rows = [
    { account_id: 1, day: '2026-11-03' },
    { account_id: 2, day: '2025-01-06' },
    { account_id: 1, day: '2027-03-01' }, // typed ahead
  ];
  expect(monthsOf(rows, accounts, null, '2027-01-02')).toEqual(['2027-01', '2026-12', '2026-11']);
  expect(monthsOf(rows, accounts, 2, '2025-02-01')).toEqual(['2025-02', '2025-01']);
  expect(monthsOf([], accounts, null, '2027-01-02')).toEqual([]);
});

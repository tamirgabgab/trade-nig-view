import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerKind, LedgerTransaction } from '../api/ledger.ts';
import { Transactions } from './Transactions.tsx';

const row = (id: number, day: string, kind: LedgerKind, symbol: string | null) =>
  ({
    id,
    account_id: 1,
    day,
    kind,
    currency: 'USD',
    symbol,
    units: symbol === null ? null : 1,
    price: null,
    amount: id,
    fee: 0,
    tax: 0,
    ratio: null,
    to_currency: null,
    to_amount: null,
    value_date: null,
    note: '',
    import_id: null,
    as_imported: id === 1 ? { kind: 'buy' } : null,
    warning: null,
  }) as LedgerTransaction;
/** Fifteen over three years, newest first. */
const ROWS = [
  row(15, '2026-03-01', 'deposit', null),
  ...Array.from({ length: 12 }, (_, i) => row(14 - i, '2025-06-02', 'buy', 'SPY')),
  row(2, '2024-02-01', 'sell', 'AAPL'),
  row(1, '2024-01-05', 'buy', 'AAPL'),
];

const show = (rows = ROWS) => {
  const [onEdit, onDelete] = [vi.fn(), vi.fn()];
  const screenOf = render(
    <Transactions rows={rows} accountOf={() => 'Bank'} onEdit={onEdit} onDelete={onDelete} />,
  );
  return { user: userEvent.setup(), onEdit, onDelete, ...screenOf };
};
/** Its rows of transactions: each has a Delete. */
const lines = () => screen.queryAllByRole('button', { name: /^Delete the/ }).length;
const year = (name: string) => screen.getByRole('button', { name });

test('a row a year: the newest is open, another opens with a click', async () => {
  const { user, onEdit, onDelete } = show();
  expect(year('2026')).toHaveAttribute('aria-expanded', 'true');
  expect(year('2025').closest('tr')).toHaveTextContent('2025' + '12 transactions');
  expect(lines()).toBe(1);
  await user.click(year('2024'));
  expect(lines()).toBe(3);
  await user.click(year('2026'));
  expect(lines()).toBe(2);
  expect(screen.getByText('Edited').closest('tr')).toHaveTextContent('05/01/2024');
  await user.click(screen.getByRole('button', { name: 'Edit the buy of 05/01/2024' }));
  expect(onEdit).toHaveBeenCalledWith(ROWS.at(-1));
  await user.click(screen.getByRole('button', { name: 'Delete the sell of 01/02/2024' }));
  expect(onDelete).toHaveBeenCalledWith(ROWS.at(-2));
});

test('a symbol and a kind open every year they are in, and Show all puts the years back', async () => {
  const { user, rerender } = show();
  const symbol = screen.getByRole('combobox', { name: 'Symbol' });
  const kind = screen.getByRole('combobox', { name: 'Kind' });
  expect(within(kind).getAllByRole('option')).toHaveLength(4); // all, and the kinds there are
  await user.click(year('2026')); // closed by hand: a filter opens it all the same
  await user.selectOptions(kind, 'Buy');
  expect(lines()).toBe(13);
  expect(screen.queryByRole('button', { name: '2026' })).toBeNull();
  expect(screen.getByRole('status')).toHaveTextContent('13 of 15 transactions');
  await user.click(year('2025'));
  expect(lines()).toBe(1);
  await user.selectOptions(symbol, 'AAPL');
  expect(lines()).toBe(1);
  await user.selectOptions(kind, 'Deposit');
  expect(screen.getByRole('status')).toHaveTextContent('No transaction is of both');
  await user.click(screen.getByRole('button', { name: 'Show all' }));
  expect(lines()).toBe(1);
  expect(screen.queryByRole('status')).toBeNull();
  // What another account has none of is asked no more.
  await user.selectOptions(symbol, 'AAPL');
  rerender(
    <Transactions
      rows={ROWS.slice(0, 13)}
      accountOf={() => ''}
      onEdit={vi.fn()}
      onDelete={vi.fn()}
    />,
  );
  expect(symbol).toHaveValue('');
  expect(lines()).toBe(1);
});

test('no more than a year of months is not folded', () => {
  show(ROWS.slice(3));
  expect(lines()).toBe(12);
  expect(screen.queryByRole('button', { name: '2025' })).toBeNull();
});

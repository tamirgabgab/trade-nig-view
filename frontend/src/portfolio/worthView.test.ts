import type { LedgerNetWorth } from '../api/ledger.ts';
import { bandsOf, rowsProblem, yearStart } from './worthView.ts';

it('stacks what is owned up from 0 and what is owed down from it', () => {
  const parts: LedgerNetWorth['parts'] = [
    { group: 'portfolio', values: [10, -5] }, // an overdraft on the second day
    { group: 'vehicle', values: [20, 20] },
    { group: 'mortgage', values: [-7, -7] },
    { group: 'loans', values: [-1, 0] },
  ];
  expect(bandsOf(parts, 2)).toEqual([
    { group: 'portfolio', from: [0, 0], to: [10, -5] },
    { group: 'vehicle', from: [10, 0], to: [30, 20] },
    { group: 'mortgage', from: [0, -5], to: [-7, -12] },
    { group: 'loans', from: [-7, -12], to: [-8, -12] },
  ]);
});

it('takes the last day of the year before, or the first there is', () => {
  expect(yearStart(['2025-12-30', '2025-12-31', '2026-01-01', '2026-02-01'])).toBe(1);
  expect(yearStart(['2026-01-05', '2026-02-01'])).toBe(0);
  expect(yearStart([])).toBe(0);
});

it('says why typed amounts cannot be saved', () => {
  const row = { day: '2026-01-01', amount: '5' };
  expect(rowsProblem([])).toBeNull();
  expect(rowsProblem([row, { day: '2026-01-02', amount: '0' }])).toBeNull();
  expect(rowsProblem([row, row])).toMatch(/one day/);
  for (const bad of [
    { ...row, amount: ' ' },
    { ...row, amount: '-1' },
    { ...row, day: '' },
  ])
    expect(rowsProblem([bad])).toMatch(/0 or more/);
  expect(rowsProblem([row], '2026-02-01')).toBe('01/01/2026 is before the loan was taken');
});

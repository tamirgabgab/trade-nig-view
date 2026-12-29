import type { LedgerIncome } from '../api/ledger.ts';
import { monthsOf, monthStep, yearsOf } from './incomeBars.ts';

type Months = LedgerIncome['months'];
const received = (month: string, net: number, rest: Partial<Months[number]> = {}) => ({
  month,
  gross: net,
  withheld: 0,
  net,
  interest: 0,
  interest_withheld: 0,
  ...rest,
});
const announced = (day: string, pay_date: string | null, amount_ils: number) =>
  ({ day, pay_date, amount_ils }) as LedgerIncome['expected'][number];

it('has every month from the first income to the last announced one, with the tax of both', () => {
  const bars = monthsOf(
    {
      months: [
        received('2025-11', 75, { gross: 100, withheld: 25, interest: 34, interest_withheld: 6 }),
        received('2026-01', 10),
      ],
      // One paid the month after its ex date, one with no day of payment.
      expected: [
        announced('2026-02-27', '2026-03-10', 40),
        announced('2026-02-20', null, 5),
        announced('2026-03-02', '2026-03-20', 2),
      ],
    },
    '2026-01',
  );
  expect(bars.map((b) => [b.when, b.net, b.withheld, b.announced])).toEqual([
    ['2025-11', 109, 31, 0],
    ['2025-12', 0, 0, 0],
    ['2026-01', 10, 0, 0],
    ['2026-02', 0, 0, 5],
    ['2026-03', 0, 0, 42],
  ]);
  expect(bars[0]).toMatchObject({ dividends: 75, interest: 34 });
  expect(yearsOf(bars).map((b) => [b.when, b.net, b.withheld, b.announced])).toEqual([
    ['2025', 109, 31, 0],
    ['2026', 10, 0, 47],
  ]);
});

it('ends with this month when nothing came since, and with nothing has no month', () => {
  const bars = monthsOf({ months: [received('2025-12', 1)], expected: [] }, '2026-02');
  expect(bars.map((b) => b.when)).toEqual(['2025-12', '2026-01', '2026-02']);
  expect(monthsOf({ months: [], expected: [] }, '2026-02')).toEqual([]);
});

it('averages 12 whole months, and none before there are 12 or that is not over', () => {
  const months = [received('2025-01', 120), received('2025-04', 24), received('2026-02', 1200)];
  const bars = monthsOf({ months, expected: [] }, '2026-02');
  const average = Object.fromEntries(bars.map((b) => [b.when, b.average]));
  expect(average['2025-11']).toBeNull();
  expect(average['2025-12']).toBe(12); // (120 + 24) / 12
  expect(average['2026-01']).toBe(2); // January 2025 is out
  expect(average['2026-02']).toBeNull(); // this month
});

it('names a month every so many as there is room for', () => {
  expect([0.4, 1.2, 4, 13, 90].map(monthStep)).toEqual([1, 2, 6, 24, 120]);
});

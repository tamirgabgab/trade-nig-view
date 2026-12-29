import type { LedgerIncome } from '../api/ledger.ts';

/** What came in a month or a year ('2026-03', '2026'), in shekels (DH5). */
export interface IncomeBar {
  when: string;
  /** After the tax withheld. */
  dividends: number;
  interest: number;
  net: number;
  /** From both. */
  withheld: number;
  /** Announced and not received yet, before tax. */
  announced: number;
  /** The mean month of the 12 up to it; null: fewer than 12, or a month that is not over. */
  average: number | null;
}

const YEAR = 12;
/** 'YYYY-MM' as a count of months, and back. */
const count = (month: string) => Number(month.slice(0, 4)) * YEAR + Number(month.slice(5, 7)) - 1;
const named = (n: number) =>
  `${String(Math.floor(n / YEAR))}-${String((n % YEAR) + 1).padStart(2, '0')}`;

/** Every month from the first with an income to this one, or to the last announced dividend's; a
 *  month with none is there, at 0. An announced one is on the day it is paid, or on its ex date. */
export function monthsOf(
  { months, expected }: Pick<LedgerIncome, 'months' | 'expected'>,
  today: string,
): IncomeBar[] {
  const announced = new Map<string, number>();
  for (const e of expected) {
    const month = (e.pay_date ?? e.day).slice(0, 7);
    announced.set(month, (announced.get(month) ?? 0) + e.amount_ils);
  }
  const known = [...months.map((m) => m.month), ...announced.keys()].map(count);
  if (known.length === 0) return [];
  const now = count(today);
  const from = Math.min(...known);
  const to = Math.max(...known, now);
  const received = new Map(months.map((m) => [m.month, m]));
  const bars = Array.from({ length: to - from + 1 }, (_, k): IncomeBar => {
    const when = named(from + k);
    const m = received.get(when);
    const [dividends, interest] = [m?.net ?? 0, m?.interest ?? 0];
    return {
      when,
      dividends,
      interest,
      net: dividends + interest,
      withheld: (m?.withheld ?? 0) + (m?.interest_withheld ?? 0),
      announced: announced.get(when) ?? 0,
      average: null,
    };
  });
  return bars.map((bar, k) => ({
    ...bar,
    average:
      k + 1 < YEAR || from + k >= now
        ? null
        : bars.slice(k + 1 - YEAR, k + 1).reduce((sum, b) => sum + b.net, 0) / YEAR,
  }));
}

/** The months added up by year. */
export function yearsOf(months: readonly IncomeBar[]): IncomeBar[] {
  const years = new Map<string, IncomeBar>();
  for (const m of months) {
    const when = m.when.slice(0, 4);
    const y = years.get(when);
    years.set(when, {
      when,
      dividends: (y?.dividends ?? 0) + m.dividends,
      interest: (y?.interest ?? 0) + m.interest,
      net: (y?.net ?? 0) + m.net,
      withheld: (y?.withheld ?? 0) + m.withheld,
      announced: (y?.announced ?? 0) + m.announced,
      average: null,
    });
  }
  return [...years.values()];
}

/** Every how many months one is named under the axis, so that the names have room. */
export const monthStep = (room: number) => [1, 2, 3, 6, 12, 24, 60].find((s) => s >= room) ?? 120;

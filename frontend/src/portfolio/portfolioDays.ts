import type { LedgerPerformance } from '../api/ledger.ts';
import { MS_PER_DAY, weekday } from '../components/dayReturns.ts';

/** A day of the portfolio (WV5): what it made, its deposits left out. */
export interface PortfolioDay {
  /** Days since 1970-01-01. */
  day: number;
  date: string;
  /** Time-weighted, a fraction; null: there was nothing left to return on. */
  ret: number | null;
  /** In the view's currency. */
  made: number;
  /** A fund's balance was typed on it: what it corrected is in the day. */
  balance: boolean;
}

/** A return that is written 0.00%: a fee's trickle on a day with no market is not a loss. */
const FLAT = 0.00005;
const FRIDAY = 4;

/** What the days from the index `from` to `to` returned together, by the growth. */
function grown(growth: readonly number[], from: number, to: number): number | null {
  const before = from > 0 ? (growth[from - 1] ?? 0) : 1;
  return before > 0 ? (growth[to] ?? before) / before - 1 : null;
}

/** The days up to `today` (a row typed ahead has made nothing yet), without the weekends' that
 *  did not move. */
export function portfolioDays(data: LedgerPerformance, today: string): PortfolioDay[] {
  const balances = new Set(data.anchors.filter((a) => a.anchored).map((a) => a.day));
  const out: PortfolioDay[] = [];
  data.days.forEach((date, i) => {
    if (date > today) return;
    const day = Date.parse(date) / MS_PER_DAY;
    const ret = grown(data.growth, i, i);
    const flat = ret !== null && Math.abs(ret) < FLAT;
    const balance = balances.has(date);
    if (flat && !balance && weekday(day) > FRIDAY) return;
    const inThen = (values: readonly number[]) =>
      (values[i] ?? 0) - (i > 0 ? (values[i - 1] ?? 0) : 0);
    const made = inThen(data.value) - inThen(data.invested);
    out.push({ day, date, ret: flat ? 0 : ret, made, balance });
  });
  return out;
}

/** Each month's return of `year`, January first, on its own days up to `today`; null: none. */
export function monthReturns(
  data: LedgerPerformance,
  year: number,
  today: string,
): (number | null)[] {
  return Array.from({ length: 12 }, (_, m) => {
    const month = `${String(year)}-${String(m + 1).padStart(2, '0')}`;
    const own = (d: string) => d.startsWith(month) && d <= today;
    const from = data.days.findIndex(own);
    return from < 0 ? null : grown(data.growth, from, data.days.findLastIndex(own));
  });
}

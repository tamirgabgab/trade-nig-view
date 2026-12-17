import type { ScreenColumn } from '../api/screens.ts';
import type { FormatKind } from '../components/formatNumber.ts';

/** How a screener field's kind is shown (LP9; XY4's watchlist columns too). */
export const KINDS: Record<Exclude<ScreenColumn['kind'], 'label'>, FormatKind> = {
  price: 'price',
  pct: 'percent',
  ratio: 'ratio',
  count: 'count',
  volume: 'volume',
  days: 'number',
};

type Value = number | string | null | undefined;

/** `rows` sorted by `of`: numbers by value, names by name, an empty value last either way. */
export function sortBy<T>(rows: readonly T[], of: (row: T) => Value, up: boolean): T[] {
  return [...rows].sort((a, b) => {
    const x = of(a);
    const y = of(b);
    if (x === null || x === undefined) return y === null || y === undefined ? 0 : 1;
    if (y === null || y === undefined) return -1;
    const order =
      typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return up ? order : -order;
  });
}

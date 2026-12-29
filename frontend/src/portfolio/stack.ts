export interface StackPart {
  name: string;
  /** Its colour, one for all its days. */
  ink: string;
  values: readonly number[];
  /** It is below 0 on every day it has a value: at nothing it stays on that side. */
  owed?: boolean;
}

/** Each part's band by day, one on the other: what is owned up from 0, what is owed down from it. */
export function bandsOf(parts: readonly Pick<StackPart, 'values' | 'owed'>[], days: number) {
  const up = Array<number>(days).fill(0);
  const down = Array<number>(days).fill(0);
  return parts.map(({ values, owed = false }) => {
    const from = Array<number>(days);
    const to = Array<number>(days);
    values.forEach((v, i) => {
      const side = v < 0 || owed ? down : up;
      from[i] = side[i] ?? 0;
      to[i] = (side[i] ?? 0) + v;
      side[i] = to[i];
    });
    return { from, to };
  });
}

/** The last day of the year before the last day's, or the first day there is. */
export function yearStart(days: readonly string[]): number {
  const year = (days.at(-1) ?? '').slice(0, 4);
  return Math.max(
    days.findLastIndex((d) => d < `${year}-01-01`),
    0,
  );
}

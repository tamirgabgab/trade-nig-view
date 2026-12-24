/** No more rows than a year of months: nothing to fold. */
export const FOLD_FROM = 13;

/** The rows by their calendar year, in the rows' order. */
export function byYear<T>(rows: readonly T[], dayOf: (row: T) => string): Map<string, T[]> {
  const years = new Map<string, T[]>();
  for (const row of rows) {
    const year = dayOf(row).slice(0, 4);
    const kept = years.get(year);
    if (kept === undefined) years.set(year, [row]);
    else kept.push(row);
  }
  return years;
}

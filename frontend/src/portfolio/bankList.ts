import { useMarks } from '../api/marks.ts';

/** What to ask the bank before the year's last sales (demo step 1979; DC1, ADR 0276): the page
 *  estimates each of them, and only the bank's own screen or its answer settles it. */
export const BANK_CHECKS = [
  ['fee', 'The fee Simulate sale shows is the fee the bank shows before a sale (send no order)'],
  ['tax', 'The tax it shows is the tax the bank shows it would take'],
  [
    'day',
    'The bank said by which day it reports a sale on 31 December: the trade or the settlement',
  ],
] as const;

export const bankCheckId = (year: number, check: string): string => `bank ${String(year)} ${check}`;

/** How many of `year`'s bank checks are not ticked (0 without a year, or not read yet). */
export function useBankChecksLeft(year: number | undefined): number {
  const marks = useMarks(year !== undefined).data;
  if (marks === undefined || year === undefined) return 0;
  return BANK_CHECKS.filter(([id]) => !marks.has(bankCheckId(year, id))).length;
}

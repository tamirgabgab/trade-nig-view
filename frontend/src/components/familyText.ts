import type { Schemas } from '../api/client.ts';

/** The tests on a family of strategies (QB3, ADR 0146), as the screens get them. */
export type FamilyTests = Schemas['FamilyTests'];
export type FamilyTestRow = Schemas['FamilyTestRow'];

/**
 * A member's verdict in words (never colour alone): StepM decides it, the user's answer before
 * QB3. Null: not tested (it did not run, had too few bars, or was the benchmark itself).
 */
export function familyVerdict(row: Pick<FamilyTestRow, 'survives'> | null | undefined): string {
  if (row === null || row === undefined) return 'Not tested';
  return row.survives ? 'Survives the family' : 'Does not survive the family';
}

export const BENCHMARKS: Record<FamilyTests['benchmark'], string> = {
  buy_and_hold: 'buy-and-hold',
  etf: 'the ETF',
  equal: '1/N',
};

export const METHODS: Record<FamilyTests['params']['method'], string> = {
  bh: 'Benjamini-Hochberg',
  by: 'Benjamini-Yekutieli',
};

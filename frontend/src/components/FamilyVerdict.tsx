import { familyVerdict, type FamilyTestRow } from './familyText.ts';
import { format } from './formatNumber.ts';

/**
 * One member's tests on its family (QB3, ADR 0146): StepM's verdict in words, its q-value in the
 * family and its p-value alone (statistics: 3 digits), and the Harvey-Liu-Zhu note at t above 3.
 */
export function FamilyVerdict({ row }: { row: FamilyTestRow | null | undefined }) {
  const verdict = familyVerdict(row);
  if (row === null || row === undefined) return <span>{verdict}</span>;
  return (
    <span data-digits>
      {verdict} (q {format(row.q, 'stat')}, p {format(row.p, 'stat')}
      {row.hlz ? ', t above 3' : ''})
    </span>
  );
}

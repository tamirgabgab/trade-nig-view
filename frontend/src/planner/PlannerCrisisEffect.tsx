import type { CrisisRow } from './crisisRows.ts';
import styles from './Planner.module.css';
import { PlannerTable } from './PlannerTable.tsx';

/** The worlds with a crisis first beside the same worlds without it (TY6). */
export function PlannerCrisisEffect({ crisis, rows }: { crisis: string; rows: CrisisRow[] }) {
  return (
    <>
      <h3 className={styles.heading}>With and without the crisis</h3>
      <p className={styles.note}>
        Every world starts with {crisis}, then goes on from its own first month; without it, the
        same worlds from the plan’s first day.
      </p>
      <PlannerTable
        label="With and without the crisis"
        columns={[
          ['Measure', (r: CrisisRow) => r[0]],
          ['Without the crisis', (r) => r[1]],
          ['With it first', (r) => r[2]],
        ]}
        rows={rows}
      />
    </>
  );
}

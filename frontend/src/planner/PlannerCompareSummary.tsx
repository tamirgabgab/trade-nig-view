import type { HomeForm } from '../store/plannerHomeStore.ts';
import type { OptionContents, PlannerForm, Slot } from '../store/plannerStore.ts';
import { format } from '../components/formatNumber.ts';
import { differences, optionSummary } from './compare.ts';
import styles from './Planner.module.css';

/**
 * What each option holds, a line each, and the inputs where option B's tabs differ from option
 * A's (UX7): what a comparison compares, before it runs.
 */
export function PlannerCompareSummary({
  same,
  contents,
  market,
  home,
}: {
  same: boolean;
  contents: Record<Slot, OptionContents>;
  market: Record<Slot, PlannerForm>;
  home: Record<Slot, HomeForm>;
}) {
  const differ = same ? [] : differences(market, home);
  const count =
    differ.length === 1 ? '1 input differs' : `${format(differ.length, 'count')} inputs differ`;
  return (
    <div className={styles.summary}>
      <dl>
        {(['a', 'b'] as const).map((slot) => (
          <div key={slot}>
            <dt>Option {slot.toUpperCase()}</dt>
            <dd>{optionSummary(contents[slot], market[slot], home[slot])}</dd>
          </div>
        ))}
      </dl>
      {same ? (
        <p className={styles.note}>Option B’s tabs are option A’s: no input differs.</p>
      ) : differ.length === 0 ? (
        <p className={styles.note}>No input differs between the two options’ tabs.</p>
      ) : (
        <details>
          <summary>{count}</summary>
          <div className={styles.tableFrame}>
            <table className={styles.table} aria-label="Inputs that differ">
              <thead>
                <tr>
                  <th scope="col">Input</th>
                  <th scope="col">Option A</th>
                  <th scope="col">Option B</th>
                </tr>
              </thead>
              <tbody>
                {differ.map((row) => (
                  <tr key={row.input}>
                    <td>{row.input}</td>
                    <td>{row.a}</td>
                    <td>{row.b}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  );
}

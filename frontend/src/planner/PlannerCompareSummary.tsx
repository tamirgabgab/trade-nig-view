import type { HomeForm } from '../store/plannerHomeStore.ts';
import {
  slotsOf,
  type OptionContents,
  type PlannerForm,
  type Slot,
} from '../store/plannerStore.ts';
import { format } from '../components/formatNumber.ts';
import { differences, optionSummary } from './compare.ts';
import styles from './Planner.module.css';

/**
 * What each option holds, a line each, and the inputs where the pair's second option's tabs
 * differ from its first's (UX7; A and B with two options): what a comparison compares, before it
 * runs.
 */
export function PlannerCompareSummary({
  same,
  count,
  pair,
  contents,
  market,
  home,
}: {
  same: Record<Slot, boolean>;
  count: number;
  pair: [Slot, Slot];
  contents: Record<Slot, OptionContents>;
  market: Record<Slot, PlannerForm>;
  home: Record<Slot, HomeForm>;
}) {
  // Both built from option A's forms: no input can differ.
  const shared = pair.every((slot) => slot === 'a' || same[slot]);
  const [x, y] = pair.map((slot) => slot.toUpperCase());
  const differ = shared ? [] : differences(market, home, pair);
  const differing =
    differ.length === 1 ? '1 input differs' : `${format(differ.length, 'count')} inputs differ`;
  return (
    <div className={styles.summary}>
      <dl>
        {slotsOf(count).map((slot) => (
          <div key={slot}>
            <dt>Option {slot.toUpperCase()}</dt>
            <dd>{optionSummary(contents[slot], market[slot], home[slot])}</dd>
          </div>
        ))}
      </dl>
      {shared ? (
        <p className={styles.note}>
          Option {y}’s tabs are option {x}’s: no input differs.
        </p>
      ) : differ.length === 0 ? (
        <p className={styles.note}>
          No input differs between {count === 2 ? 'the two options’' : `options ${x} and ${y}’s`}{' '}
          tabs.
        </p>
      ) : (
        <details>
          <summary>{differing}</summary>
          <div className={styles.tableFrame}>
            <table className={styles.table} aria-label="Inputs that differ">
              <thead>
                <tr>
                  <th scope="col">Input</th>
                  <th scope="col">Option {x}</th>
                  <th scope="col">Option {y}</th>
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

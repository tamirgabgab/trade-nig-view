import shell from '../components/ModalShell.module.css';
import styles from './Portfolio.module.css';
import { HOME_TAB, NO_APARTMENT } from './useApartment.ts';

/** Which apartment goes beside the real portfolio (`useApartment`). */
export function ApartmentSelect({
  choice,
  onChange,
  scenarios,
}: {
  choice: string;
  onChange: (choice: string) => void;
  scenarios: readonly { name: string }[];
}) {
  return (
    <label className={styles.field}>
      Apartment
      <select
        className={shell.input}
        value={choice}
        onChange={(e) => {
          onChange(e.target.value);
        }}
      >
        <option value={NO_APARTMENT}>None</option>
        <option value={HOME_TAB}>The Planner’s Home tab</option>
        {scenarios.map((s) => (
          <option key={s.name} value={s.name}>
            Scenario: {s.name}
          </option>
        ))}
      </select>
    </label>
  );
}

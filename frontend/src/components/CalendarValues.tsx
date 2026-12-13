import styles from './StrategyPanel.module.css';

/** Weekdays or months by name (1-based values; a screener's regime from -1, its sector from 0:
 *  `first`): one of them, or a set of them for `in`. */
export function CalendarValues({
  names,
  values,
  multi,
  label,
  onChange,
  first = 1,
}: {
  names: readonly string[];
  values: number[];
  multi: boolean;
  label: string;
  onChange: (values: number[]) => void;
  first?: number;
}) {
  if (!multi) {
    return (
      <select
        className={styles.cell}
        aria-label={label}
        value={values[0] ?? first}
        onChange={(event) => {
          onChange([Number(event.target.value)]);
        }}
      >
        {names.map((name, i) => (
          <option key={name} value={i + first}>
            {name}
          </option>
        ))}
      </select>
    );
  }
  return (
    <span className={styles.days} role="group" aria-label={label}>
      {names.map((name, i) => {
        const on = values.includes(i + first);
        return (
          <button
            key={name}
            type="button"
            className={styles.day}
            aria-pressed={on}
            onClick={() => {
              const next = on
                ? values.filter((v) => v !== i + first)
                : [...values, i + first].sort((a, b) => a - b);
              if (next.length > 0) onChange(next);
            }}
          >
            {name}
          </button>
        );
      })}
    </span>
  );
}

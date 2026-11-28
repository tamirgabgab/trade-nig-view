import styles from './StrategyPanel.module.css';

/** Weekdays or months by name (1-based values): one of them, or a set of them for `in`. */
export function CalendarValues({
  names,
  values,
  multi,
  label,
  onChange,
}: {
  names: string[];
  values: number[];
  multi: boolean;
  label: string;
  onChange: (values: number[]) => void;
}) {
  if (!multi) {
    return (
      <select
        className={styles.cell}
        aria-label={label}
        value={values[0] ?? 1}
        onChange={(event) => {
          onChange([Number(event.target.value)]);
        }}
      >
        {names.map((name, i) => (
          <option key={name} value={i + 1}>
            {name}
          </option>
        ))}
      </select>
    );
  }
  return (
    <span className={styles.days} role="group" aria-label={label}>
      {names.map((name, i) => {
        const on = values.includes(i + 1);
        return (
          <button
            key={name}
            type="button"
            className={styles.day}
            aria-pressed={on}
            onClick={() => {
              const next = on
                ? values.filter((v) => v !== i + 1)
                : [...values, i + 1].sort((a, b) => a - b);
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

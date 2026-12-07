import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';

interface Props<T extends string> {
  id: string;
  label: string;
  value: T;
  all: readonly T[];
  /** Each choice's text; the value itself when absent. */
  names?: Partial<Record<T, string>>;
  /** Long names: the label above and the select full width. */
  long?: boolean;
  onChange: (next: T) => void;
}

/** A labelled select of a setting's choices (Settings › Numbers, Dates & time, Currency). */
export function SettingChoice<T extends string>({
  id,
  label,
  value,
  all,
  names,
  long = false,
  onChange,
}: Props<T>) {
  return (
    <div className={`${panel.field} ${long ? styles.long : styles.wide}`}>
      <label htmlFor={id} className={panel.label}>
        {label}
      </label>
      <select
        id={id}
        className={panel.control}
        value={value}
        onChange={(event) => {
          const next = all.find((a) => a === event.target.value);
          if (next !== undefined) onChange(next);
        }}
      >
        {all.map((a) => (
          <option key={a} value={a}>
            {names?.[a] ?? a}
          </option>
        ))}
      </select>
    </div>
  );
}

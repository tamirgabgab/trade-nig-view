import { UNIT_VOLATILITIES, type UnitVolatility } from '../api/unitVolatility.ts';
import styles from './ForecastPanel.module.css';

/** The choice of what a bar's volatility is measured by (the Risk and Trade plan tabs, E6). */
export function UnitVolatilitySelect({
  value,
  onChange,
}: {
  value: UnitVolatility;
  onChange: (value: UnitVolatility) => void;
}) {
  return (
    <label className={styles.field}>
      Volatility by
      <select
        className={styles.select}
        value={value}
        title="The realized choices need daily bars of a US stock or ETF with 5m bars"
        onChange={(event) => {
          const next = UNIT_VOLATILITIES.find((u) => u.id === event.target.value);
          if (next !== undefined) onChange(next.id);
        }}
      >
        {UNIT_VOLATILITIES.map((u) => (
          <option key={u.id} value={u.id}>
            {u.label}
          </option>
        ))}
      </select>
    </label>
  );
}

import type { CSSProperties } from 'react';

import type { MonthRow } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import styles from './BacktestPanel.module.css';
import { monthGrid, shade } from './equityCurve.ts';
import { format } from './formatNumber.ts';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const pct = (v: number | null) => format(v, 'fraction', { signed: true });

/** A cell's td (a function, not a component: one component per file). */
function cell(key: number, value: number | null, title: string) {
  const { tone, strength } = shade(value);
  // At most 55 % of the colour: the cell's text keeps 4.5:1 on it in every theme.
  const style = { '--shade': `${String(Math.round(strength * 55))}%` } as CSSProperties;
  return (
    <td key={key} className={styles[tone]} style={style} title={title}>
      {pct(value)}
    </td>
  );
}

/** The strategy's net return by month and by year (green up, red down, stronger for a bigger
 * month); a cell's tooltip adds buy-and-hold's month (B2). */
export function MonthlyReturns({ months }: { months: readonly MonthRow[] }) {
  return (
    <table className={`${f.table} ${styles.months}`} aria-label="Monthly returns">
      <thead>
        <tr>
          <th scope="col">Year</th>
          {MONTHS.map((m) => (
            <th key={m} scope="col">
              {m}
            </th>
          ))}
          <th scope="col">Year</th>
        </tr>
      </thead>
      <tbody>
        {monthGrid(months).map((y) => (
          <tr key={y.year}>
            <th scope="row">{y.year}</th>
            {y.months.map((m, i) =>
              m === null ? (
                <td key={i} />
              ) : (
                cell(
                  i,
                  m.strategy,
                  `${MONTHS[i] ?? ''} ${String(y.year)}: strategy ${pct(m.strategy)}, buy & hold ${pct(m.buy_and_hold)}`,
                )
              ),
            )}
            {cell(12, y.total, `${String(y.year)}: strategy ${pct(y.total)}`)}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

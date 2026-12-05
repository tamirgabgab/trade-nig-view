import type { EquityCompare } from '../api/equityCompare.ts';
import type { IndicatorLine } from '../chart/ChartEngine.ts';
import { format } from './formatNumber.ts';
import styles from './IndicatorLegend.module.css';
import {
  EQUITY_COLORS,
  EQUITY_LABELS,
  UNIT_LABELS,
  type EquityBuyer,
} from './useEquityCompareChart.ts';

interface EquityLegendProps {
  lines: readonly IndicatorLine[];
  settings: EquityCompare;
  /** The bar under the pointer, else the last bar. */
  index: number;
}

/** The Equity compare gain pane's legend: each buyer's value at the bar, in the panel's unit. */
export function EquityLegend({ lines, settings, index }: EquityLegendProps) {
  const kind = settings.unit === 'money' ? 'money' : 'fraction';
  const value = (buyer: EquityBuyer) => {
    const own = lines.filter((l) => l.output === buyer || l.output === `${buyer}_unvested`);
    return own.map((l) => l.values[index]).find((v) => v !== null && v !== undefined);
  };
  const shown = (['regular', 'espp', 'rsu'] as const).filter((buyer) =>
    lines.some((l) => l.output.startsWith(buyer)),
  );
  return (
    <ul className={styles.list} aria-label="Equity compare pane">
      <li className={styles.row}>
        <span className={styles.label}>
          Equity compare · {settings.net ? 'Net' : 'Gross'} {UNIT_LABELS[settings.unit]}
        </span>
        {shown.map((buyer) => (
          <span key={buyer} className={styles.value} data-output={buyer}>
            <span
              className={styles.swatch}
              style={{ background: EQUITY_COLORS[buyer] }}
              aria-hidden="true"
            />
            {EQUITY_LABELS[buyer]} {format(value(buyer), kind, { signed: true })}
          </span>
        ))}
      </li>
    </ul>
  );
}

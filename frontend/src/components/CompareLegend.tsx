import { X } from 'lucide-react';

import type { Bar } from '../api/bars.ts';
import type { LineSource } from '../chart/chartTypes.ts';
import { readChartTheme } from '../chart/theme.ts';
import { useChartStore } from '../store/chartStore.ts';
import styles from './CompareLegend.module.css';
import { formatPrice } from './formatNumber.ts';
import { SyntheticBadge } from './SyntheticBadge.tsx';

/**
 * The compared symbols under the price legend: each line's colour, the value it draws at the
 * hovered bar (or the last one: the close, or a Line chart's source) and a button to remove it.
 */
export function CompareLegend({
  compare,
  time,
  field = 'close',
}: {
  compare: readonly {
    symbol: string;
    display: string;
    bars: readonly Bar[];
    decimals: number;
    synthetic: boolean;
    /** Why there is no line (a synthetic symbol on a minute chart), or null. */
    note: string | null;
  }[];
  /** The hovered (or last) bar's time on the chart. */
  time: Bar['time'] | undefined;
  /** The bar field the lines draw. */
  field?: LineSource;
}) {
  const removeCompare = useChartStore((s) => s.removeCompare);
  if (compare.length === 0) return null;
  const theme = readChartTheme();
  const colors = [theme.compare1, theme.compare2, theme.compare3];
  return (
    <ul className={styles.legend} aria-label="Compared symbols">
      {compare.map(({ symbol, display, bars, decimals, synthetic, note }, i) => {
        // The same bar as the chart's (in replay never a later one).
        const bar = time === undefined ? undefined : bars.find((b) => b.time === time);
        return (
          <li key={symbol} className={styles.row}>
            <span className={styles.swatch} style={{ background: colors[i % 3] }} />
            <span className={styles.symbol}>
              {display}
              {synthetic && <SyntheticBadge />}
            </span>
            <span className={styles.value}>
              {note ?? (bar === undefined ? '—' : formatPrice(bar[field], decimals))}
            </span>
            <button
              type="button"
              className={styles.remove}
              aria-label={`Remove ${display} from the comparison`}
              title={`Remove ${display}`}
              onClick={() => {
                removeCompare(symbol);
              }}
            >
              <X size={12} aria-hidden="true" />
            </button>
          </li>
        );
      })}
    </ul>
  );
}

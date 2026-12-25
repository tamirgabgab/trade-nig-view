import { X } from 'lucide-react';

import type { Bar } from '../api/bars.ts';
import { changeSince } from '../chart/barsByTime.ts';
import type { LineSource } from '../chart/chartTypes.ts';
import { readChartTheme } from '../chart/theme.ts';
import { useChartStore } from '../store/chartStore.ts';
import styles from './CompareLegend.module.css';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { periodName, type ShownPeriod } from './usePeriods.ts';

/**
 * The earlier periods over the chart (WV2), under the compared symbols: at the hovered bar (or the
 * last one), the old bar drawn there by its real date, its change since the period's first bar,
 * and the chart's own since the bar it is drawn from.
 */
export function PeriodLegend({
  periods,
  bars,
  index,
  field,
  zone,
  timeZone,
}: {
  periods: readonly ShownPeriod[];
  bars: readonly Bar[];
  /** The hovered (or last) bar. */
  index: number;
  /** The bar field the lines draw. */
  field: LineSource;
  /** The exchange's time zone, its days; and the one bars are shown in. */
  zone: string;
  timeZone: string;
}) {
  const removePeriod = useChartStore((s) => s.removePeriod);
  if (periods.length === 0) return null;
  const theme = readChartTheme();
  const colors = [theme.period1, theme.period2];
  const percent = (value: number | null) => format(value, 'fraction', { signed: true });
  return (
    <ul className={styles.legend} aria-label="Earlier periods">
      {periods.map(({ period, span, note }, i) => {
        const name = periodName(period, zone);
        const then = span === null ? -1 : span.start + index - span.over;
        const old = span !== null && index >= span.over && then <= span.end ? bars[then] : null;
        return (
          <li key={i} className={styles.row}>
            <span className={styles.swatch} style={{ background: colors[i] }} />
            <span className={styles.symbol}>{name}</span>
            <span className={styles.value}>
              {note ??
                (old == null || span === null
                  ? '—'
                  : `${formatBarTime(old.time, timeZone)} ${percent(changeSince(bars, span.start, then, field))}, now ${percent(changeSince(bars, span.over, index, field))}`)}
            </span>
            <button
              type="button"
              className={styles.remove}
              aria-label={`Remove the period ${name}`}
              title={`Remove ${name}`}
              onClick={() => {
                removePeriod(i);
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

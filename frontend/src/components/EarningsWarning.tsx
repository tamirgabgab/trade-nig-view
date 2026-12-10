import { useEarningsCheck } from '../api/earnings.ts';
import { useChartStore } from '../store/chartStore.ts';
import { Badge } from './Badge.tsx';
import { datesIn } from './calendar.ts';
import styles from './ForecastPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { useTradeSpan } from './useTradeSpan.ts';

/**
 * Earnings inside the trade (DT8, ADR 0128): whether the symbol's next report, as entered in the
 * News tab, falls between the drawing's entry and its exit. A warning, never a block; with no
 * date it says unknown. Nothing for a symbol that has no earnings.
 */
export function EarningsWarning() {
  const symbol = useChartStore((s) => s.symbol);
  const span = useTradeSpan();
  const found = useEarningsCheck(span === null ? null : { symbol, ...span }).data;
  if (found === undefined || found.status === 'none') return null;
  return (
    <p className={`${styles.summary} ${styles.section}`} aria-label="Earnings">
      {found.status !== 'outside' && (
        <Badge tone="warning">{found.status === 'inside' ? 'Earnings' : 'Unknown'}</Badge>
      )}{' '}
      {datesIn(found.text)} (<LearnLink target="news-before-the-trade">how it is checked</LearnLink>
      ).
    </p>
  );
}

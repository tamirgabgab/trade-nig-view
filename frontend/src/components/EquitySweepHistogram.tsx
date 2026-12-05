import type { EquitySweepResult } from '../api/equitySweep.ts';
import { sweepValue } from './equitySweepCase.ts';
import styles from './EquitySweepPanel.module.css';
import { format } from './formatNumber.ts';
import { scale } from './plotScale.ts';
import { EQUITY_COLORS } from './useEquityCompareChart.ts';

const W = 400;
const H = 140;
const BOTTOM = 16;

/** A bin's colour: below 0 one hue, above it the other, a bin across 0 neutral (diverging). */
const tone = (lo: number, hi: number) =>
  hi <= 0 && lo < 0 ? styles.below : lo >= 0 && hi > 0 ? styles.above : styles.neutral;

/**
 * The sweep's cases by value (ES3c): one bar a bin, each a button that lists its cases. The
 * winner metric has two bars, the regular buyer's wins and the ESPP buyer's.
 */
export function EquitySweepHistogram({
  result: r,
  currency,
  selected,
  onSelect,
}: {
  result: EquitySweepResult;
  currency: string | undefined;
  selected: number | null;
  onSelect: (bin: number) => void;
}) {
  const lo = r.edges[0] ?? 0;
  const hi = r.edges.at(-1) ?? 0;
  const value = (v: number | undefined) => sweepValue(v, r.metric, currency);
  const winner = r.metric === 'winner';
  // A constant metric is one bin over the whole width.
  const x = scale(hi > lo ? [lo, hi] : [lo - 1, lo + 1], [4, W - 4]);
  const y = scale([0, Math.max(...r.counts, 1)], [H - BOTTOM, 4]);
  return (
    <figure className={styles.figure}>
      <svg viewBox={`0 0 ${String(W)} ${String(H)}`} aria-label="The cases by value">
        {r.counts.map((count, i) => {
          const a = r.edges[i] ?? lo;
          const b = r.edges[i + 1] ?? hi;
          const x0 = hi > lo ? x(a) + 1 : 4;
          const x1 = hi > lo ? x(b) - 1 : W - 4;
          const name = winner
            ? `${value(a)} ahead: ${format(count, 'count')} cases`
            : `${value(a)} to ${value(b)}: ${format(count, 'count')} cases`;
          const pick = () => {
            if (count > 0) onSelect(i);
          };
          return (
            <rect
              key={i}
              className={[
                winner ? styles.neutral : tone(a, b),
                selected === i ? styles.selected : '',
              ]
                .filter(Boolean)
                .join(' ')}
              // The winner's bars wear the buyers' own colours.
              style={
                winner ? { fill: i === 0 ? EQUITY_COLORS.regular : EQUITY_COLORS.espp } : undefined
              }
              x={x0}
              width={Math.max(x1 - x0, 1)}
              y={y(count)}
              height={H - BOTTOM - y(count)}
              rx={2}
              role="button"
              tabIndex={count > 0 ? 0 : -1}
              aria-label={name}
              aria-pressed={selected === i}
              onClick={pick}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  pick();
                }
              }}
            >
              <title>{name}</title>
            </rect>
          );
        })}
        {!winner && lo < 0 && hi > 0 && (
          <line className={styles.zero} x1={x(0)} x2={x(0)} y1={2} y2={H - BOTTOM} />
        )}
        <text className={styles.tick} x={4} y={H - 3}>
          {value(lo)}
        </text>
        <text className={`${styles.tick} ${styles.end}`} x={W - 4} y={H - 3}>
          {value(hi)}
        </text>
      </svg>
    </figure>
  );
}

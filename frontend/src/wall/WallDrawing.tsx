import type { WallChart } from '../api/wall.ts';
import { direction } from '../components/formatNumber.ts';
import styles from './Wall.module.css';
import { BOX, candlePaths, linePath, yOf, type Span } from './wallView.ts';

/**
 * A card's chart (WV4): candles where the range has them, else a line of closes in the colour of
 * its change over the range. On the common scale a dashed line marks the range's start (0%). The
 * average cost is a line, or an arrow at the edge it is beyond: it never squeezes the chart.
 */
export function WallDrawing({
  chart,
  span,
  common,
  cost,
}: {
  chart: WallChart;
  span: Span;
  common: boolean;
  cost: number | undefined;
}) {
  const start = common && chart.base != null ? yOf(chart.base, span) : null;
  const costAt = cost === undefined ? null : yOf(cost, span);
  const beyond = costAt === null ? null : costAt < 0 ? 'above' : costAt > BOX ? 'below' : null;
  const { up, down } = candlePaths(chart.candles, span);
  return (
    <span className={styles.drawing} aria-hidden="true">
      <svg viewBox={`0 0 ${String(BOX)} ${String(BOX)}`} preserveAspectRatio="none">
        {start !== null && (
          <path className={styles.start} d={`M0 ${String(start)}H${String(BOX)}`} />
        )}
        {chart.candles.length > 0 ? (
          <>
            <path className={styles.up} d={up.wicks} />
            <path className={styles.down} d={down.wicks} />
            <path className={styles.up} data-body="" d={up.bodies} />
            <path className={styles.down} data-body="" d={down.bodies} />
          </>
        ) : (
          <path
            className={styles.line}
            data-dir={direction(chart.change ?? null)}
            d={linePath(chart.closes, span)}
          />
        )}
        {costAt !== null && beyond === null && (
          <path className={styles.cost} d={`M0 ${String(costAt)}H${String(BOX)}`} />
        )}
      </svg>
      {costAt !== null && (
        <span
          className={styles.costLabel}
          data-beyond={beyond ?? undefined}
          style={beyond === null ? { top: `${String(costAt)}%` } : undefined}
        >
          Cost{beyond === 'above' ? ' ↑' : beyond === 'below' ? ' ↓' : ''}
        </span>
      )}
    </span>
  );
}

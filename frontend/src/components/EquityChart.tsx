import { useMemo, useState, type PointerEvent } from 'react';

import type { DrawdownPeriod } from '../api/backtest.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { autoLog, decimate, drawdown, highest, lowest } from './equityCurve.ts';
import styles from './EquityChart.module.css';
import { formatBarTime, localDate } from './formatClock.ts';
import { format, formatFraction } from './formatNumber.ts';
import { axisRoom, extent, logTicks, niceTicks, scale } from './plotScale.ts';
import fieldStyles from './Field.module.css';

const RIGHT = 12;
const TOP = 8;
const GAP = 14;
const BOTTOM = 18;
/** The ticks' text size (`--text-small`) before the text scale. */
const TICK_PX = 12;
/** The equity's share of the height; the drawdown's band takes the rest (G3, UX10). */
const EQUITY_SHARE = 0.75;
/** A date tick's room on the time axis (a DD/MM/YYYY label and the gap after it). */
const DATE_ROOM = 100;

/** An SVG coordinate to a tenth of a pixel (geometry, not display text). */
// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not display
const px = (v: number) => v.toFixed(1);

type Scale = 'auto' | 'linear' | 'log';

/** The expectation band at each point (AG5), in the curve's money. */
export interface EquityBand {
  p5: readonly number[];
  p50: readonly number[];
  p95: readonly number[];
  /** The simultaneous lower band: 95% of its records never cross it. */
  lower: readonly number[];
}

/**
 * The run's equity against buy-and-hold over the same bars and both drawdowns in a thin strip
 * under it (B2; G3, ADR 0075): the strategy's lightly filled, buy-and-hold's a line. The scale is
 * Auto (log by `autoLog`'s rule, said beside the selector), Linear or Log. For an idea, a line
 * marks the first out-of-sample bar. The pointer reads the values of the bar under it. A forward
 * record (AG5) draws its models' expectation band beneath: 5 to 95% shaded, the median dotted,
 * the simultaneous lower band a line.
 */
export function EquityChart({
  time,
  equity,
  held,
  split,
  capital,
  height,
  zone,
  label = 'Strategy',
  heldLabel = 'Buy & hold',
  band = null,
  periods = [],
  controls = true,
  drawdown: showDd = true,
}: {
  time: readonly (string | number)[];
  equity: readonly number[];
  held: readonly number[];
  split: string | null;
  capital: number;
  height: number;
  zone: string;
  /** The equity's name (a practice's is "You"). */
  label?: string;
  /** The other line's (the meta-label filter's is "Without"). */
  heldLabel?: string;
  /** Its expectation band, a point each (AG5); null: none. */
  band?: EquityBand | null;
  /** The deepest periods under water (XY1), shaded on the drawdown's strip. */
  periods?: readonly DrawdownPeriod[];
  /** The Scale selector (false on paper, XY3: Auto's scale is drawn). */
  controls?: boolean;
  /** The drawdown strip (false for a value with deposits in it, XY13: its fall is not a loss). */
  drawdown?: boolean;
}) {
  const [ref, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const [axis, setAxis] = useState<Scale>('auto');
  const [hover, setHover] = useState<number | null>(null);
  const n = equity.length;
  const dd = useMemo(() => drawdown(equity, capital), [equity, capital]);
  const ddHeld = useMemo(() => drawdown(held, capital), [held, capital]);
  const H = Math.max(height, 120);
  const eqBottom = showDd ? TOP + (H - TOP - BOTTOM - GAP) * EQUITY_SHARE : H - BOTTOM;
  const ddTop = eqBottom + GAP;
  const ddBottom = H - BOTTOM;
  const shown = band !== null && band.p5.length === n ? band : null;
  const low = Math.min(lowest(equity), lowest(held), shown ? lowest(shown.lower) : Infinity);
  const high = Math.max(highest(equity), highest(held), shown ? highest(shown.p95) : -Infinity);
  const auto = useMemo(() => autoLog(equity, held), [equity, held]);
  const logOk = (axis === 'log' || (axis === 'auto' && auto)) && low > 0;
  // Which scale is drawn and why (Auto states its rule; Log falls back where it cannot draw).
  const why =
    axis === 'linear'
      ? null
      : !(low > 0)
        ? 'Linear: an equity reached zero'
        : axis === 'log'
          ? null
          : auto
            ? 'Log: the strategy would fill under ¼ of a linear axis'
            : 'Linear: the strategy fills ¼ or more of the axis';
  // A log scale pads by a ratio (a linear pad below a 26x rise would cross zero).
  const [lo, hi] = logOk ? [low / 1.05, high * 1.05] : extent([low, high], 0.04);
  const y = scale([lo, hi], [eqBottom, TOP], logOk);
  const ddLow = Math.min(lowest(dd), lowest(ddHeld), -0.01);
  const yDd = scale([ddLow, 0], [ddBottom, ddTop]);
  const ticks = (logOk ? logTicks(lo, hi, 5) : niceTicks(lo, hi, 4)).map(
    (t) => [t, format(t, 'money')] as const,
  );
  const ddTicks = showDd ? [0, ddLow / 2, ddLow].map((t) => [t, formatFraction(t)] as const) : [];
  // The left axis as wide as its widest label at the tick's text size (UT1: none clipped).
  const left = axisRoom(
    [...ticks, ...ddTicks].map(([, text]) => text),
    TICK_PX * textScale,
  );
  const x = (i: number) => left + ((width - left - RIGHT) * i) / Math.max(n - 1, 1);
  const columns = Math.max(width - left - RIGHT, 1);
  const path = (values: readonly number[], to: (v: number) => number) =>
    decimate(values, columns)
      .map((i, k) => `${k === 0 ? 'M' : 'L'}${px(x(i))},${px(to(values[i] ?? 0))}`)
      .join('');
  const area = (values: readonly number[]) =>
    `${path(values, yDd)}L${px(x(n - 1))},${px(yDd(0))}L${px(x(0))},${px(yDd(0))}Z`;
  const bandArea = (top: readonly number[], bottom: readonly number[]) => {
    const idx = decimate(top, columns);
    const pt = (i: number, v: number) => `${px(x(i))},${px(y(v))}`;
    const up = idx.map((i, k) => `${k === 0 ? 'M' : 'L'}${pt(i, top[i] ?? 0)}`).join('');
    const down = [...idx]
      .reverse()
      .map((i) => `L${pt(i, bottom[i] ?? 0)}`)
      .join('');
    return `${up}${down}Z`;
  };
  const at = split === null ? -1 : time.findIndex((t) => localDate(t, zone) >= split);
  const last = n - 1;
  const date = (i: number) => formatBarTime(time[i] ?? '', zone);
  // 4 to 6 day ticks on a wide chart (2 when it is narrow), evenly spread, the ends included.
  // An intraday curve over a few days names each day once.
  const dayOf = (i: number) => formatBarTime(localDate(time[i] ?? '', zone), zone);
  const spread = Math.min(6, Math.max(2, Math.floor(columns / DATE_ROOM) + 1), n);
  const dateTicks = Array.from({ length: spread }, (_, k) =>
    Math.round((k * last) / Math.max(spread - 1, 1)),
  ).filter((i, k, all) => k === 0 || dayOf(i) !== dayOf(all[k - 1] ?? 0));
  const dateCount = dateTicks.length;
  const summary =
    n === 0
      ? 'No bars'
      : `Equity from ${date(0)} to ${date(last)}: ${label === 'Strategy' ? 'the strategy' : label} ended at ${format(equity[last] ?? 0, 'money')}, ` +
        `${heldLabel === 'Buy & hold' ? 'buy-and-hold' : heldLabel} at ${format(held[last] ?? 0, 'money')}` +
        (showDd
          ? `; deepest drawdown ${formatFraction(lowest(dd))} against ${formatFraction(lowest(ddHeld))}`
          : '');
  const read = hover ?? last;

  const onMove = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const fraction = (event.clientX - box.left - left) / Math.max(box.width - left - RIGHT, 1);
    setHover(Math.min(Math.max(Math.round(fraction * last), 0), last));
  };

  return (
    <figure ref={ref} className={styles.figure}>
      <div className={styles.head}>
        <span className={styles.readout}>
          {n > 0 && (
            <>
              {date(read)} · <span className={styles.strategyKey}>{label}</span>{' '}
              {format(equity[read] ?? 0, 'money')}
              {showDd && ` (${formatFraction(dd[read] ?? 0)})`} ·{' '}
              <span className={styles.heldKey}>{heldLabel}</span> {format(held[read] ?? 0, 'money')}
              {showDd && ` (${formatFraction(ddHeld[read] ?? 0)})`}
              {shown && (
                <>
                  {' '}
                  · <span className={styles.bandKey}>Band</span>{' '}
                  {format(shown.p5[read] ?? 0, 'money')}–{format(shown.p95[read] ?? 0, 'money')}
                </>
              )}
            </>
          )}
        </span>
        {controls && (
          <span className={styles.scale}>
            {why !== null && (
              <span className={styles.why} title={why}>
                {why}
              </span>
            )}
            <label className={`${fieldStyles.field} ${fieldStyles.inline}`}>
              Scale
              <select
                value={axis}
                onChange={(event) => {
                  setAxis(event.target.value as Scale);
                }}
              >
                <option value="auto">Auto</option>
                <option value="linear">Linear</option>
                <option value="log">Log</option>
              </select>
            </label>
          </span>
        )}
      </div>
      <svg
        width={width}
        height={H}
        viewBox={`0 0 ${String(width)} ${String(H)}`}
        role="img"
        aria-label={summary}
        onPointerMove={onMove}
        onPointerLeave={() => {
          setHover(null);
        }}
      >
        {ticks.map(([t, text]) => (
          <g key={`e${String(t)}`}>
            <line className={styles.grid} x1={left} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={styles.tick} x={left - 4} y={y(t) + 3}>
              {text}
            </text>
          </g>
        ))}
        {/* The drawdown's own % scale: 0, the middle and the deepest. */}
        {ddTicks.map(([t, text]) => (
          <g key={`d${String(t)}`}>
            <line className={styles.grid} x1={left} x2={width - RIGHT} y1={yDd(t)} y2={yDd(t)} />
            <text className={styles.tick} x={left - 4} y={yDd(t) + 3}>
              {text}
            </text>
          </g>
        ))}
        {n > 1 && shown && (
          <g aria-hidden="true">
            <path className={styles.bandArea} d={bandArea(shown.p95, shown.p5)} />
            <path className={styles.bandMedian} d={path(shown.p50, y)} />
            <path className={styles.bandLower} d={path(shown.lower, y)} />
          </g>
        )}
        {n > 1 &&
          showDd &&
          periods.map((p) => (
            <rect
              key={p.start_index}
              className={styles.period}
              x={x(p.start_index)}
              width={Math.max(x(p.end_index) - x(p.start_index), 1)}
              y={ddTop}
              height={ddBottom - ddTop}
            >
              <title>{`${formatFraction(p.depth)} from ${date(p.start_index)} to ${p.recovery === null ? 'now' : date(p.end_index)}`}</title>
            </rect>
          ))}
        {n > 1 && (
          <>
            {showDd && <path className={styles.ddArea} d={area(dd)} />}
            {showDd && <path className={styles.ddHeld} d={path(ddHeld, yDd)} />}
            <path className={styles.held} d={path(held, y)} />
            <path className={styles.strategy} d={path(equity, y)} />
          </>
        )}
        {at > 0 && (
          <g>
            <line className={styles.split} x1={x(at)} x2={x(at)} y1={TOP} y2={ddBottom} />
            <text className={styles.splitLabel} x={x(at) + 4} y={TOP + 10}>
              Out of sample →
            </text>
          </g>
        )}
        {hover !== null && (
          <line className={styles.cursor} x1={x(hover)} x2={x(hover)} y1={TOP} y2={ddBottom} />
        )}
        {n > 0 &&
          dateTicks.map((i, k) => (
            <text
              key={i}
              className={[
                styles.date,
                k === dateCount - 1 && dateCount > 1 ? styles.end : k > 0 ? styles.middle : '',
              ].join(' ')}
              x={x(i)}
              y={H - 4}
            >
              {dayOf(i)}
            </text>
          ))}
      </svg>
    </figure>
  );
}

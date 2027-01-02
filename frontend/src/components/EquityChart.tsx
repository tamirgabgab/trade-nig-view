import { useId, useMemo, useState } from 'react';

import type { DrawdownPeriod } from '../api/backtest.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { autoLog, decimate, drawdown, highest, lowest } from './equityCurve.ts';
import styles from './EquityChart.module.css';
import { formatBarTime, localDate } from './formatClock.ts';
import { format, formatFraction } from './formatNumber.ts';
import { axisRoom, extent, logTicks, niceTicks, scale } from './plotScale.ts';
import fieldStyles from './Field.module.css';
import { ChartFrame } from './pageChart/ChartFrame.tsx';
import { nearest, usePageChart } from './pageChart/usePageChart.ts';

const RIGHT = 12;
const TOP = 8;
const GAP = 14;
const BOTTOM = 18;
/** The ticks' text size (`--text-small`) before the text scale. */
const TICK_PX = 12;
/** The equity's share of the height; the drawdown's band takes the rest (G3, UX10). */
const EQUITY_SHARE = 0.75;
/** From one date tick to the next: a DD/MM/YYYY label and a half (the ends' stand inside the axis,
 *  the others are centred) and a gap, at a text scale of 1 (DP1). */
const DATE_ROOM = 115;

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
 * the simultaneous lower band a line. A drag zooms to a range of bars (UT6) and both value axes
 * fit the bars shown; the scale's choice stays the whole run's.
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
  title = 'Equity',
  subject = 'strategy',
  unit = 'money',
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
  /** Whose equity it is, in the Scale's reason (the real portfolio's: "portfolio", QW4). */
  subject?: string;
  /** Its short name: the PNG's title and file, and its buttons' names. */
  title?: string;
  /** 'number': an index (a growth from 100), which Hide amounts leaves as it is. */
  unit?: 'money' | 'number';
}) {
  const [ref, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const [axis, setAxis] = useState<Scale>('auto');
  const reason = useId();
  const n = equity.length;
  const last = Math.max(n - 1, 0);
  const dd = useMemo(() => drawdown(equity, capital), [equity, capital]);
  const ddHeld = useMemo(() => drawdown(held, capital), [held, capital]);
  const H = Math.max(height, 120);
  const eqBottom = showDd ? TOP + (H - TOP - BOTTOM - GAP) * EQUITY_SHARE : H - BOTTOM;
  const ddTop = eqBottom + GAP;
  const ddBottom = H - BOTTOM;
  const shown = band !== null && band.p5.length === n ? band : null;
  const auto = useMemo(() => autoLog(equity, held), [equity, held]);
  // The scale is the whole run's (a zoom never flips it): log only where every value is above 0.
  const allLow = Math.min(lowest(equity), lowest(held), shown ? lowest(shown.lower) : Infinity);
  const logOk = (axis === 'log' || (axis === 'auto' && auto)) && allLow > 0;
  // Which scale is drawn and why (Auto states its rule; Log falls back where it cannot draw).
  const why =
    axis === 'linear'
      ? null
      : !(allLow > 0)
        ? 'Linear: an equity reached zero'
        : axis === 'log'
          ? null
          : auto
            ? `Log: the ${subject} would fill under ¼ of a linear axis`
            : `Linear: the ${subject} fills ¼ or more of the axis`;
  /** The bars from `from` to `to`, with the bar either side (its segment crosses into them). */
  const bars = (from: number, to: number) =>
    [Math.max(Math.floor(from), 0), Math.min(Math.ceil(to), last) + 1] as const;
  /** Both value axes over the bars shown, and their ticks. */
  const axesOf = (from: number, to: number) => {
    const [a, b] = bars(from, to);
    const cut = (values: readonly number[]) => values.slice(a, b);
    const low = Math.min(
      lowest(cut(equity)),
      lowest(cut(held)),
      shown ? lowest(cut(shown.lower)) : Infinity,
    );
    const high = Math.max(
      highest(cut(equity)),
      highest(cut(held)),
      shown ? highest(cut(shown.p95)) : -Infinity,
    );
    // A log scale pads by a ratio (a linear pad below a 26x rise would cross zero).
    const [lo, hi] = logOk ? [low / 1.05, high * 1.05] : extent([low, high], 0.04);
    const ddLow = Math.min(lowest(cut(dd)), lowest(cut(ddHeld)), -0.01);
    const ticks = (logOk ? logTicks(lo, hi, 5) : niceTicks(lo, hi, 4)).map(
      (t) => [t, format(t, unit)] as const,
    );
    const ddTicks = showDd
      ? niceTicks(ddLow, 0, 3).map((t) => [t, formatFraction(t)] as const)
      : [];
    return { lo, hi, ddLow, ticks, ddTicks };
  };
  const view = usePageChart({
    domain: [0, last],
    data: `${String(time[0])}|${String(equity.at(-1))}|${String(held.at(-1))}`,
    width,
    zoom: controls,
    // The left axis as wide as its widest label at the tick's text size (UT1: none clipped).
    plot: (from, to) => {
      const { ticks, ddTicks } = axesOf(from, to);
      return {
        left: axisRoom(
          [...ticks, ...ddTicks].map(([, text]) => text),
          TICK_PX * textScale,
        ),
        right: RIGHT,
        top: TOP,
        bottom: BOTTOM,
      };
    },
  });
  const { plot, x } = view;
  const left = plot.left;
  const { lo, hi, ddLow, ticks, ddTicks } = axesOf(view.from, view.to);
  const y = scale([lo, hi], [eqBottom, TOP], logOk);
  const yDd = scale([ddLow, 0], [ddBottom, ddTop]);
  const columns = Math.max(width - left - RIGHT, 1);
  const [a, b] = bars(view.from, view.to);
  /** The bars shown, thinned to two a column (the lowest and the highest of each). */
  const visible = (values: readonly number[]) =>
    decimate(values.slice(a, b), columns).map((i) => i + a);
  const path = (values: readonly number[], to: (v: number) => number) =>
    visible(values)
      .map((i, k) => `${k === 0 ? 'M' : 'L'}${px(x(i))},${px(to(values[i] ?? 0))}`)
      .join('');
  const area = (values: readonly number[]) =>
    `${path(values, yDd)}L${px(x(b - 1))},${px(yDd(0))}L${px(x(a))},${px(yDd(0))}Z`;
  const bandArea = (top: readonly number[], bottom: readonly number[]) => {
    const idx = visible(top);
    const pt = (i: number, v: number) => `${px(x(i))},${px(y(v))}`;
    const up = idx.map((i, k) => `${k === 0 ? 'M' : 'L'}${pt(i, top[i] ?? 0)}`).join('');
    const down = [...idx]
      .reverse()
      .map((i) => `L${pt(i, bottom[i] ?? 0)}`)
      .join('');
    return `${up}${down}Z`;
  };
  const at = split === null ? -1 : time.findIndex((t) => localDate(t, zone) >= split);
  const date = (i: number) => formatBarTime(time[i] ?? '', zone);
  // 4 to 6 day ticks on a wide chart (2 when it is narrow), evenly spread over the bars shown,
  // the ends included. An intraday curve over a few days names each day once.
  const dayOf = (i: number) => formatBarTime(localDate(time[i] ?? '', zone), zone);
  const [first, end] = [Math.ceil(view.from), Math.floor(view.to)];
  const spread = Math.min(
    6,
    Math.max(2, Math.floor(columns / (DATE_ROOM * textScale)) + 1),
    end - first + 1,
  );
  const dateTicks = Array.from({ length: Math.max(spread, 0) }, (_, k) =>
    Math.round(first + (k * (end - first)) / Math.max(spread - 1, 1)),
  ).filter((i, k, all) => k === 0 || dayOf(i) !== dayOf(all[k - 1] ?? 0));
  const dateCount = dateTicks.length;
  const summary =
    n === 0
      ? 'No bars'
      : `Equity from ${date(0)} to ${date(last)}: ${label === 'Strategy' ? 'the strategy' : label} ended at ${format(equity[last] ?? 0, unit)}, ` +
        `${heldLabel === 'Buy & hold' ? 'buy-and-hold' : heldLabel} at ${format(held[last] ?? 0, unit)}` +
        (showDd
          ? `; deepest drawdown ${formatFraction(lowest(dd))} against ${formatFraction(lowest(ddHeld))}`
          : '');
  const hover = nearest(view.hover, n);
  const read = hover ?? last;

  return (
    <ChartFrame
      figure={ref}
      className={styles.figure}
      title={title}
      label={summary}
      width={width}
      height={H}
      plot={plot}
      view={view}
      png={controls}
      cursor={hover === null ? null : x(hover)}
      readout={
        n > 0 && (
          <>
            {date(read)} · <span className={styles.strategyKey}>{label}</span>{' '}
            {format(equity[read] ?? 0, unit)}
            {showDd && ` (${formatFraction(dd[read] ?? 0)})`} ·{' '}
            <span className={styles.heldKey}>{heldLabel}</span> {format(held[read] ?? 0, unit)}
            {showDd && ` (${formatFraction(ddHeld[read] ?? 0)})`}
            {shown && (
              <>
                {' '}
                · <span className={styles.bandKey}>Band</span> {format(shown.p5[read] ?? 0, unit)}–
                {format(shown.p95[read] ?? 0, unit)}
              </>
            )}
          </>
        )
      }
      controls={
        controls && (
          <div className={styles.scale}>
            {/* Auto's rule is the field's tooltip (BT5); a Log that cannot be drawn is said. */}
            {why !== null && (
              <span id={reason} className={axis === 'log' ? styles.why : 'visually-hidden'}>
                {why}
              </span>
            )}
            <label
              className={`${fieldStyles.field} ${fieldStyles.inline}`}
              title={why ?? undefined}
            >
              Scale
              <select
                aria-describedby={why === null ? undefined : reason}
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
          </div>
        )
      }
      axes={
        <>
          {ticks.map(([t, text]) => (
            <g key={`e${String(t)}`}>
              <line className={styles.grid} x1={left} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
              <text className={styles.tick} x={left - 4} y={y(t) + 3}>
                {text}
              </text>
            </g>
          ))}
          {/* The drawdown's own % scale, at round numbers from 0 down. */}
          {ddTicks.map(([t, text]) => (
            <g key={`d${String(t)}`}>
              <line className={styles.grid} x1={left} x2={width - RIGHT} y1={yDd(t)} y2={yDd(t)} />
              <text className={styles.tick} x={left - 4} y={yDd(t) + 3}>
                {text}
              </text>
            </g>
          ))}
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
        </>
      }
    >
      {n > 1 && shown && (
        <g aria-hidden="true">
          <path className={styles.bandArea} data-series="Band" d={bandArea(shown.p95, shown.p5)} />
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
          <path className={styles.held} data-series={heldLabel} d={path(held, y)} />
          <path className={styles.strategy} data-series={label} d={path(equity, y)} />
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
    </ChartFrame>
  );
}

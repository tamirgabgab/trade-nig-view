import type { CSSProperties } from 'react';

import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import type { RotationPoint } from '../api/sectors.ts';
import styles from './Research.module.css';

const PAD = 34;
const HEIGHT = 640;
/** Above this many symbols only the one pointed at or followed shows its trail (a watchlist holds up
 *  to 200). */
export const CROWDED = 25;
const CORNERS = [
  ['Improving', 'start', 'top'],
  ['Leading', 'end', 'top'],
  ['Lagging', 'start', 'bottom'],
  ['Weakening', 'end', 'bottom'],
] as const;

/**
 * The rotation map: each symbol where its relative strength (across) and relative momentum (up)
 * stand around 100, with the trail of its positions up to `until` (the player's day; the last bar
 * at rest). Every symbol is named at its head, so none is told by colour alone (a sector's ETF
 * wears its sector's colour); the one pointed at (here or in the table) and the followed one are
 * drawn in the accent while the others fade. The heads move by `transform` and the
 * trail's steps appear by `opacity` (G4), only while the player runs; nothing else is animated, and
 * under reduced motion the durations are zero (tokens.css). The one pointed at or followed is read
 * out above the plot (UT6: the readout and the PNG, no zoom).
 */
export function RotationChart({
  points,
  until,
  active,
  followed,
  onActive,
  onFollow,
  label,
  colourOf,
  playing = false,
}: {
  points: readonly RotationPoint[];
  /** The last day drawn (ISO); null: every position. */
  until: string | null;
  active: string | null;
  followed: string | null;
  onActive: (symbol: string | null) => void;
  onFollow: (symbol: string) => void;
  label: string;
  /** A symbol's colour (its sector's, G0); none draws it in the text colour. */
  colourOf?: ((symbol: string) => string) | undefined;
  /** The player is running: only then do the heads glide (never on a resize or a new answer). */
  playing?: boolean;
}) {
  const [ref, width] = useChartWidth();
  const placed = points.filter((p) => p.x !== null && p.y !== null);
  // One scale for both axes, centred at 100: a step right is as far as a step up. The whole trail
  // sets it, so the axes hold still while the player runs.
  const reach = Math.max(
    1,
    ...placed.flatMap((p) => p.trail.flatMap((t) => [Math.abs(t.x - 100), Math.abs(t.y - 100)])),
  );
  const half = reach * 1.12;
  // A square plot: a point of strength is as long as a point of momentum.
  const side = Math.max(Math.min(width, HEIGHT) - 2 * PAD, 1);
  const right = PAD + side;
  const bottom = PAD + side;
  const x = scale([100 - half, 100 + half], [PAD, right]);
  const y = scale([100 - half, 100 + half], [bottom, PAD]);
  const tick = Math.max(Math.round(half / 2), 1);
  const crowded = points.length > CROWDED;
  const shown = (time: string) => until === null || time <= until;
  const isLit = (symbol: string) => symbol === active || symbol === followed;
  const lit = placed.find((p) => p.symbol === (active ?? followed));
  const now = lit?.trail.filter((t) => shown(t.time)).at(-1);

  return (
    <ChartFrame
      figure={ref}
      className={[styles.figure, playing ? styles.playing : ''].join(' ')}
      title="Rotation map"
      label={label}
      width={width}
      height={bottom + PAD}
      plot={{ left: PAD, right: Math.max(width - right, 0), top: PAD, bottom: PAD }}
      view={null}
      readout={
        lit !== undefined &&
        now !== undefined &&
        `${lit.display} on ${formatDay(now.time)} · strength ${format(now.x, 'number')} · momentum ${format(now.y, 'number')}`
      }
      // The names reach out of the plot: every mark is drawn unclipped.
      axes={
        <>
          {/* A faint wash per quadrant (G4); the corner names say the same in words. */}
          <rect
            className={styles.improving}
            x={PAD}
            y={PAD}
            width={x(100) - PAD}
            height={y(100) - PAD}
          />
          <rect
            className={styles.leading}
            x={x(100)}
            y={PAD}
            width={right - x(100)}
            height={y(100) - PAD}
          />
          <rect
            className={styles.lagging}
            x={PAD}
            y={y(100)}
            width={x(100) - PAD}
            height={bottom - y(100)}
          />
          <rect
            className={styles.weakening}
            x={x(100)}
            y={y(100)}
            width={right - x(100)}
            height={bottom - y(100)}
          />
          <rect className={styles.frame} x={PAD} y={PAD} width={side} height={side} />
          <line className={styles.base} x1={x(100)} x2={x(100)} y1={PAD} y2={bottom} />
          <line className={styles.base} x1={PAD} x2={right} y1={y(100)} y2={y(100)} />
          {[100 - tick, 100, 100 + tick].map((t) => (
            <g key={t}>
              <text className={styles.tick} x={x(t)} y={bottom + 16} textAnchor="middle">
                {t}
              </text>
              <text className={`${styles.tick} ${styles.tickEnd}`} x={PAD - 6} y={y(t) + 4}>
                {t}
              </text>
            </g>
          ))}
          {CORNERS.map(([name, at, edge]) => (
            <text
              key={name}
              className={styles.corner}
              x={at === 'start' ? PAD + 6 : right - 6}
              y={edge === 'top' ? PAD + 16 : bottom - 8}
              textAnchor={at}
            >
              {name}
            </text>
          ))}
          <text className={styles.tick} x={right} y={bottom + 30} textAnchor="end">
            relative strength →
          </text>
          <text className={styles.tick} x={PAD} y={14}>
            ↑ relative momentum
          </text>
          {/* The lit ones last: on top of the others. */}
          {[...placed]
            .sort((a, b) => Number(isLit(a.symbol)) - Number(isLit(b.symbol)))
            .map((p) => {
              const head = p.trail.filter((t) => shown(t.time)).at(-1);
              if (head === undefined) return null;
              const on = isLit(p.symbol);
              const faded = followed !== null && !on;
              const hidden = (time: string): CSSProperties | undefined =>
                shown(time) && (on || !crowded) ? undefined : { opacity: 0, pointerEvents: 'none' };
              return (
                <g
                  key={p.symbol}
                  data-symbol={p.symbol}
                  className={[on ? styles.active : styles.rotation, faded ? styles.faded : '']
                    .filter(Boolean)
                    .join(' ')}
                  style={on ? undefined : { color: colourOf?.(p.symbol) }}
                  onPointerEnter={() => {
                    onActive(p.symbol);
                  }}
                  onPointerLeave={() => {
                    onActive(null);
                  }}
                  onClick={() => {
                    onFollow(p.symbol);
                  }}
                >
                  {p.trail.slice(1).map((t, i) => {
                    const from = p.trail[i] ?? t;
                    return (
                      <line
                        key={t.time}
                        className={styles.trail}
                        style={hidden(t.time)}
                        x1={x(from.x)}
                        y1={y(from.y)}
                        x2={x(t.x)}
                        y2={y(t.y)}
                      />
                    );
                  })}
                  {p.trail.map((t) => (
                    <circle
                      key={t.time}
                      className={styles.step}
                      style={hidden(t.time)}
                      cx={x(t.x)}
                      cy={y(t.y)}
                      r={2}
                    />
                  ))}
                  <g
                    className={styles.mover}
                    style={{
                      transform: `translate(${String(Math.round(x(head.x) * 10) / 10)}px, ${String(Math.round(y(head.y) * 10) / 10)}px)`,
                    }}
                  >
                    {/* A wider target than the mark. */}
                    <circle className={styles.hit} r={14} />
                    <circle className={styles.head} r={5} />
                    <text className={styles.name} x={8} y={4}>
                      {p.display}
                    </text>
                  </g>
                </g>
              );
            })}
        </>
      }
    />
  );
}

import { scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import type { RotationPoint } from '../api/sectors.ts';
import styles from './Research.module.css';

const PAD = 34;
const HEIGHT = 460;
const CORNERS = [
  ['Improving', 'start', 'top'],
  ['Leading', 'end', 'top'],
  ['Lagging', 'start', 'bottom'],
  ['Weakening', 'end', 'bottom'],
] as const;

/**
 * The rotation map: each symbol where its relative strength (across) and relative momentum (up)
 * stand around 100, with the trail of its last positions. Every symbol is named at its head, so
 * none is told by colour alone (a sector's ETF wears its sector's colour); the one pointed at (here
 * or in the table) is drawn in the accent.
 */
export function RotationChart({
  points,
  active,
  onActive,
  label,
  colourOf,
}: {
  points: readonly RotationPoint[];
  active: string | null;
  onActive: (symbol: string | null) => void;
  label: string;
  /** A symbol's colour (its sector's, G0); none draws it in the text colour. */
  colourOf?: ((symbol: string) => string) | undefined;
}) {
  const [ref, width] = useChartWidth();
  const placed = points.filter((p) => p.x !== null && p.y !== null);
  // One scale for both axes, centred at 100: a step right is as far as a step up.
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

  return (
    <figure ref={ref} className={styles.figure}>
      <svg
        width={width}
        height={bottom + PAD}
        viewBox={`0 0 ${String(width)} ${String(bottom + PAD)}`}
        role="img"
        aria-label={label}
      >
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
        {/* The pointed one last: on top of the others. */}
        {[...placed]
          .sort((a, b) => Number(a.symbol === active) - Number(b.symbol === active))
          .map((p) => {
            const on = p.symbol === active;
            const head = p.trail.at(-1);
            if (head === undefined) return null;
            return (
              <g
                key={p.symbol}
                className={on ? styles.active : styles.rotation}
                style={on ? undefined : { color: colourOf?.(p.symbol) }}
                onPointerEnter={() => {
                  onActive(p.symbol);
                }}
                onPointerLeave={() => {
                  onActive(null);
                }}
              >
                <polyline
                  className={styles.trail}
                  points={p.trail.map((t) => `${x(t.x).toFixed(1)},${y(t.y).toFixed(1)}`).join(' ')}
                />
                {p.trail.slice(0, -1).map((t) => (
                  <circle key={t.time} className={styles.step} cx={x(t.x)} cy={y(t.y)} r={2} />
                ))}
                {/* A wider target than the mark. */}
                <circle className={styles.hit} cx={x(head.x)} cy={y(head.y)} r={14} />
                <circle className={styles.head} cx={x(head.x)} cy={y(head.y)} r={5} />
                <text className={styles.name} x={x(head.x) + 8} y={y(head.y) + 4}>
                  {p.display}
                </text>
              </g>
            );
          })}
      </svg>
    </figure>
  );
}

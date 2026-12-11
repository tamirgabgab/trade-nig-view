import { format } from '../components/formatNumber.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import styles from './Research.module.css';

const LEFT = 56;
const RIGHT = 150;
const TOP = 14;
const BOTTOM = 34;
const HEIGHT = 360;
/** The least distance between two names: a line of text. */
const NAME_GAP = 14;

export interface FrontierMark {
  name: string;
  vol: number;
  mean: number;
}

/**
 * The in-sample efficient frontier (QB2a): the return a year against the volatility a year, the
 * frontier's branch above the minimum variance as a line and each portfolio a dot named at its
 * right (names that would print on each other are moved a line apart), so none is told by colour.
 */
export function FrontierChart({
  vol,
  mean,
  marks,
  label,
}: {
  vol: readonly number[];
  mean: readonly number[];
  marks: readonly FrontierMark[];
  /** The chart's name for assistive technology, with what it shows in words. */
  label: string;
}) {
  const [ref, width] = useChartWidth();
  const [x0, x1] = extent([0, ...vol, ...marks.map((m) => m.vol)], 0.06);
  const [y0, y1] = extent([0, ...mean, ...marks.map((m) => m.mean)], 0.08);
  const x = scale([x0, x1], [LEFT, width - RIGHT]);
  const y = scale([y0, y1], [HEIGHT - BOTTOM, TOP]);
  const path = vol.map(
    (v, i) => `${i === 0 ? 'M' : 'L'}${String(x(v))},${String(y(mean[i] ?? 0))}`,
  );
  // Each name beside its dot, moved down until it clears the one above.
  const placed = [...marks].sort((a, b) => y(a.mean) - y(b.mean));
  const at = new Map<string, number>();
  let last = -Infinity;
  for (const m of placed) {
    last = Math.max(y(m.mean) + 4, last + NAME_GAP);
    at.set(m.name, last);
  }

  return (
    <figure ref={ref} className={styles.figure}>
      <svg
        width={width}
        height={HEIGHT}
        viewBox={`0 0 ${String(width)} ${String(HEIGHT)}`}
        role="img"
        aria-label={label}
      >
        {niceTicks(y0, y1, 5).map((t) => (
          <g key={t}>
            <line className={styles.grid} x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={`${styles.tick} ${styles.tickEnd}`} x={LEFT - 6} y={y(t) + 4}>
              {format(t, 'fraction')}
            </text>
          </g>
        ))}
        {niceTicks(x0, x1, 5).map((t) => (
          <text
            key={t}
            className={styles.tick}
            x={x(t)}
            y={HEIGHT - BOTTOM + 16}
            textAnchor="middle"
          >
            {format(t, 'fraction')}
          </text>
        ))}
        {y0 < 0 && y1 > 0 && (
          <line className={styles.base} x1={LEFT} x2={width - RIGHT} y1={y(0)} y2={y(0)} />
        )}
        <text className={styles.tick} x={width - RIGHT} y={HEIGHT - 4} textAnchor="end">
          volatility a year →
        </text>
        <text className={styles.tick} x={LEFT} y={TOP - 2}>
          ↑ return a year
        </text>
        <path className={styles.line} d={path.join('')} />
        {marks.map((m) => (
          <g key={m.name}>
            <circle className={styles.dot} cx={x(m.vol)} cy={y(m.mean)} r={5}>
              <title>{`${m.name}: ${format(m.mean, 'fraction')} a year at ${format(m.vol, 'fraction')} volatility`}</title>
            </circle>
            <line
              className={styles.grid}
              x1={x(m.vol) + 6}
              y1={y(m.mean)}
              x2={x(m.vol) + 12}
              y2={(at.get(m.name) ?? 0) - 4}
            />
            <text className={styles.tick} x={x(m.vol) + 14} y={at.get(m.name)}>
              {m.name}
            </text>
          </g>
        ))}
      </svg>
    </figure>
  );
}

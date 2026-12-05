import type { FilterCurve } from '../api/metaFilter.ts';
import { format } from '../components/formatNumber.ts';
import { scale } from '../components/plotScale.ts';
import styles from './FeatureCurve.module.css';

const W = 200;
const H = 110;
const LEFT = 30;
const BOTTOM = 14;
const TOP = 4;

const tick = (v: number) => format(v, 'number');
/** An SVG coordinate to a tenth of a unit (not a displayed number). */
const at = (v: number) => String(Math.round(v * 10) / 10);

/**
 * One feature's term in the filter's log-odds over its training values (AG6, ADR 0097): the
 * line, ± 2 posterior deviations shaded, and zero (no effect) dashed. Above zero, the feature's
 * values raise P(earn).
 */
export function FeatureCurve({ curve: c }: { curve: FilterCurve }) {
  const n = c.x.length;
  const upper = c.effect.map((e, i) => e + 2 * (c.sd[i] ?? 0));
  const lower = c.effect.map((e, i) => e - 2 * (c.sd[i] ?? 0));
  const lo = Math.min(0, ...lower);
  const hi = Math.max(0, ...upper);
  const x = scale([c.x[0] ?? 0, c.x[n - 1] ?? 1], [LEFT, W - 4]);
  const y = scale([lo, hi], [H - BOTTOM, TOP]);
  const pt = (i: number, v: number) => `${at(x(c.x[i] ?? 0))},${at(y(v))}`;
  const line = c.effect.map((e, i) => `${i === 0 ? 'M' : 'L'}${pt(i, e)}`).join('');
  const band =
    upper.map((v, i) => `${i === 0 ? 'M' : 'L'}${pt(i, v)}`).join('') +
    [...lower.keys()]
      .reverse()
      .map((i) => `L${pt(i, lower[i] ?? 0)}`)
      .join('') +
    'Z';
  return (
    <figure className={styles.figure}>
      <figcaption>
        {c.label}
        {c.slope != null && c.slope_sd != null && (
          <span className={styles.slope}>
            {' '}
            · slope {format(c.slope, 'ratio')} ± {format(c.slope_sd, 'ratio')}
          </span>
        )}
      </figcaption>
      <svg
        viewBox={`0 0 ${String(W)} ${String(H)}`}
        role="img"
        aria-label={`${c.label}: its term in the log-odds of earning, from ${tick(c.effect[0] ?? 0)} to ${tick(c.effect[n - 1] ?? 0)}`}
      >
        {n > 1 && (
          <>
            <path className={styles.band} d={band} />
            <line className={styles.zero} x1={LEFT} x2={W - 4} y1={y(0)} y2={y(0)} />
            <path className={styles.line} d={line} />
          </>
        )}
        <text className={styles.tickEnd} x={LEFT - 3} y={y(0) + 3}>
          0
        </text>
        <text className={styles.tick} x={LEFT} y={H - 2}>
          {tick(c.x[0] ?? 0)}
        </text>
        <text className={styles.tickEnd} x={W - 4} y={H - 2}>
          {tick(c.x[n - 1] ?? 0)}
        </text>
      </svg>
    </figure>
  );
}

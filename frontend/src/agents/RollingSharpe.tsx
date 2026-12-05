import { useChartWidth } from '../planner/useChartWidth.ts';
import research from '../research/Research.module.css';
import { format } from '../components/formatNumber.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';

const LEFT = 40;
const RIGHT = 8;
const H = 120;
const PAD = 12;

/** An SVG coordinate to a tenth of a pixel (not a displayed number). */
const at = (v: number) => String(Math.round(v * 10) / 10);

/**
 * The forward record's Sharpe over each 63 sessions, a year's rate (AG5, answer 88), against its
 * models' out-of-sample Sharpe (a dashed line): an edge that fades shows as a slope down.
 */
export function RollingSharpe({
  values,
  reference,
}: {
  values: readonly number[];
  reference: number | null;
}) {
  const [ref, width] = useChartWidth();
  const all = reference === null ? [...values, 0] : [...values, 0, reference];
  const [lo, hi] = extent([Math.min(...all), Math.max(...all)], 0.1);
  const y = scale([lo, hi], [H - PAD, PAD]);
  const x = (i: number) => LEFT + ((width - LEFT - RIGHT) * i) / Math.max(values.length - 1, 1);
  const d = values.map((v, i) => `${i === 0 ? 'M' : 'L'}${at(x(i))},${at(y(v))}`);
  const last = values.at(-1) ?? 0;
  return (
    <figure ref={ref} className={research.figure}>
      <svg
        width={width}
        height={H}
        viewBox={`0 0 ${String(width)} ${String(H)}`}
        role="img"
        aria-label={`Rolling Sharpe of 63 sessions: ${format(last, 'ratio')} at the last${reference !== null ? `, against ${format(reference, 'ratio')} out of sample` : ''}`}
      >
        {niceTicks(lo, hi, 3).map((t) => (
          <g key={t}>
            <line className={research.grid} x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={`${research.tick} ${research.tickEnd}`} x={LEFT - 4} y={y(t) + 3}>
              {format(t, 'ratio')}
            </text>
          </g>
        ))}
        {reference !== null && (
          <line
            className={research.base}
            x1={LEFT}
            x2={width - RIGHT}
            y1={y(reference)}
            y2={y(reference)}
          />
        )}
        <path className={research.line} d={d.join('')} />
      </svg>
    </figure>
  );
}

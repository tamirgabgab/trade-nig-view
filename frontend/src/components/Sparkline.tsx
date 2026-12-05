import styles from './Sparkline.module.css';

const WIDTH = 36;
const HEIGHT = 16;

/** Tiny line of recent closes, in a neutral colour: green and red stay for the day's change
 *  beside it (V-8), which the line's 20-day trend can contradict. */
export function Sparkline({
  values,
  width = WIDTH,
  height = HEIGHT,
}: {
  values: readonly number[];
  width?: number;
  height?: number;
}) {
  if (values.length < 2) return null;
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width;
      const y = height - 1 - ((v - low) / span) * (height - 2);
      // eslint-disable-next-line no-restricted-syntax -- SVG geometry, not a displayed number
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  return (
    <svg
      className={styles.spark}
      width={width}
      height={height}
      viewBox={`0 0 ${String(width)} ${String(height)}`}
      aria-hidden="true"
    >
      <polyline points={points} />
    </svg>
  );
}

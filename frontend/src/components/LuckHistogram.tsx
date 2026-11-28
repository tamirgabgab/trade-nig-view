import type { Luck } from '../api/research.ts';
import { formatPercent } from './formatNumber.ts';
import styles from './StrategyPanel.module.css';

const W = 300;
const H = 120;
const PAD = 8;
const TOP = 16; // room for the marker's label
const BOTTOM = 18; // room for the axis labels
const BINS = 10;
const pct = (v: number) => formatPercent(v * 100);

/** A bar with its top corners rounded and its foot square on the baseline. */
function bar(x0: number, x1: number, y: number, base: number): string {
  const r = Math.min(4, (x1 - x0) / 2, base - y);
  return `M${String(x0)},${String(base)}V${String(y + r)}Q${String(x0)},${String(y)} ${String(x0 + r)},${String(y)}H${String(x1 - r)}Q${String(x1)},${String(y)} ${String(x1)},${String(y + r)}V${String(base)}Z`;
}

/**
 * The luck check (C2): the shuffled copies' total returns in ten bins, and this run marked. A
 * bar's tooltip gives its range and count; the same counts are in the table under it.
 */
export function LuckHistogram({ luck }: { luck: Luck }) {
  const values = luck.copy_returns;
  const real = luck.total_return;
  const lo = Math.min(real, ...values);
  const hi = Math.max(real, ...values);
  const span = hi > lo ? hi - lo : 1;
  const width = span / BINS;
  const counts = Array.from({ length: BINS }, () => 0);
  for (const v of values) {
    const i = Math.min(BINS - 1, Math.floor((v - lo) / width));
    counts[i] = (counts[i] ?? 0) + 1;
  }
  const most = Math.max(1, ...counts);
  const x = (v: number) => PAD + ((v - lo) / span) * (W - 2 * PAD);
  const base = H - BOTTOM;
  const marker = x(real);
  const share = Math.round(luck.better_than * 100);
  const ranges = counts.map((n, i) => ({ from: lo + i * width, to: lo + (i + 1) * width, n }));

  return (
    <figure className={styles.histogram}>
      <svg
        viewBox={`0 0 ${String(W)} ${String(H)}`}
        role="img"
        aria-label={`Total returns of ${String(luck.copies)} shuffled copies; this run, ${pct(real)}, beat ${String(share)}% of them`}
      >
        {ranges.map((r) =>
          r.n === 0 ? null : (
            <path
              key={r.from}
              className={styles.bin}
              d={bar(x(r.from) + 1, x(r.to) - 1, base - (r.n / most) * (base - TOP), base)}
            >
              <title>{`${pct(r.from)} to ${pct(r.to)}: ${String(r.n)} copies`}</title>
            </path>
          ),
        )}
        <line className={styles.axis} x1={PAD} x2={W - PAD} y1={base} y2={base} />
        <line className={styles.marker} x1={marker} x2={marker} y1={TOP - 4} y2={base} />
        <text
          className={styles.markerLabel}
          x={Math.min(Math.max(marker, PAD + 24), W - PAD - 24)}
          y={TOP - 6}
          textAnchor="middle"
        >
          this run
        </text>
        <text className={styles.tick} x={PAD} y={H - 4}>
          {pct(lo)}
        </text>
        <text className={styles.tick} x={W - PAD} y={H - 4} textAnchor="end">
          {pct(hi)}
        </text>
      </svg>
      <figcaption>
        This run beat {share}% of {luck.copies} shuffled copies ({luck.block_days}-day blocks of its
        own daily bars, in another order).
      </figcaption>
      <details>
        <summary>Copies by total return</summary>
        <table aria-label="Shuffled copies by total return">
          <tbody>
            {ranges.map((r) => (
              <tr key={r.from}>
                <th scope="row">
                  {pct(r.from)} to {pct(r.to)}
                </th>
                <td>{r.n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

import type { Luck } from '../api/research.ts';
import { DistributionChart } from './DistributionChart.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';

const BINS = 10;

/**
 * The luck check (C2): the shuffled copies' total returns in ten bins (the app's distribution
 * chart), this run marked; the same counts in a table under it.
 */
export function LuckHistogram({ luck }: { luck: Luck }) {
  const real = luck.total_return;
  const lo = Math.min(real, ...luck.copy_returns);
  const hi = Math.max(real, ...luck.copy_returns);
  const span = hi > lo ? hi - lo : 1;
  const edges = Array.from({ length: BINS + 1 }, (_, i) => lo + (span * i) / BINS);
  const counts = Array.from({ length: BINS }, () => 0);
  for (const v of luck.copy_returns) {
    const i = Math.min(BINS - 1, Math.floor(((v - lo) / span) * BINS));
    counts[i] = (counts[i] ?? 0) + 1;
  }
  const share = formatFraction(luck.better_than);

  return (
    <div>
      <DistributionChart
        dist={{ edges, counts }}
        label={`Total returns of ${format(luck.copies, 'count')} shuffled copies; this run, ${formatFraction(real)}, beat ${share} of them`}
        marker={{ at: real, label: 'this run' }}
      />
      <p className={f.note}>
        This run beat {share} of {format(luck.copies, 'count')} shuffled copies ({luck.block_days}
        -day blocks of the days it traded, in another order).
      </p>
      <details>
        <summary>Copies by total return</summary>
        <table className={f.table} aria-label="Shuffled copies by total return">
          <tbody>
            {counts.map((n, i) => (
              <tr key={i}>
                <th scope="row">
                  {formatFraction(edges[i])} to {formatFraction(edges[i + 1])}
                </th>
                <td>{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

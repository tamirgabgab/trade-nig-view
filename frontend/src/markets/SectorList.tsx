import { ChevronRight } from 'lucide-react';

import type { MarketGroup } from '../api/markets.ts';
import { direction, inColor } from '../components/formatNumber.ts';
import { signedPercent } from '../research/format.ts';
import { SectorDot } from '../research/SectorDot.tsx';
import styles from './Markets.module.css';
import { memberValue } from './memberValue.ts';

/** The sectors on the phone (PH3), in place of a map whose tiles are too small for a finger: each
 *  one's index and what it did, the best first; a tap opens its stocks, and a stock's its chart. */
export function SectorList({
  groups,
  periods,
  period,
  onPeriod,
  onChart,
}: {
  groups: readonly MarketGroup[];
  periods: readonly string[];
  period: string;
  onPeriod: (period: string) => void;
  onChart: (symbol: string) => void;
}) {
  const value = memberValue(groups, period);
  const best = <T,>(rows: readonly T[], of: (row: T) => number | null) =>
    rows
      .map((row) => ({ row, v: of(row) }))
      .sort((a, b) => (b.v ?? -Infinity) - (a.v ?? -Infinity));
  const change = (v: number | null) => (
    <span className={styles[direction(v)]}>{v === null ? '—' : inColor(signedPercent(v))}</span>
  );
  return (
    <section className={styles.card} aria-labelledby="markets-sectors">
      <div className={styles.cardHead}>
        <h2 id="markets-sectors" className={styles.title}>
          Sectors
        </h2>
        <select
          aria-label="Period"
          value={period}
          onChange={(event) => {
            onPeriod(event.target.value);
          }}
        >
          {periods.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </div>
      <ul className={styles.sectors}>
        {best(
          groups.filter((g) => g.members.length > 0),
          (g) => g.benchmark && value(g.benchmark, g.market),
        ).map(({ row: g, v }) => (
          <li key={g.name}>
            <details>
              <summary className={styles.sector}>
                <ChevronRight size={16} aria-hidden="true" />
                <SectorDot sector={g.name} />
                <span>{g.name}</span>
                {change(v)}
              </summary>
              {best(g.members, (m) => value(m, g.market)).map(({ row: m, v: own }) => (
                <button
                  key={m.symbol}
                  type="button"
                  className={styles.member}
                  onClick={() => {
                    onChart(m.symbol);
                  }}
                >
                  <strong>{m.display}</strong>
                  <span className={styles.name}>{m.name}</span>
                  {change(own)}
                </button>
              ))}
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

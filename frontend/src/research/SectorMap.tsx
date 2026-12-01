import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { TREND_WINDOW, useSectorReturns, type Basis } from '../api/sectors.ts';
import { HEAT_FULL, signedPercent } from './format.ts';
import styles from './Research.module.css';
import { SectorTreemap } from './SectorTreemap.tsx';
import { Survivorship } from './Survivorship.tsx';

const BASIS_WORD: Record<Basis, string> = { total: 'total return', price: 'price return' };

/**
 * The sector map (G4, ADR 0083): every member of the universe as one tile, all of one size (the
 * universe has no weights), grouped by sector in a squarified treemap; a tile's colour is its
 * return over the chosen period on the returns table's scale. A tile charts its stock. The members
 * are 2026's leaders, so the survivorship warning is always shown.
 */
export function SectorMap({
  basis,
  onChart,
  onEtfs,
}: {
  basis: Basis;
  onChart: (symbol: string) => void;
  onEtfs: () => void;
}) {
  const query = useSectorReturns(basis, TREND_WINDOW);
  const [picked, setPicked] = useState<string | null>(null);
  const data = query.data;
  if (query.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(query.error)}
      </p>
    );
  }
  if (data === undefined) {
    return (
      <p className={styles.note} role="status">
        Loading the sectors…
      </p>
    );
  }
  const period =
    picked !== null && data.periods.includes(picked)
      ? picked
      : (data.periods.find((p) => p === '1M') ?? data.periods[0] ?? '');
  const full = HEAT_FULL[period] ?? 0.3;

  return (
    <>
      <div className={styles.mapBar}>
        <label className={styles.field}>
          Period
          <select
            value={period}
            onChange={(event) => {
              setPicked(event.target.value);
            }}
          >
            {data.periods.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>
        <div className={styles.legend} aria-hidden="true">
          <span>{signedPercent(-full, 0)}</span>
          <span className={styles.scale} />
          <span>{signedPercent(full, 0)}</span>
        </div>
      </div>
      {data.missing.length > 0 && (
        <p className={styles.note} role="status">
          Still downloading: {data.missing.join(', ')}. Their tiles fill in by themselves.
        </p>
      )}
      {data.failed.length > 0 && (
        <p className={styles.error} role="alert">
          No daily bars could be loaded for {data.failed.join(', ')}.
        </p>
      )}
      <Survivorship onEtfs={onEtfs} />
      <SectorTreemap
        groups={data.groups.map((g) => ({
          name: g.name,
          benchmark:
            g.benchmark === null
              ? null
              : { display: g.benchmark.display, value: g.benchmark.returns[period] ?? null },
          members: g.members.map((row) => ({
            symbol: row.symbol,
            display: row.display,
            name: row.name,
            value: row.returns[period] ?? null,
          })),
        }))}
        period={period}
        label={`The sectors' members by their ${period} ${BASIS_WORD[basis]}`}
        onChart={onChart}
      />
      <p className={styles.note}>
        Each tile is one stock of the universe, all of one size: the universe holds no weights. Its
        colour is its {period} {BASIS_WORD[basis]}: the up colour for a gain, the down colour for a
        loss, deeper for a larger move (full at {signedPercent(full, 0).replace('+', '±')}); a plain
        tile has no history that far back. A sector&apos;s title shows its ETF. A tile charts its
        stock.
      </p>
    </>
  );
}

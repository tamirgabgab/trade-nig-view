import { marketDay, valueOf, type MarketGroup, type Returns } from '../api/markets.ts';
import { HEAT_FULL, signedPercent } from '../research/format.ts';
import research from '../research/Research.module.css';
import { SectorTreemap } from '../research/SectorTreemap.tsx';
import { Survivorship } from '../research/Survivorship.tsx';
import styles from './Markets.module.css';

/**
 * The sector map (G5-3, G5-6): G4's treemap of every member, coloured by the day's change or a
 * period's return. A tile charts its stock; a sector's name opens Research.
 */
export function MarketMap({
  groups,
  periods,
  period,
  onPeriod,
  onChart,
  onResearch,
}: {
  groups: readonly MarketGroup[];
  periods: readonly string[];
  period: string;
  onPeriod: (period: string) => void;
  onChart: (symbol: string) => void;
  onResearch: () => void;
}) {
  const full = HEAT_FULL[period] ?? 0.3;
  const day = period === '1D';
  // On the day, a stock behind or ahead of its market's session is plain: not set against it.
  const sessions = new Map(groups.map((g) => [g.market, marketDay(groups, g.market).session]));
  const value = (q: Returns, market: string) =>
    day && q.session !== sessions.get(market) ? null : valueOf(q, period);
  return (
    <section className={styles.card} aria-labelledby="markets-map">
      <div className={styles.cardHead}>
        <h2 id="markets-map" className={styles.title}>
          Sectors
        </h2>
        <div className={research.mapBar}>
          <label className={research.field}>
            Period
            <select
              value={period}
              onChange={(event) => {
                onPeriod(event.target.value);
              }}
            >
              {periods.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
          <div className={research.legend} aria-hidden="true">
            <span>{signedPercent(-full, 0)}</span>
            <span className={research.scale} />
            <span>{signedPercent(full, 0)}</span>
          </div>
        </div>
      </div>
      <SectorTreemap
        groups={groups.map((g) => ({
          name: g.name,
          benchmark:
            g.benchmark === null
              ? null
              : { display: g.benchmark.display, value: value(g.benchmark, g.market) },
          members: g.members.map((row) => ({
            symbol: row.symbol,
            display: row.display,
            name: row.name,
            value: value(row, g.market),
          })),
        }))}
        period={period}
        label={`The sectors' members by their ${day ? "day's change" : `${period} total return`}`}
        onChart={onChart}
        onSector={onResearch}
      />
      <p className={styles.meta}>
        Each tile is one stock of the universe, all of one size. Its colour is its{' '}
        {day
          ? "change on its market's last session (the price, live in market hours where it is streamed)"
          : `${period} total return`}
        : the up colour for a gain, the down colour for a loss, deeper for a larger move (full at{' '}
        {signedPercent(full, 0).replace('+', '±')}); a plain tile has no value. A sector&apos;s
        title shows its ETF or index and opens Research.
      </p>
      {!day && <Survivorship />}
    </section>
  );
}

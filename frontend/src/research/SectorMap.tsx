import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { TREND_WINDOW, useSectorReturns, type Basis } from '../api/sectors.ts';
import { squarify } from '../components/treemap.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { HEAT_FULL, heat, signedPercent } from './format.ts';
import styles from './Research.module.css';
import { SectorDot } from './SectorDot.tsx';
import { Survivorship } from './Survivorship.tsx';

/** A sector's title strip above its tiles, and the gap around a tile. */
const TITLE = 22;
const GAP = 2;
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
  const [ref, width] = useChartWidth();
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
  const groups = data.groups.filter((g) => g.members.length > 0);
  const height = Math.round(Math.min(Math.max(width * 0.5, 420), 640));
  const boxes = squarify(
    groups.map((g) => g.members.length),
    { x: 0, y: 0, w: width, h: height },
  );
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
      <div
        ref={ref}
        className={styles.map}
        style={{ height }}
        role="group"
        aria-label={`The sectors' members by their ${period} ${BASIS_WORD[basis]}`}
      >
        {groups.map((group, g) => {
          const box = boxes[g];
          if (box === undefined || box.w <= 0) return null;
          const tiles = squarify(
            group.members.map(() => 1),
            { x: 0, y: 0, w: box.w - 2 * GAP, h: Math.max(box.h - TITLE - GAP, 0) },
          );
          const bench = group.benchmark;
          return (
            <div
              key={group.name}
              className={styles.mapSector}
              role="group"
              aria-label={group.name}
              style={{ left: box.x, top: box.y, width: box.w, height: box.h }}
            >
              <div className={styles.mapTitle}>
                <SectorDot sector={group.name} />
                <span className={styles.mapName}>{group.name}</span>
                {bench !== null && (
                  <span className={styles.name}>
                    {bench.display} {signedPercent(bench.returns[period] ?? null)}
                  </span>
                )}
              </div>
              {group.members.map((row, m) => {
                const tile = tiles[m];
                // A tile too small to see is left out, so no hidden button takes the focus.
                if (tile === undefined || tile.w <= GAP || tile.h <= GAP) return null;
                const value = row.returns[period] ?? null;
                const text =
                  value === null
                    ? `${row.display}, ${row.name}: its history does not reach back ${period}`
                    : `${row.display}, ${row.name}: ${signedPercent(value, 2)} over ${period}`;
                // The name starts with what the tile shows (WCAG 2.5.3); the title has the rest.
                const name =
                  value === null
                    ? `${row.display}: ${row.name}, no history back ${period}. Chart it`
                    : `${row.display} ${signedPercent(value)}: ${row.name}, ${period}. Chart it`;
                return (
                  <button
                    key={row.symbol}
                    type="button"
                    className={styles.tile}
                    aria-label={name}
                    title={text}
                    style={{
                      left: tile.x + GAP,
                      top: tile.y + TITLE,
                      width: Math.max(tile.w - GAP, 0),
                      height: Math.max(tile.h - GAP, 0),
                      background: heat(value, period),
                    }}
                    onClick={() => {
                      onChart(row.symbol);
                    }}
                  >
                    {tile.w >= 44 && tile.h >= 30 && (
                      <>
                        <span className={styles.tileSymbol}>{row.display}</span>
                        {tile.h >= 44 && value !== null && <span>{signedPercent(value)}</span>}
                      </>
                    )}
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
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

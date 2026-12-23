import { squarify } from '../components/treemap.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { heat, signedPercent } from './format.ts';
import styles from './Research.module.css';
import { SectorDot } from './SectorDot.tsx';

/** A sector's title strip above its tiles, and the gap around a tile. */
const TITLE = 22;
const GAP = 2;

export interface TreemapTile {
  symbol: string;
  display: string;
  name: string;
  /** Its return over the period, as a fraction; null: none (no history that far back). */
  value: number | null;
}

export interface TreemapGroup {
  name: string;
  /** The sector's ETF or index, shown in its title with its own return. */
  benchmark: { display: string; value: number | null } | null;
  members: TreemapTile[];
}

/**
 * The sectors' members as one squarified treemap (G4, ADR 0083; Markets, G5): every member one
 * tile, all of one size (the universe has no weights), the sectors sized by their member count;
 * a tile's colour is its return over `period` on the returns table's scale. A tile charts its
 * stock; with `onSector`, a sector's name is a button too.
 */
export function SectorTreemap({
  groups,
  period,
  label,
  onChart,
  onSector,
}: {
  groups: readonly TreemapGroup[];
  period: string;
  label: string;
  onChart: (symbol: string) => void;
  onSector?: ((name: string) => void) | undefined;
}) {
  const [ref, width] = useChartWidth();
  const day = period === '1D';
  const shown = groups.filter((g) => g.members.length > 0);
  const height = Math.round(Math.min(Math.max(width * 0.5, 420), 640));
  const boxes = squarify(
    shown.map((g) => g.members.length),
    { x: 0, y: 0, w: width, h: height },
  );
  return (
    <div ref={ref} className={styles.map} style={{ height }} role="group" aria-label={label}>
      {shown.map((group, g) => {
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
              {onSector === undefined ? (
                <span className={styles.mapName}>{group.name}</span>
              ) : (
                <button
                  type="button"
                  className={`${styles.mapName} ${styles.inline}`}
                  title="Open Sectors"
                  onClick={() => {
                    onSector(group.name);
                  }}
                >
                  {group.name}
                </button>
              )}
              {bench !== null && (
                <span className={styles.name}>
                  {bench.display} {signedPercent(bench.value)}
                </span>
              )}
            </div>
            {group.members.map((row, m) => {
              const tile = tiles[m];
              // A tile too small to see is left out, so no hidden button takes the focus.
              if (tile === undefined || tile.w <= GAP || tile.h <= GAP) return null;
              const { value } = row;
              const text =
                value === null
                  ? `${row.display}, ${row.name}: ${day ? 'not priced on its market’s day' : `its history does not reach back ${period}`}`
                  : `${row.display}, ${row.name}: ${signedPercent(value)} ${day ? 'on the day' : `over ${period}`}`;
              // The name starts with what the tile shows (WCAG 2.5.3); the title has the rest.
              const name =
                value === null
                  ? `${row.display}: ${row.name}, ${day ? 'not priced on the day' : `no history back ${period}`}. Chart it`
                  : `${row.display} ${signedPercent(value)}: ${row.name}, ${day ? 'the day' : period}. Chart it`;
              return (
                <button
                  key={row.symbol}
                  type="button"
                  className={styles.tile}
                  data-symbol-menu={row.symbol}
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
  );
}

import { format } from './formatNumber.ts';
import styles from './WatchlistHeatmap.module.css';

export interface HeatTile {
  symbol: string;
  display: string;
  /** The day's change in percent; null while unknown. */
  changePct: number | null;
}

/** A move this large (3%) gets the strongest colour. */
const FULL_MOVE = 3;

type Strength = 'subtle' | 'normal' | 'strong';

/** The share of the up or down colour, from the smallest move to FULL_MOVE, by strength (DEF3):
 *  Normal is today's 10-40%; Strong stays at most 60% so the text stays readable. */
const SHARES: Record<Strength, [number, number]> = {
  subtle: [5, 25],
  normal: [10, 40],
  strong: [20, 60],
};

/** A tile's colour: the up or down colour mixed into the surface by the size of the move (UX4: a
 *  strong day tints the tile, it does not paint it). */
function tileColor(changePct: number | null, strength: Strength = 'normal'): string {
  if (changePct === null || changePct === 0) return 'var(--color-surface-raised)';
  const [low, high] = SHARES[strength];
  const share = Math.round(low + (high - low) * Math.min(Math.abs(changePct) / FULL_MOVE, 1));
  const hue = changePct > 0 ? 'var(--color-gain-fill)' : 'var(--color-loss-fill)';
  return `color-mix(in srgb, ${hue} ${String(share)}%, var(--color-surface))`;
}

/** The watchlist's symbols as tiles coloured by the day's change; a click charts the symbol. */
export function WatchlistHeatmap({
  tiles,
  active,
  strength,
  onPick,
}: {
  tiles: readonly HeatTile[];
  active: string;
  strength: Strength;
  onPick: (symbol: string) => void;
}) {
  if (tiles.length === 0) return null;
  return (
    <section className={styles.heatmap} aria-label="Day's change heatmap">
      <h3 className={styles.title}>Day&apos;s change</h3>
      <div className={styles.grid}>
        {tiles.map((t) => (
          <button
            key={t.symbol}
            type="button"
            data-symbol-menu={t.symbol}
            className={styles.tile}
            style={{ background: tileColor(t.changePct, strength) }}
            aria-current={t.symbol === active ? 'true' : undefined}
            title={`Chart ${t.display}`}
            onClick={() => {
              onPick(t.symbol);
            }}
          >
            <span className={styles.symbol}>{t.display}</span>
            <span className={styles.change}>
              {format(t.changePct, 'percent', { signed: true })}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

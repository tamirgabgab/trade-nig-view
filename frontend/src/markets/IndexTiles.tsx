import type { IndexTile, MarketQuote } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { direction, formatPrice } from '../components/formatNumber.ts';
import { Sparkline } from '../components/Sparkline.tsx';
import { signedPercent } from '../research/format.ts';
import styles from './Markets.module.css';

const price = (q: MarketQuote) => (q.last === null ? '—' : formatPrice(q.last, 2));

/**
 * The index tiles (G5-2, G5-8): each index's last close and day, from the cache (an index is not
 * streamed, so it is as late as its source), its last 20 closes, and under a US index the ETF that
 * tracks it, priced live in market hours. The coins' tiles come first, priced live themselves at
 * their quotes' midpoint, on their UTC day (E5). A tile, or its ETF's line, charts it.
 */
export function IndexTiles({
  tiles,
  onChart,
}: {
  tiles: readonly IndexTile[];
  onChart: (symbol: string) => void;
}) {
  return (
    <ul className={styles.tiles} aria-label="Indexes">
      {tiles.map((tile) => {
        const { proxy } = tile;
        const when = tile.session === null ? '' : formatDay(tile.session);
        return (
          <li key={tile.symbol} className={styles.tile}>
            <button
              type="button"
              className={styles.tileMain}
              // The name starts with what the tile shows, in its order (WCAG 2.5.3).
              aria-label={`${tile.display} ${when} ${price(tile)} ${signedPercent(tile.change, 2)}${tile.live ? ' live' : ''}: ${tile.name}. Chart it`}
              title={
                tile.live
                  ? `${tile.name}: its quotes' midpoint now, against the close of the UTC day before`
                  : `${tile.name}: its last close, of ${when}, against the close before`
              }
              onClick={() => {
                onChart(tile.symbol);
              }}
            >
              <span className={styles.tileHead}>
                <strong>{tile.display}</strong> <span>{when}</span>
              </span>{' '}
              <span className={styles.value}>{price(tile)}</span>{' '}
              <span className={styles[direction(tile.change)]}>
                {signedPercent(tile.change, 2)}
              </span>
              {tile.live && ' live'}
              <Sparkline values={tile.spark} width={64} height={20} />
            </button>
            {proxy !== null && (
              <button
                type="button"
                className={styles.proxy}
                aria-label={`${proxy.display} ${price(proxy)} ${signedPercent(proxy.change, 2)}${proxy.live ? ' live' : ''}: ${proxy.name}. Chart it`}
                title={`${proxy.name}, which tracks ${tile.display}${proxy.live ? ': its last trade on IEX' : ''}`}
                onClick={() => {
                  onChart(proxy.symbol);
                }}
              >
                <strong>{proxy.display}</strong> <span>{price(proxy)}</span>{' '}
                <span className={styles[direction(proxy.change)]}>
                  {signedPercent(proxy.change, 2)}
                </span>
                {proxy.live && ' live'}
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}

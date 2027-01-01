import { useShownQuotes, useSymbols } from '../api/market.ts';
import { activeWatchlist, useShownWatchlists, useWatchlists } from '../api/watchlists.ts';
import { direction, format, formatPrice, inColor } from '../components/formatNumber.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { Sparkline } from '../components/Sparkline.tsx';
import { symbolName } from '../components/symbolName.ts';
import { Failed } from '../portfolio/Failed.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import styles from './Phone.module.css';

/** A watchlist on the phone (PH3): each symbol's price and change; a tap charts it. To read: the
 *  lists are made and changed on the computer. */
export function PhoneWatchlist({ onPick }: { onPick: () => void }) {
  const { error } = useWatchlists();
  const lists = useShownWatchlists();
  const active = useWatchlistStore((s) => s.active);
  const charted = useChartStore((s) => s.symbol);
  const quotes = new Map(useShownQuotes().data?.map((q) => [q.symbol, q]));
  const infos = new Map(useSymbols().data?.map((s) => [s.symbol, s]));
  if (lists === undefined)
    return error === null ? <Skeleton label="Reading the watchlists…" /> : <Failed error={error} />;
  const list = activeWatchlist(lists, active);
  return (
    <>
      <select
        className={styles.list}
        aria-label="Watchlist"
        value={list?.name}
        onChange={(event) => {
          useWatchlistStore.getState().setActive(event.target.value);
        }}
      >
        {lists.map((l) => (
          <option key={l.name}>{l.name}</option>
        ))}
      </select>
      <div className={styles.rows}>
        {list?.sections.map((section, i) => (
          <section key={i} aria-label={section.title || list.name}>
            {section.title !== '' && <h3>{section.title}</h3>}
            {section.symbols.map((symbol) => {
              const quote = quotes.get(symbol);
              const info = infos.get(symbol);
              return (
                <button
                  key={symbol}
                  type="button"
                  className={styles.row}
                  aria-current={symbol === charted || undefined}
                  onClick={() => {
                    useChartStore.getState().setSymbol(symbol);
                    onPick();
                  }}
                >
                  <span className={styles.name}>{symbolName(symbol)}</span>
                  <small>{info?.name}</small>
                  <Sparkline values={quote?.spark ?? []} />
                  <strong>
                    {quote?.last == null ? '—' : formatPrice(quote.last, info?.decimals ?? 2)}
                  </strong>
                  <span className={styles[direction(quote?.changePct ?? null)]}>
                    {quote?.changePct == null
                      ? '—'
                      : inColor(format(quote.changePct, 'percent', { signed: true }))}
                  </span>
                </button>
              );
            })}
          </section>
        ))}
      </div>
    </>
  );
}

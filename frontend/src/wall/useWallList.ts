import { usePolledOverview } from '../api/markets.ts';
import {
  activeWatchlist,
  useHoldingsWatchlists,
  useShownWatchlists,
  useWatchlists,
} from '../api/watchlists.ts';
import { moverRows } from '../markets/moverRows.ts';
import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import type { WallSource } from '../store/wallStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';

/** The most cards: a full watchlist, and what one request of quotes answers. */
export const MOST = 200;
/** The movers of a market on the wall (its card on Markets has the first five). */
const MOVERS = 30;

interface WallOption {
  group: string;
  label: string;
  source: WallSource;
}

const moversLabel = (s: Extract<WallSource, { kind: 'movers' }>) =>
  `${s.market} ${s.list === 'volume' ? 'by volume' : s.list}, ${s.period}`;

/** The day's movers, always offered; another period's or the volume's come from Markets' card. */
const MOVER_OPTIONS = ['US', 'Tel Aviv'].flatMap((market) =>
  (['up', 'down'] as const).map((list) => {
    const source = { kind: 'movers', market, list, period: '1D' } as const;
    return { group: 'Movers', label: moversLabel(source), source };
  }),
);

/** Whether two sources are one (they are plain data, with their keys in one order). */
export const sourceKey = (source: WallSource) => JSON.stringify(source);

/**
 * The wall's lists and the one on it (WV4): `symbols`, each once, in the list's own order, as many
 * as fit (`total`: how many there are); undefined while it loads or with an `error`. A watchlist
 * that is gone, or no list yet: the active watchlist.
 */
export function useWallList(wanted: WallSource | null) {
  const lists = useShownWatchlists();
  const saved = useWatchlists();
  const holdings = useHoldingsWatchlists();
  const active = useWatchlistStore((s) => s.active);
  const screen = useScreenerDraft((s) => s.result);
  const movers = usePolledOverview(wanted?.kind === 'movers');

  const source: WallSource =
    wanted !== null &&
    (wanted.kind !== 'watchlist' ||
      lists === undefined ||
      lists.some((l) => l.name === wanted.name) ||
      holdings.data === undefined) // it may be an account's, which are not in yet
      ? wanted
      : { kind: 'watchlist', name: activeWatchlist(lists ?? [], active)?.name ?? '' };

  const inLists = (names: typeof lists) =>
    names?.flatMap((l) => l.sections.flatMap((s) => s.symbols));
  let symbols: readonly string[] | undefined;
  let error: Error | null = null;
  switch (source.kind) {
    case 'watchlist':
      if (holdings.data !== undefined || lists?.some((l) => l.name === source.name) === true) {
        symbols = inLists(lists?.filter((l) => l.name === source.name));
      }
      error = lists === undefined ? saved.error : holdings.error;
      break;
    case 'holdings':
      symbols = inLists(holdings.data);
      error = holdings.error;
      break;
    case 'screener':
      symbols = screen?.rows.map((r) => r.symbol) ?? [];
      break;
    case 'movers':
      symbols =
        movers.data &&
        moverRows(movers.data.groups, source.market, source.list, source.period)
          .slice(0, MOVERS)
          .map(([r]) => r.symbol);
      error = movers.error;
      break;
    case 'symbols':
      symbols = source.symbols;
  }

  const options: WallOption[] = [
    ...(lists ?? []).map(({ name }): WallOption => ({
      group: holdings.data?.some((l) => l.name === name) === true ? 'Portfolio' : 'Watchlists',
      label: name,
      source: { kind: 'watchlist', name },
    })),
    { group: 'Portfolio', label: 'All holdings', source: { kind: 'holdings' } },
    { group: 'Screener', label: 'Screener’s result', source: { kind: 'screener' } },
    ...MOVER_OPTIONS,
  ];
  if (!options.some((o) => sourceKey(o.source) === sourceKey(source))) {
    options.push({
      group: source.kind === 'movers' ? 'Movers' : 'From a list',
      label: source.kind === 'movers' ? moversLabel(source) : 'name' in source ? source.name : '',
      source,
    });
  }
  const all = symbols && [...new Set(symbols)];
  return {
    source,
    options,
    label: options.find((o) => sourceKey(o.source) === sourceKey(source))?.label ?? '',
    symbols: all?.slice(0, MOST),
    total: all?.length ?? 0,
    error: symbols === undefined ? error : null, // what was read stays when a later read fails
  };
}

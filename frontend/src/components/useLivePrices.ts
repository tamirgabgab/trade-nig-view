import { useMemo } from 'react';

import { useLiveFeed } from '../api/live.ts';
import { useSymbols } from '../api/market.ts';
import { activeWatchlist, useWatchlists } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { shownCharts, useWorkspaceStore } from '../store/workspaceStore.ts';

/** The backend's cap on one stream's symbols. */
const MAX_SYMBOLS = 100;

/**
 * The page's live prices (A3): the active chart's symbol first, then the other charts' (G9), the
 * shown watchlist from its top, then the rest of the universe. The first 30 come trade by trade,
 * the others every 5 s. Only symbols Alpaca serves (US stocks and ETFs, with Alpaca on) are asked for; none means no stream.
 */
export function useLivePrices(): void {
  const chartSymbol = useChartStore((s) => s.symbol);
  // The other shown charts' symbols, as one string (a stable selector value).
  const others = useWorkspaceStore((s) =>
    s.charts
      .slice(0, shownCharts(s))
      .flatMap((c, i) => (i === s.active || c === null ? [] : [c.chart.symbol]))
      .join(' '),
  );
  const universe = useSymbols().data;
  const lists = useWatchlists().data;
  const activeName = useWatchlistStore((s) => s.active);
  const symbols = useMemo(() => {
    const served = new Set((universe ?? []).filter((s) => s.hasSeconds).map((s) => s.symbol));
    const listed = activeWatchlist(lists ?? [], activeName)?.sections.flatMap((s) => s.symbols);
    const charts = [chartSymbol, ...(others === '' ? [] : others.split(' '))];
    const ordered = new Set([...charts, ...(listed ?? []), ...served]);
    return [...ordered].filter((s) => served.has(s)).slice(0, MAX_SYMBOLS);
  }, [chartSymbol, others, universe, lists, activeName]);
  useLiveFeed(symbols);
}

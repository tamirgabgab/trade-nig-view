import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import type { WallRange } from '../store/wallStore.ts';
import { apiGet, isRecord, type Schemas } from './client.ts';

/** One symbol's daily history over a range (GET /api/wall, WV4). */
export type WallChart = Schemas['WallChart'];

function parseWall(body: unknown): WallChart[] {
  if (!Array.isArray(body) || !body.every((c) => isRecord(c) && 'closes' in c)) {
    throw new Error('Unexpected /api/wall response');
  }
  return body as WallChart[];
}

const fetchWall = (symbols: readonly string[], range: WallRange, points: boolean) =>
  apiGet(
    `/wall?range=${range}&points=${String(points)}&symbols=${encodeURIComponent(symbols.join(','))}`,
    parseWall,
  );

/** The cards that come on the screen together ask within this of each other. */
const TOGETHER_MS = 10;
const asking = new Map<WallRange, { symbols: string[]; answer: Promise<WallChart[]> }>();

/** One symbol's chart, in one request with the others asked at the same moment. */
async function askTogether(symbol: string, range: WallRange): Promise<WallChart> {
  let request = asking.get(range);
  if (request === undefined) {
    const symbols: string[] = [];
    const answer = new Promise((resolve) => setTimeout(resolve, TOGETHER_MS)).then(() => {
      asking.delete(range);
      return fetchWall(symbols, range, true);
    });
    request = { symbols, answer };
    asking.set(range, request);
  }
  const at = request.symbols.push(symbol) - 1;
  const chart = (await request.answer)[at];
  if (chart === undefined) throw new Error('Unexpected /api/wall response');
  return chart;
}

/** While a history is still downloading. */
const PENDING_POLL_MS = 3000;

/** How often the wall reads again: as the watchlist's prices (Settings › Market data). */
const useEvery = () => useSettingsStore((s) => s.marketData.quotes_s) * 1000;

/** A card's chart; asked only while `shown` (the card is on the screen, or near it). */
export function useWallChart(symbol: string, range: WallRange, shown: boolean) {
  const every = useEvery();
  return useQuery({
    queryKey: ['wall', range, symbol],
    queryFn: () => askTogether(symbol, range),
    enabled: shown,
    staleTime: 30_000,
    refetchInterval: (q) => (q.state.data?.pending === true ? PENDING_POLL_MS : every),
  });
}

/** The change, low and high of the whole list, with nothing to draw: for a sort by the range's
 *  change and for one scale, which cannot wait for the cards further down. */
export function useWallNumbers(symbols: readonly string[], range: WallRange, wanted: boolean) {
  const every = useEvery();
  return useQuery({
    queryKey: ['wall', range, 'numbers', [...symbols].sort()],
    queryFn: () => fetchWall(symbols, range, false),
    enabled: wanted && symbols.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    refetchInterval: (q) => (q.state.data?.some((c) => c.pending) ? PENDING_POLL_MS : every),
  });
}

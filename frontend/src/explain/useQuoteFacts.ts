import type { Quote, SymbolInfo } from '../api/market.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { quoteFacts } from './quoteFacts.ts';

/** Where a shown quote comes from; nothing of a symbol in replay (its closes are after the bar). */
export function useQuoteFacts(info: SymbolInfo | undefined, quote: Quote | undefined) {
  const timeZone = useDisplayTimeZone();
  const replayed = useReplayStore(replayedSymbol);
  if (info === undefined || quote === undefined || replayed === info.symbol) return {};
  return quoteFacts(info, quote, timeZone);
}

import { useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';
import { LEDGER_KEY } from './ledger.ts';

/** What a symbol's page (WV7, ADR 0272) asks for beside its parts' own answers. */
export type SymbolPageData = Schemas['SymbolPage'];

/** The bell's messages and the board move on their own. */
const POLL_MS = 15_000;

/** Under the ledger's key: a transaction or a thesis typed can be a new spelling of the symbol. */
export type SymbolPageQuery = ReturnType<typeof useSymbolPage>;
export const useSymbolPage = (symbol: string) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'symbol-page', symbol],
    queryFn: ({ signal }) =>
      apiGet(
        `/symbol-page?symbol=${encodeURIComponent(symbol)}`,
        (b) => checked(b, 'names', 'symbol page') as SymbolPageData,
        { signal },
      ),
    refetchInterval: POLL_MS,
  });

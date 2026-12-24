import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';
import { settled } from './settled.ts';

/**
 * The user's earnings date of a symbol and whether a planned trade holds it (DT8, ADR 0128):
 * `GET/PUT/DELETE /api/earnings/{symbol}` and `POST /api/earnings/check`. A warning, never a block;
 * with no date the answer is "unknown", never a silent pass.
 */
export type EarningsDate = Schemas['EarningsDate'];
export type EarningsWhen = NonNullable<EarningsDate['when']>;
export type EarningsCheck = Schemas['EarningsCheckOut'];
export type TradeSpan = Schemas['TradeSpan'];
export type EarningsCheckIn = Schemas['EarningsCheckIn'];

function parseOut(body: unknown): Schemas['EarningsOut'] {
  if (!isRecord(body) || !('report' in body)) throw new Error('Unexpected earnings response');
  return body as Schemas['EarningsOut'];
}

const key = (symbol: string) => ['earnings', symbol];

export const useEarnings = (symbol: string) =>
  useQuery({
    queryKey: key(symbol),
    queryFn: ({ signal }) =>
      apiGet(`/earnings/${encodeURIComponent(symbol)}`, parseOut, { signal }),
  });

/** Enter or forget a symbol's date; each refreshes the date and every check of it. */
export function useEarningsActions(symbol: string) {
  const client = useQueryClient();
  // The pre-trade check (Check) lists the earnings warning too.
  const settle = settled(() =>
    Promise.all(
      [['earnings'], ['trade-size']].map((queryKey) => client.invalidateQueries({ queryKey })),
    ),
  );
  const path = `/earnings/${encodeURIComponent(symbol)}`;
  const save = useMutation({
    mutationFn: (report: EarningsDate) => apiPut(path, report, parseOut),
    onSettled: settle,
  });
  const clear = useMutation({ mutationFn: () => apiDelete(path), onSettled: settle });
  return { save, clear };
}

/** Whether the drawn trade holds the symbol's next report. */
export const useEarningsCheck = (query: EarningsCheckIn | null) =>
  useQuery({
    queryKey: ['earnings', query?.symbol, 'check', query],
    enabled: query !== null,
    queryFn: ({ signal }) =>
      apiPost(
        '/earnings/check',
        query,
        (b) => {
          if (!isRecord(b) || !('status' in b)) throw new Error('Unexpected earnings check');
          return b as EarningsCheck;
        },
        { signal },
      ),
  });

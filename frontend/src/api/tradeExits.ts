import { useQuery } from '@tanstack/react-query';

import { apiGet, isRecord, type Schemas } from './client.ts';

/**
 * The Trade plan's exit rules (DT3, ADR 0124): the stop of a rule and the target as R for the
 * drawing, on the symbol's tick, with every refusal and its fix and the spread floor's check.
 */
export type Exits = Schemas['ExitsResponse'];
export type ExitRule = 'manual' | 'range_mid' | 'range_edge' | 'percent' | 'atr' | 'price';

export interface ExitsQuery {
  symbol: string;
  interval: string;
  adjusted: boolean;
  time: number;
  entry: number;
  target: number;
  stop: number;
  cursor: number | null;
  rule: ExitRule;
  minutes: number;
  percent: number;
  k: number;
  price: number | null;
  targetR: number | null;
  targetPrice: number | null;
  flatBy: string | null;
  spreadMultiple: number;
}

function parse(body: unknown): Exits {
  if (!isRecord(body) || !Array.isArray(body['refusals']) || !isRecord(body['spread'])) {
    throw new Error('Unexpected exits response');
  }
  return body as Exits;
}

export function useExits(query: ExitsQuery | null) {
  return useQuery({
    queryKey: ['trade-plan-exits', query],
    enabled: query !== null,
    staleTime: 60_000,
    queryFn: ({ signal }) => {
      if (query === null) throw new Error('no exits query');
      const params = new URLSearchParams({
        symbol: query.symbol,
        interval: query.interval,
        adjusted: String(query.adjusted),
        time: String(query.time),
        entry: String(query.entry),
        target: String(query.target),
        stop: String(query.stop),
        rule: query.rule,
        minutes: String(query.minutes),
        percent: String(query.percent),
        k: String(query.k),
        spread_multiple: String(query.spreadMultiple),
      });
      const optional = {
        cursor: query.cursor,
        price: query.price,
        target_r: query.targetR,
        target_price: query.targetPrice,
        flat_by: query.flatBy,
      };
      for (const [key, value] of Object.entries(optional)) {
        if (value !== null) params.set(key, String(value));
      }
      return apiGet(`/trade-plan/exits?${params.toString()}`, parse, { signal });
    },
  });
}

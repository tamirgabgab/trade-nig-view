import { useQuery } from '@tanstack/react-query';

import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * Trading halts (E8, ADR 0078), `GET /api/halts`: the universe's US stocks and ETFs still halted
 * and those resumed in the last minutes, recorded from Alpaca's statuses while the app runs, for
 * the badges of the watchlist and the chart's legend.
 */

export interface Halt {
  symbol: string;
  kind: 'halt' | 'luld';
  reason: string;
  /** UTC epoch seconds, the SIP's time. */
  start: number;
  /** Its resumption; null while still halted. */
  end: number | null;
}

export interface Halts {
  state: Schemas['HaltsOut']['state'];
  /** How late the statuses come (the delayed feed's 15 minutes). */
  delayS: number;
  /** The newest halt of each symbol listed. */
  bySymbol: ReadonlyMap<string, Halt>;
}

function parseHalt(item: unknown): Halt | null {
  if (!isRecord(item)) return null;
  const f = fieldsOf<Schemas['HaltOut']>(item);
  const [symbol, kind, reason, start, end] = [
    f('symbol'),
    f('kind'),
    f('reason'),
    f('start'),
    f('end'),
  ];
  if (
    typeof symbol !== 'string' ||
    (kind !== 'halt' && kind !== 'luld') ||
    typeof reason !== 'string' ||
    typeof start !== 'number' ||
    (end !== null && typeof end !== 'number')
  ) {
    return null;
  }
  return { symbol, kind, reason, start, end };
}

const STATES: readonly Halts['state'][] = ['off', 'connecting', 'live', 'error'];

export function parseHalts(body: unknown): Halts {
  if (isRecord(body)) {
    const f = fieldsOf<Schemas['HaltsOut']>(body);
    const [state, delay, list] = [f('state'), f('delay_s'), f('halts')];
    const known = STATES.find((s) => s === state);
    if (known !== undefined && typeof delay === 'number' && Array.isArray(list)) {
      const halts = list.map(parseHalt);
      if (halts.every((h) => h !== null)) {
        // In the order they began: a symbol's newest halt is the one shown.
        return { state: known, delayS: delay, bySymbol: new Map(halts.map((h) => [h.symbol, h])) };
      }
    }
  }
  throw new Error('Unexpected /api/halts response');
}

const HALTS_POLL_MS = 15_000;

/** Polls the halts: one query for every badge on the page. */
export function useHalts() {
  return useQuery({
    queryKey: ['halts'],
    queryFn: ({ signal }) => apiGet('/halts', parseHalts, { signal }),
    refetchInterval: HALTS_POLL_MS,
    staleTime: HALTS_POLL_MS,
  });
}

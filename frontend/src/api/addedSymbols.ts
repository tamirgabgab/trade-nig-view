import { apiDelete, apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { parseSymbols, type SymbolInfo } from './market.ts';

/** One Tel Aviv share or ETF of Yahoo's search (XY11b, GET /api/symbols/tase). */
export interface TaseFound {
  symbol: string;
  name: string;
  type: 'stock' | 'etf';
  /** Already in the universe (curated or added): opened, not added. */
  known: boolean;
}

/** What adding a Tel Aviv security would give (GET /api/symbols/tase/{symbol}). */
export interface TasePreview {
  info: SymbolInfo;
  first: string;
  last: string;
  bars: number;
  dropped: number;
  openDays: number | null;
  unpricedDays: number | null;
}

/** The universe's section of the added securities (the backend's ``ADDED_GROUP``). */
export const ADDED_GROUP = 'Added';

const text = (value: unknown, name: string): string => {
  if (typeof value !== 'string') throw new Error(`Unexpected ${name}`);
  return value;
};
const count = (value: unknown): number | null => (typeof value === 'number' ? value : null);

function parseFound(body: unknown): TaseFound[] {
  if (!Array.isArray(body)) throw new Error('Unexpected search answer');
  return body.map((item: unknown) => {
    if (!isRecord(item)) throw new Error('Unexpected search entry');
    const field = fieldsOf<Schemas['TaseFound']>(item);
    return {
      symbol: text(field('symbol'), 'symbol'),
      name: text(field('name'), 'name'),
      type: field('type') === 'etf' ? 'etf' : 'stock',
      known: field('known') === true,
    };
  });
}

function parsePreview(body: unknown): TasePreview {
  if (!isRecord(body)) throw new Error('Unexpected preview');
  const field = fieldsOf<Schemas['TasePreview']>(body);
  const [info] = parseSymbols([field('info')]);
  if (info === undefined) throw new Error('Unexpected preview');
  return {
    info,
    first: text(field('first'), 'first'),
    last: text(field('last'), 'last'),
    bars: count(field('bars')) ?? 0,
    dropped: count(field('dropped')) ?? 0,
    openDays: count(field('open_days')),
    unpricedDays: count(field('unpriced_days')),
  };
}

const path = (symbol: string) => encodeURIComponent(symbol);

/** Yahoo's search for `query` (one request to Yahoo, on an explicit Search). */
export const searchTase = (query: string, signal: AbortSignal) =>
  apiGet(`/symbols/tase?query=${encodeURIComponent(query)}`, parseFound, { signal });

/** `symbol`'s history read from Yahoo, as adding it would give. */
export const previewTase = (symbol: string, signal: AbortSignal) =>
  apiGet(`/symbols/tase/${path(symbol)}`, parsePreview, { signal });

/** Add `symbol` to the universe (the server reads it from Yahoo again). */
export const addTase = (symbol: string) =>
  apiPost('/symbols/added', { symbol }, (body) => {
    const [info] = parseSymbols([body]);
    if (info === undefined) throw new Error('Unexpected added symbol');
    return info;
  });

/** Remove an added symbol; a 409 says where it is still used. */
export const removeAdded = (symbol: string) => apiDelete(`/symbols/added/${path(symbol)}`);

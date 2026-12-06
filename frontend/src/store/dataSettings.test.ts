import { describe, expect, it } from 'vitest';

import openapi from '../api/openapi.json?raw';
import {
  BARS_EVERY,
  FIRST_YEAR,
  FX_SOURCES,
  MARKET_DATA_DEFAULTS,
  PROVIDERS,
  QUOTE_SECONDS,
  RANGES,
  STORAGE_DEFAULTS,
} from './dataSettings.ts';

interface Property {
  default?: unknown;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  anyOf?: Property[];
  items?: Property;
}
const schemas = (
  JSON.parse(openapi) as {
    components: { schemas: Record<string, { properties: Record<string, Property> }> };
  }
).components.schemas;
const property = (schema: string, field: string) => {
  const p = schemas[schema]?.properties[field];
  if (p === undefined) throw new Error(`${schema}.${field} is not in the API`);
  return p.anyOf?.[0] ?? p;
};

/** The backend's model is the one source; these copies must say the same (DEF5, ADR 0129). */
describe('Market data and Storage say what the backend says', () => {
  it('every default', () => {
    for (const [schema, defaults] of [
      ['MarketData', MARKET_DATA_DEFAULTS],
      ['Storage', STORAGE_DEFAULTS],
    ] as const) {
      for (const [field, value] of Object.entries(defaults)) {
        if (field === 'backfill_from') continue;
        expect(schemas[schema]?.properties[field]?.default ?? null, field).toEqual(value);
      }
    }
    for (const k of ['h1', 'm5', 'm1'] as const) {
      expect(property('BackfillFrom', k).default).toBe(MARKET_DATA_DEFAULTS.backfill_from[k]);
      expect(property('BackfillFrom', k).minimum).toBe(FIRST_YEAR);
    }
  });

  it('every range and every choice', () => {
    for (const [field, [lo, hi]] of Object.entries(RANGES)) {
      const p = property(field in STORAGE_DEFAULTS ? 'Storage' : 'MarketData', field);
      expect([p.minimum, p.maximum], field).toEqual([lo, hi]);
    }
    expect(property('MarketData', 'quotes_s').enum).toEqual([...QUOTE_SECONDS]);
    expect(property('MarketData', 'fx_source').enum).toEqual([...FX_SOURCES]);
    expect(property('MarketData', 'providers').items?.enum).toEqual([...PROVIDERS]);
    expect(property('Storage', 'bars_every').enum).toEqual([...BARS_EVERY]);
  });
});

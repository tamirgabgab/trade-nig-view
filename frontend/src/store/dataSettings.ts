import { isRecord, type Schemas } from '../api/client.ts';
import { oneOf } from '../components/formatNumber.ts';

/**
 * Settings › Market data and Storage (DEF5, ADR 0129), in the settings document's own names. A
 * null field is `.env`'s value (shown beside it); every default is the app's behaviour before
 * DEF5. The sanitizers keep exactly what the backend accepts (`app.models.settings`), so a save
 * is never refused for a value of these sections (the second backup folder is checked on its
 * own, `saveBackupDir`).
 */

export type MarketData = Required<Omit<Schemas['MarketData'], 'backfill_from'>> & {
  backfill_from: Required<Schemas['BackfillFrom']>;
};
export type Storage = Required<Schemas['Storage']>;
export type ProviderId = 'yahoo' | 'alpaca' | 'tiingo';

export const PROVIDERS: readonly ProviderId[] = ['yahoo', 'alpaca', 'tiingo'];
export const QUOTE_SECONDS = [3, 5, 10, 15, 30, 60] as const;
export const FX_SOURCES = ['boi', 'yahoo'] as const;
export const BARS_EVERY = ['daily', 'weekly', 'monthly', 'never'] as const;
/** The first year the backfill can reach (Alpaca's intraday history). */
export const FIRST_YEAR = 2016;

/** [min, max] of each number, as the backend's model says. */
export const RANGES = {
  minute_cache_s: [10, 300],
  bars_cache_min: [1, 60],
  macro_hours: [1, 24],
  news_min: [1, 60],
  background_min: [5, 60],
  backup_hour: [0, 23],
  keep_daily: [1, 30],
  keep_weekly: [0, 12],
  keep_monthly: [0, 36],
  bars_keep: [1, 5],
  memory_gb: [0.5, 16],
  history_bars: [50_000, 1_000_000],
} as const;
type Ranged = keyof typeof RANGES;

export const MARKET_DATA_DEFAULTS: MarketData = {
  providers: null,
  offline: false,
  quotes_s: 60,
  minute_cache_s: 60,
  bars_cache_min: null,
  macro_hours: null,
  news_min: 5,
  backfill_from: { h1: FIRST_YEAR, m5: FIRST_YEAR, m1: FIRST_YEAR },
  fx_source: 'boi',
  background_min: 15,
};

export const STORAGE_DEFAULTS: Storage = {
  backup_hour: null,
  keep_daily: 7,
  keep_weekly: 4,
  keep_monthly: 12,
  bars_every: 'weekly',
  bars_keep: 2,
  backup_dir: null,
  memory_gb: 2,
  history_bars: 250_000,
};

/** `v` when it is a number in `key`'s range (whole where the backend wants an int). */
function ranged(key: Ranged, v: unknown): number | undefined {
  const [lo, hi] = RANGES[key];
  const whole = key !== 'memory_gb';
  return typeof v === 'number' && v >= lo && v <= hi && (!whole || Number.isInteger(v))
    ? v
    : undefined;
}

function year(v: unknown): number {
  const now = new Date().getFullYear();
  return typeof v === 'number' && Number.isInteger(v) && v >= FIRST_YEAR && v <= now
    ? v
    : FIRST_YEAR;
}

/** The provider order: null (`.env`'s), or 1-3 known providers, each once. */
function providers(v: unknown): ProviderId[] | null {
  if (!Array.isArray(v) || v.length === 0) return null;
  const known = v.filter((p): p is ProviderId => PROVIDERS.some((k) => k === p));
  return known.length === v.length && new Set(known).size === known.length ? known : null;
}

export function sanitizeMarketData(raw: unknown): MarketData {
  const r = isRecord(raw) ? raw : {};
  const D = MARKET_DATA_DEFAULTS;
  const from = isRecord(r['backfill_from']) ? r['backfill_from'] : {};
  return {
    providers: providers(r['providers']),
    offline: r['offline'] === true,
    quotes_s: QUOTE_SECONDS.find((q) => q === r['quotes_s']) ?? D.quotes_s,
    minute_cache_s: ranged('minute_cache_s', r['minute_cache_s']) ?? D.minute_cache_s,
    bars_cache_min: ranged('bars_cache_min', r['bars_cache_min']) ?? null,
    macro_hours: ranged('macro_hours', r['macro_hours']) ?? null,
    news_min: ranged('news_min', r['news_min']) ?? D.news_min,
    backfill_from: { h1: year(from['h1']), m5: year(from['m5']), m1: year(from['m1']) },
    fx_source: oneOf(FX_SOURCES, r['fx_source'], D.fx_source),
    background_min: ranged('background_min', r['background_min']) ?? D.background_min,
  };
}

export function sanitizeStorage(raw: unknown): Storage {
  const r = isRecord(raw) ? raw : {};
  const D = STORAGE_DEFAULTS;
  const dir = r['backup_dir'];
  return {
    backup_hour: ranged('backup_hour', r['backup_hour']) ?? null,
    keep_daily: ranged('keep_daily', r['keep_daily']) ?? D.keep_daily,
    keep_weekly: ranged('keep_weekly', r['keep_weekly']) ?? D.keep_weekly,
    keep_monthly: ranged('keep_monthly', r['keep_monthly']) ?? D.keep_monthly,
    bars_every: oneOf(BARS_EVERY, r['bars_every'], D.bars_every),
    bars_keep: ranged('bars_keep', r['bars_keep']) ?? D.bars_keep,
    backup_dir: typeof dir === 'string' && dir.length >= 1 && dir.length <= 1024 ? dir : null,
    memory_gb: ranged('memory_gb', r['memory_gb']) ?? D.memory_gb,
    history_bars: ranged('history_bars', r['history_bars']) ?? D.history_bars,
  };
}

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, type RenderResult } from '@testing-library/react';
import type { ReactElement } from 'react';
import { CONSTANT_RESULT } from './plannerConstantBody.ts';

/** Render with a fresh QueryClient (no retries, no cache sharing between tests), given back. */
export function renderWithQuery(ui: ReactElement): RenderResult & { client: QueryClient } {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return { ...render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>), client };
}

/** Stub global fetch with a single JSON response. */
export function stubFetchJson(status: number, body: unknown): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    ),
  );
}

export const BACKUPS = {
  folder: 'data/backups',
  mirror: null,
  backups: [],
  encrypts: false,
  plain: 0,
  sealed: 0,
  warning: null,
};

/** Settings › Market data and Storage's facts (DEF5): Alpaca's key set, Tiingo's not; never a
 *  key, only whether it is there. */
export const SETTINGS_STATUS = {
  providers: [
    { id: 'yahoo', key: 'none', command: null, active: true },
    { id: 'alpaca', key: 'set', command: '.\\scripts\\alpaca-keys.ps1', active: false },
    { id: 'tiingo', key: 'not set', command: 'Add TIINGO_API_KEY to .env', active: false },
  ],
  started_providers: ['yahoo'],
  offline: false,
  offline_forced: false,
  defaults: { providers: ['yahoo'], refresh_s: 300, macro_s: 21_600, backup_dir: null },
  sizes: { app_db: 2_500_000, bars_db: 480_000_000, backups: 12_000_000 },
  usd_ils: { day: '2026-12-04', rate: 3.712, source: 'boi' },
  can_undo_clear: false,
};

const DEFAULTS: Record<string, () => Route> = {
  '/api/settings/status': () => ({ body: SETTINGS_STATUS }),
  '/api/watchlists': () => ({ body: defaultWatchlists() }),
  '/api/planner/scenarios': () => ({ body: { scenarios: [] } }),
  // Claude is off unless a test turns it on (the backend has no key).
  '/api/assistant': () => ({ body: { enabled: false, models: [] } }),
  '/api/research': () => ({ body: [] }),
  '/api/ideas': () => ({ body: [] }),
  // No thesis and no rule of the user's own (RM9) unless a test stubs its own.
  '/api/ledger/theses': () => ({ body: { symbols: [], next_review: '2099-01-05' } }),
  '/api/ledger/reviews': () => ({ body: [] }),
  '/api/ledger/rules/check': () => ({ body: [] }),
  // No corporate-actions check (as without Alpaca) unless a test stubs its own.
  '/api/data-quality/actions': () => () => Promise.resolve(new Response(null, { status: 204 })),
  // No backfill and no stored checks (as with OFFLINE=1) unless a test stubs its own.
  '/api/backfill': () => ({
    body: {
      enabled: false,
      available: false,
      running: false,
      blocked: false,
      current: null,
      done_days: 0,
      total_days: 0,
      free_bytes: 0,
      rows: [],
    },
  }),
  '/api/data-quality/actions/all': () => ({ body: { enabled: false, rows: [] } }),
  // No trading halts recorded (as without Alpaca) unless a test stubs its own.
  '/api/halts': () => ({ body: { state: 'off', detail: '', delay_s: 900, halts: [] } }),
  // No backup yet and no warning (M0) unless a test stubs its own.
  '/api/backups': () => ({ body: BACKUPS }),
  // The live accounts' notes (AG2): none unless a test stubs its own.
  '/api/accounts/notes': () => ({ body: { seq: 0, log: [] } }),
  // Compare asks for its pair at constant rates (CR2) after every run of an apartment.
  '/api/planner/constant': () => ({ body: CONSTANT_RESULT }),
  // No review (AG7) and no ticket explained yet, unless a test stubs its own.
  '/api/reviews': () => ({ body: [] }),
  // An empty notification centre (UT4) unless a test stubs its own.
  '/api/inbox': () => ({ body: { messages: [], unread: 0, more: false } }),
  '/api/today': () => ({ body: emptyToday() }),
  ...Object.fromEntries(
    ['day', 'swing', 'position', 'long_term'].map((p) => [
      `/api/recommendations/${p}/why`,
      () => ({ body: null }),
    ]),
  ),
  // No leaderboard families (the Strategy tab shows a note) unless a test stubs its own.
  ...Object.fromEntries(
    ['day', 'swing', 'position', 'long_term'].map((p) => [
      `/api/leaderboard/${p}`,
      () => ({
        body: { profile: p, families: [], defaults: null, run: null, sectors: [], saved: [] },
      }),
    ]),
  ),
};

/** Today (UT5) with nothing in any block. */
export const emptyToday = () => ({
  since: 1_797_000_000,
  now: 1_797_086_400,
  session: '2026-12-11',
  fired: [],
  accounts: [],
  journal: [],
  calendar: [],
  upcoming: {
    events: [],
    pending: [],
    not_covered: [],
    known: {},
    start: '2026-12-12',
    end: '2026-12-26',
  },
  proposals: [],
  problems: [],
  movers: [],
  portfolio: { added: [], imported: [], holdings: [] },
});

type Route =
  | { status?: number; body: unknown }
  | ((url: URL, init: RequestInit | undefined) => Promise<Response>);

/**
 * Stub global fetch with responses chosen by URL path prefix, e.g. `{ '/api/health': {...} }`.
 * Unknown paths answer 404 so a missing stub fails loudly.
 */
export function stubApi(routes: Record<string, Route>): void {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      const parsed = new URL(url, 'http://localhost');
      // The built-in Default watchlist (the universe's groups) and no saved planner scenario,
      // unless a test stubs its own.
      const route = routes[parsed.pathname] ?? DEFAULTS[parsed.pathname]?.();
      if (route === undefined) {
        return Promise.resolve(new Response('{"detail":"no stub"}', { status: 404 }));
      }
      if (typeof route === 'function') return route(parsed, init);
      return Promise.resolve(
        new Response(JSON.stringify(route.body), {
          status: route.status ?? 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
}

/**
 * A background run (M8) that ends at once: `start` answers that it is done, and its result,
 * read under `results`, is `result`. `sent` receives the request it was started with.
 */
export function jobRoutes(
  start: string,
  results: string,
  result: unknown,
  sent?: (init: RequestInit | undefined) => void,
): Record<string, Route> {
  return {
    [start]: (_url, init) => {
      sent?.(init);
      return jsonResponse({
        id: 'job',
        state: 'done',
        done_pct: 100,
        left_seconds: null,
      });
    },
    [`${results}/job`]: { body: result },
  };
}

/** JSON response helper for function routes. */
export function jsonResponse(body: unknown, status = 200): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

export const HEALTH_OK = { status: 'ok', version: '0.1.0', offline: false, providers: [] };

export const SYMBOLS = [
  {
    symbol: '^GSPC',
    display: 'SPX',
    name: 'S&P 500 Index',
    type: 'index',
    group: 'Indices',
    exchange: 'SNP',
    has_volume: false,
    decimals: 2,
  },
  {
    symbol: 'AAPL',
    display: 'AAPL',
    name: 'Apple Inc.',
    type: 'stock',
    group: 'Stocks',
    exchange: 'NASDAQ',
    has_volume: true,
    decimals: 2,
    sector: 'Information Technology',
    industry: 'Technology Hardware',
    about: 'iPhone, Mac and services',
  },
  {
    symbol: 'TSLA',
    display: 'TSLA',
    name: 'Tesla, Inc.',
    type: 'stock',
    group: 'Stocks',
    exchange: 'NASDAQ',
    has_volume: true,
    decimals: 2,
  },
  {
    symbol: 'GBPUSD=X',
    display: 'GBPUSD',
    name: 'British Pound / US Dollar',
    type: 'forex',
    group: 'Forex',
    exchange: 'FX',
    has_volume: false,
    decimals: 5,
  },
];

export const QUOTES = [
  {
    symbol: '^GSPC',
    time: '2026-11-20',
    last: 6910.39,
    change: -265.44,
    change_pct: -3.699,
    stale: false,
    error: null,
  },
  {
    symbol: 'AAPL',
    time: '2026-11-20',
    last: 342.56,
    change: -6.65,
    change_pct: -1.904,
    stale: false,
    error: null,
    spark: [330, 335, 349.21, 342.56],
    day_low: 340.1,
    day_high: 350.2,
    low_52w: 250,
    high_52w: 360,
  },
  {
    symbol: 'TSLA',
    time: null,
    last: null,
    change: null,
    change_pct: null,
    stale: false,
    error: 'No data for TSLA: yahoo: rate limited',
  },
  {
    symbol: 'GBPUSD=X',
    time: '2026-11-20',
    last: 1.308094,
    change: 0.000611,
    change_pct: 0.047,
    stale: false,
    error: null,
  },
];

/** Three daily AAPL bars: up day, down day, up day. */
export const AAPL_BARS = [
  { time: '2026-11-18', open: 340, high: 345, low: 338.5, close: 344.1, volume: 51_200_000 },
  { time: '2026-11-19', open: 344, high: 350.2, low: 343, close: 349.21, volume: 48_700_000 },
  { time: '2026-11-20', open: 348, high: 349, low: 340.1, close: 342.56, volume: 62_350_000 },
];

/** A GET /api/bars body (snake_case, as the backend sends it). */
export function barsBody(symbol: string, interval: string, bars: unknown[]) {
  return {
    symbol,
    interval,
    adjusted: true,
    timezone: 'America/New_York',
    source: 'fixtures',
    stale: false,
    has_more_before: false,
    warnings: [],
    bars,
  };
}

/** GET /api/indicators body: the four core moving averages (snake_case, as the backend sends). */
function maSpec(id: string, name: string, length: number, color: string) {
  return {
    id,
    version: 1,
    name,
    short_name: id.toUpperCase(),
    category: 'moving_averages',
    category_label: 'Moving averages',
    overlay: true,
    inputs: ['open', 'high', 'low', 'close'],
    params: [
      {
        name: 'length',
        type: 'int',
        default: length,
        label: 'Length',
        min: 1,
        max: 5000,
        step: 1,
        options: [],
      },
      {
        name: 'source',
        type: 'source',
        default: 'close',
        label: 'Source',
        min: null,
        max: null,
        step: null,
        options: ['close', 'open', 'high', 'low', 'hl2', 'hlc3', 'ohlc4', 'hlcc4'],
      },
      {
        name: 'offset',
        type: 'int',
        default: 0,
        label: 'Offset',
        min: 0,
        max: 500,
        step: 1,
        options: [],
      },
    ],
    outputs: [
      { name: 'ma', label: id.toUpperCase(), plot: 'line', color, line_width: 2, style: {} },
    ],
    levels: [],
    learn_slug: id,
    description: `${name} of the source.`,
  };
}

export const INDICATORS = [
  maSpec('sma', 'Simple Moving Average', 9, '#2962FF'),
  maSpec('ema', 'Exponential Moving Average', 9, '#FF6D00'),
  maSpec('wma', 'Weighted Moving Average', 9, '#00BCD4'),
  maSpec('smma', 'Smoothed Moving Average', 7, '#AB47BC'),
];

const MA_TYPE_OPTIONS = ['sma', 'ema', 'hma'];

function maTypeParam(name: string, label: string) {
  return {
    name,
    type: 'enum',
    default: 'sma',
    label,
    min: null,
    max: null,
    step: null,
    options: MA_TYPE_OPTIONS,
    option_labels: ['SMA', 'EMA', 'HMA (Hull)'],
  };
}

function lengthParam(name: string, label: string, value: number) {
  return { name, type: 'int', default: value, label, min: 1, max: 5000, step: 1, options: [] };
}

/** A composite with an enum per average and a markers output (backend `ma_cross`). */
export const MA_CROSS_SPEC = {
  id: 'ma_cross',
  version: 1,
  name: 'Moving Average Cross',
  short_name: 'MA Cross',
  category: 'moving_averages',
  category_label: 'Moving averages',
  overlay: true,
  inputs: ['open', 'high', 'low', 'close', 'volume'],
  params: [
    maTypeParam('fast_type', 'Fast MA type'),
    lengthParam('fast_length', 'Fast length', 9),
    maTypeParam('slow_type', 'Slow MA type'),
    lengthParam('slow_length', 'Slow length', 21),
  ],
  outputs: [
    { name: 'fast', label: 'Fast', plot: 'line', color: '#FF6D00', line_width: 2, style: {} },
    { name: 'slow', label: 'Slow', plot: 'line', color: '#2962FF', line_width: 2, style: {} },
    {
      name: 'crosses',
      label: 'Crosses',
      plot: 'markers',
      color: '#089981',
      line_width: 2,
      style: { up: '#089981', down: '#F23645' },
    },
  ],
  levels: [],
  learn_slug: 'ma-cross',
  description: 'Fast and slow averages with arrows where they cross.',
};

/** What GET /api/watchlists returns before any list is saved: SYMBOLS by group. */
export function defaultWatchlists() {
  const sections: { title: string; symbols: string[] }[] = [];
  for (const info of SYMBOLS) {
    const section = sections.find((s) => s.title === info.group);
    if (section === undefined) sections.push({ title: info.group, symbols: [info.symbol] });
    else section.symbols.push(info.symbol);
  }
  return {
    watchlists: [{ name: 'Default', revision: 0, updated_at: '', schema_version: 1, sections }],
  };
}

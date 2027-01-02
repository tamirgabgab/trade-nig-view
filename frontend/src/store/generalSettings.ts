import { INTERVALS, type Interval } from '../api/bars.ts';
import { isRecord } from '../api/client.ts';
import { oneOf } from '../components/formatNumber.ts';
import { PAGE_TABS, type PageTab } from '../routes.ts';
import { SIDEBAR_TABS, VIEW_ORDER, type View } from './uiStore.ts';

/**
 * Settings › General (DEF3, ADR 0123): how the app starts and tells the user things. The values
 * live in `settingsStore` (`general`) and the document's `general` section; this module holds
 * their shape, defaults (today's behaviour) and sanitizer.
 */

/** Where the app opens: a view of the switch (not these pages of the rail or of links), or the last. */
const RAIL_ONLY = [
  'calendar',
  'screener',
  'portfolio',
  'wall',
  'day',
  'symbol',
  'status',
  'alerts',
] as const;
type RailPage = (typeof RAIL_ONLY)[number];
export type StartView = Exclude<View, RailPage> | 'last';
export const START_VIEWS: readonly StartView[] = [
  ...VIEW_ORDER.filter(
    (v): v is Exclude<View, RailPage> => !(RAIL_ONLY as readonly View[]).includes(v),
  ),
  'last',
];
/** The pages with a start tab (the portfolio opens on its first). */
type TabbedView = keyof GeneralSettings['startTabs'];
type StartTab<V extends TabbedView> = PageTab<V> | 'last';

export const CONFIRMS = ['never', 'bulk', 'always'] as const;
export type Confirm = (typeof CONFIRMS)[number];
/** Seconds a toast stays; null = until closed. */
export const TOAST_SECONDS = [3, 5, 8, 10, 15] as const;
type ToastSeconds = (typeof TOAST_SECONDS)[number] | null;

export interface Sounds {
  alert: boolean;
  run: boolean;
  board: boolean;
  /** 0-100. */
  volume: number;
}

/** Browser notifications by kind (while the tab is hidden). */
export interface Notify {
  alerts: boolean;
  accounts: boolean;
  board: boolean;
  runs: boolean;
}

/** Every button the right rail can show (UT2, ADR 0182): the side panel's tabs, Learn and the
 *  pages. */
export const RAIL_ITEMS = [
  ...SIDEBAR_TABS,
  'learn',
  'calendar',
  'screener',
  'board',
  'portfolio',
  'today',
  'wall',
  'status',
] as const;
export type RailItem = (typeof RAIL_ITEMS)[number];

export interface Rail {
  /** Names beside the icons (about 180 px wide). */
  names: boolean;
  /** The buttons it shows, in their order; the rest are under More tabs. */
  pinned: RailItem[];
}

/** Today's cards (DH6, ADR 0296), in their first order: what is, then what is new. */
export const TODAY_CARDS = [
  'portfolio',
  'upcoming',
  'goals',
  'fired',
  'accounts',
  'journal',
  'calendar',
  'proposals',
  'problems',
  'movers',
] as const;
export type TodayCard = (typeof TODAY_CARDS)[number];
export const TODAY_SPANS = ['1M', '1Y', 'All'] as const;

/** Today as a home page: its cards' order, those not shown, and the portfolio's small chart. */
interface TodayLayout {
  order: TodayCard[];
  hidden: TodayCard[];
  /** The value in shekels, or the growth beside the benchmark's. */
  chart: 'value' | 'growth';
  span: (typeof TODAY_SPANS)[number];
}

/** The most symbols the market strip holds (QW6), as the backend's `STRIP_MAX`. */
export const STRIP_MAX = 4;

/** The market strip in the pages' top bar (QW6): its symbols, in their order. */
interface MarketStrip {
  show: boolean;
  symbols: string[];
}

export interface GeneralSettings {
  startView: StartView;
  startTabs: {
    research: StartTab<'research'>;
    planner: StartTab<'planner'>;
    agents: StartTab<'agents'>;
  };
  agentsNewest: boolean;
  restoreSession: boolean;
  startSymbol: string;
  startInterval: Interval;
  confirm: Confirm;
  toastSeconds: ToastSeconds;
  sounds: Sounds;
  notify: Notify;
  rail: Rail;
  /** A symbol's quick look opens after a rest on its row (QW6); off: by its key alone. */
  quickLook: boolean;
  strip: MarketStrip;
  /** The last "Mark all as seen" on Today (UT5, UTC s); null: never (Today looks a day back). */
  todaySeen: number | null;
  today: TodayLayout;
  /** The Planner tabs whose run has shown its assumptions open once (UT7); later runs fold them. */
  plannerSeen: PageTab<'planner'>[];
}

export const GENERAL_DEFAULTS: GeneralSettings = {
  startView: 'chart',
  startTabs: { research: 'returns', planner: 'market', agents: 'home' },
  agentsNewest: true,
  restoreSession: true,
  startSymbol: 'AAPL',
  startInterval: '1D',
  confirm: 'bulk',
  toastSeconds: 5,
  sounds: { alert: false, run: false, board: false, volume: 60 },
  notify: { alerts: true, accounts: true, board: true, runs: false },
  rail: {
    names: false,
    pinned: [
      'watchlist',
      'data',
      'alerts',
      'tradeplan',
      'strategy',
      'news',
      'chat',
      'learn',
      'today',
      'portfolio',
      'calendar',
    ],
  },
  quickLook: true,
  strip: { show: true, symbols: ['^GSPC', 'BTC-USD', 'ILS=X'] },
  todaySeen: null,
  today: { order: [...TODAY_CARDS], hidden: [], chart: 'value', span: '1Y' },
  plannerSeen: [],
};

const tabOf = <V extends TabbedView>(view: V, v: unknown): StartTab<V> => {
  const ids = [...PAGE_TABS[view].map(([id]) => id), 'last'] as StartTab<V>[];
  return ids.find((id) => id === v) ?? GENERAL_DEFAULTS.startTabs[view];
};
const flag = (v: unknown, fallback: boolean) => (typeof v === 'boolean' ? v : fallback);
const flags = <T extends object>(raw: unknown, defaults: T): T => {
  const r = isRecord(raw) ? raw : {};
  return Object.fromEntries(
    Object.entries(defaults).map(([k, d]) => [k, typeof d === 'boolean' ? flag(r[k], d) : d]),
  ) as T;
};

/** Where the app opens with no address (DEF3): the start view and each page's start tab, or the
 *  last visit's (`last`, kept by uiStore; a tab it never had is the page's first). */
export function startPlace(
  general: GeneralSettings,
  last: { view: View; pageTabs: Partial<Record<View, string>> },
): { view: View; pageTabs: Partial<Record<View, string>> } {
  const pageTabs: Partial<Record<View, string>> = {};
  for (const view of Object.keys(general.startTabs) as TabbedView[]) {
    const tab = general.startTabs[view] === 'last' ? last.pageTabs[view] : general.startTabs[view];
    if (tab !== undefined) pageTabs[view] = tab;
  }
  if (general.startView !== 'last') return { view: general.startView, pageTabs };
  // A symbol's page is the symbol it was left on (WV7).
  const { symbol } = last.pageTabs;
  return { view: last.view, pageTabs: symbol === undefined ? pageTabs : { ...pageTabs, symbol } };
}

/** Only well-formed values survive; anything else is today's default. */
export function sanitizeGeneral(raw: unknown): GeneralSettings {
  const r = isRecord(raw) ? raw : {};
  const D = GENERAL_DEFAULTS;
  const tabs = isRecord(r['startTabs']) ? r['startTabs'] : {};
  const sounds = isRecord(r['sounds']) ? r['sounds'] : {};
  const volume = sounds['volume'];
  const symbol = r['startSymbol'];
  const toast = r['toastSeconds'];
  const seen = r['todaySeen'];
  return {
    startView: oneOf<StartView>(START_VIEWS, r['startView'], D.startView),
    startTabs: {
      research: tabOf('research', tabs['research']),
      planner: tabOf('planner', tabs['planner']),
      agents: tabOf('agents', tabs['agents']),
    },
    agentsNewest: flag(r['agentsNewest'], D.agentsNewest),
    restoreSession: flag(r['restoreSession'], D.restoreSession),
    startSymbol:
      typeof symbol === 'string' && symbol.length > 0 && symbol.length <= 20
        ? symbol
        : D.startSymbol,
    startInterval: oneOf(INTERVALS, r['startInterval'], D.startInterval),
    confirm: oneOf(CONFIRMS, r['confirm'], D.confirm),
    toastSeconds:
      toast === null ? null : (TOAST_SECONDS.find((s) => s === toast) ?? D.toastSeconds),
    sounds: {
      ...flags(sounds, D.sounds),
      volume:
        typeof volume === 'number' && Number.isInteger(volume) && volume >= 0 && volume <= 100
          ? volume
          : D.sounds.volume,
    },
    notify: flags(r['notify'], D.notify),
    rail: sanitizeRail(r['rail']),
    quickLook: flag(r['quickLook'], D.quickLook),
    strip: sanitizeStrip(r['strip']),
    todaySeen: typeof seen === 'number' && seen >= 0 ? seen : null,
    today: sanitizeToday(r['today']),
    plannerSeen: Array.isArray(r['plannerSeen'])
      ? PAGE_TABS.planner
          .map(([tab]) => tab)
          .filter((tab) => (r['plannerSeen'] as unknown[]).includes(tab))
      : [],
  };
}

function sanitizeStrip(raw: unknown): MarketStrip {
  const r = isRecord(raw) ? raw : {};
  const D = GENERAL_DEFAULTS.strip;
  const symbols = r['symbols'];
  return {
    show: flag(r['show'], D.show),
    symbols: Array.isArray(symbols)
      ? [
          ...new Set(
            (symbols as unknown[]).filter((s): s is string => typeof s === 'string' && s !== ''),
          ),
        ].slice(0, STRIP_MAX)
      : D.symbols,
  };
}

/** The ids of `all` that `raw` names, once each, in its order. */
const picked = <T extends string>(all: readonly T[], raw: unknown): T[] =>
  Array.isArray(raw)
    ? [...new Set(raw as unknown[])].filter((v): v is T => all.includes(v as T))
    : [];

function sanitizeToday(raw: unknown): TodayLayout {
  const r = isRecord(raw) ? raw : {};
  const D = GENERAL_DEFAULTS.today;
  return {
    // A card the document does not name yet goes last.
    order: [...new Set([...picked(TODAY_CARDS, r['order']), ...TODAY_CARDS])],
    hidden: picked(TODAY_CARDS, r['hidden']),
    chart: oneOf(['value', 'growth'] as const, r['chart'], D.chart),
    span: oneOf(TODAY_SPANS, r['span'], D.span),
  };
}

/** Portfolio pinned to a rail saved before DP1, after Today or last, as the backend's
 *  `settings_v8_to_v9` moves the document. */
export function withPortfolio(pinned: RailItem[]): RailItem[] {
  if (pinned.includes('portfolio')) return pinned;
  const at = pinned.includes('today') ? pinned.indexOf('today') + 1 : pinned.length;
  return pinned.toSpliced(at, 0, 'portfolio');
}

function sanitizeRail(raw: unknown): Rail {
  const r = isRecord(raw) ? raw : {};
  const pinned = r['pinned'];
  return {
    names: flag(r['names'], GENERAL_DEFAULTS.rail.names),
    pinned: Array.isArray(pinned)
      ? RAIL_ITEMS.filter((id) => pinned.includes(id)).sort(
          (a, b) => pinned.indexOf(a) - pinned.indexOf(b),
        )
      : GENERAL_DEFAULTS.rail.pinned,
  };
}

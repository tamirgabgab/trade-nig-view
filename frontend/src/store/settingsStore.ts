import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import {
  AGENTS_DEFAULTS,
  CLAUDE_DEFAULTS,
  sanitizeAgents,
  sanitizeClaude,
  type Agents,
  type ClaudeSettings,
} from './agentSettings.ts';
import {
  BACKTESTS_DEFAULTS,
  CALCULATIONS_DEFAULTS,
  sanitizeBacktests,
  sanitizeCalculations,
  type Backtests,
  type Calculations,
  withNewRate,
} from './calcSettings.ts';
import { DISPLAY_TIME_ZONE } from '../chart/timeZone.ts';
import {
  DATE_DEFAULTS,
  sanitizeDates,
  setDateSettings,
  type DateSettings,
} from '../components/dateSettings.ts';
import {
  CURRENCY_DEFAULTS,
  NUMBER_DEFAULTS,
  oneOf,
  sanitizeCurrency,
  sanitizeNumbers,
  setAmountsHidden,
  setCurrencySettings,
  setNumberSettings,
  type CurrencySettings,
  type NumberSettings,
} from '../components/formatNumber.ts';
import {
  GENERAL_DEFAULTS,
  sanitizeGeneral,
  withPortfolio,
  type GeneralSettings,
} from './generalSettings.ts';
import { PRIVACY_DEFAULTS, sanitizePrivacy, type PrivacySettings } from './privacySettings.ts';
import {
  NOTIFICATION_DEFAULTS,
  sanitizeNotifications,
  type NotificationSettings,
} from './notificationSettings.ts';
import {
  PORTFOLIO_DEFAULTS,
  sanitizePortfolio,
  type PortfolioSettings,
} from './portfolioSettings.ts';
import { QUANT_DEFAULTS, sanitizeQuant, type QuantSettings } from './quantSettings.ts';
import { PLANNER_DEFAULTS, sanitizePlanner, type PlannerSettings } from './plannerSettings.ts';
import { EQUITY_SETTINGS_DEFAULTS, sanitizeEquity, type EquitySettings } from './equitySettings.ts';
import {
  MARKET_DATA_DEFAULTS,
  STORAGE_DEFAULTS,
  sanitizeMarketData,
  sanitizeStorage,
  type MarketData,
  type Storage,
} from './dataSettings.ts';
import { BACKDROPS, type Backdrop } from './backdrops.ts';
import { CHART_DEFAULTS, sanitizeChartDefaults, type ChartDefaults } from './chartDefaults.ts';
import { KNOB_DEFAULTS, sanitizeKnobs } from '../components/setupHistoryView.ts';
import {
  CLOCK_DEFAULTS,
  EXIT_KNOB_DEFAULTS,
  sanitizeClock,
  sanitizeExitKnobs,
  type ClockKnobs,
  type ExitKnobs,
} from '../components/exitRulesView.ts';
import type { SetupKnobs } from '../api/setupHistory.ts';
import {
  CHECK_DEFAULTS,
  SIZING_DEFAULTS,
  sanitizeCheck,
  sanitizeSizing,
  type CheckKnobs,
  type SizingKnobs,
} from '../components/sizingView.ts';
import {
  ALERT_DEFAULTS,
  SCAN_DEFAULTS,
  sanitizeAlertKnobs,
  sanitizeScan,
  type AlertKnobs,
  type ScanKnobs,
} from '../components/scanView.ts';
import { NEWS_DEFAULTS, sanitizeNewsKnobs, type NewsKnobs } from '../components/newsView.ts';
import { ODDS_DEFAULTS, sanitizeOddsKnobs, type OddsKnobs } from '../components/oddsView.ts';
import { sanitizeWhyKnobs, WHY_DEFAULTS, type WhyKnobs } from '../components/whyView.ts';
import {
  JOURNAL_DEFAULTS,
  sanitizeJournalKnobs,
  type JournalKnobs,
} from '../components/journalView.ts';
import { DESK_DEFAULTS, sanitizeDeskKnobs, type DeskKnobs } from '../desk/deskSettings.ts';

/** 'exchange' = the charted symbol's own exchange time zone. */
export const TIME_ZONES = [
  'exchange',
  'UTC',
  'Asia/Jerusalem',
  'America/New_York',
  'America/Chicago',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Tokyo',
  'Asia/Hong_Kong',
  'Australia/Sydney',
] as const;
export type TimeZoneSetting = (typeof TIME_ZONES)[number];

const COLOR = /^#[0-9a-f]{6}$/i;

/** The one interactive hue (styles/tokens.css, data-accent); 'theme' is the preset's own (ER3). */
export const ACCENTS = ['theme', 'blue', 'purple', 'teal', 'amber'] as const;
export type Accent = (typeof ACCENTS)[number];
/** Text size: a factor on every text token. */
export const TEXT_SCALES = [0.9, 1, 1.1, 1.25, 1.4] as const;
export type TextScale = (typeof TEXT_SCALES)[number];
export { BACKDROPS, type Backdrop };
/** The watchlist heatmap: off, or the strength of its tint. */
export const HEATMAPS = ['off', 'subtle', 'normal', 'strong'] as const;
export type Heatmap = (typeof HEATMAPS)[number];
/** DEF3 (ADR 0123): the interface's look, each on the root as a data-* attribute. */
export const DENSITIES = ['compact', 'comfortable'] as const;
export const MOTIONS = ['system', 'reduced', 'full'] as const;
export const PNL_PAIRS = ['green_red', 'reverse', 'blue_orange', 'my_colors'] as const;
export const FOCUS_RINGS = ['thin', 'bold'] as const;
export const FONTS = ['system', 'segoe', 'calibri', 'arial', 'verdana', 'tahoma'] as const;
export const NUMBER_FONTS = ['text', 'mono', 'consolas', 'cascadia'] as const;
export const CORRELATIONS = ['blue_orange', 'purple_teal'] as const;
export const TONES = ['normal', 'bold'] as const;
/** The chart's own text when set apart from Text size (px). */
export const CHART_TEXT_RANGE = [10, 16] as const;

/** The DEF3 look (the document's `appearance` fields of DEF3). */
export interface InterfaceLook {
  density: (typeof DENSITIES)[number];
  motion: (typeof MOTIONS)[number];
  pnl: (typeof PNL_PAIRS)[number];
  /** My colors' two (QW1); null = the theme's green or red. */
  gainColor: string | null;
  lossColor: string | null;
  focus: (typeof FOCUS_RINGS)[number];
  font: (typeof FONTS)[number];
  numberFont: (typeof NUMBER_FONTS)[number];
  /** px, or null to follow Text size. */
  chartText: number | null;
  correlation: (typeof CORRELATIONS)[number];
  tone: (typeof TONES)[number];
}

/** How much an image background is dimmed (0.7-0.95) and blurred (0-12 px). */
export const DIM_RANGE = [0.7, 0.95] as const;
export const BLUR_MAX = 12;

interface Persisted extends InterfaceLook {
  timeZone: TimeZoneSetting;
  /** Candle colours; null = the theme's up/down colour. */
  upColor: string | null;
  downColor: string | null;
  lastPriceLine: boolean;
  volume: boolean;
  /** Volume in the bottom 15% of the price pane, fainter (else 20%). */
  quietVolume: boolean;
  accent: Accent;
  textScale: TextScale;
  backdrop: Backdrop;
  /** ER6: `backdrop` behind Today's and Markets' cards too (the static kinds, half as strong). */
  pageBackdrop: boolean;
  /** ER6: on Amber terminal, monospace numbers and amber candles (rising ones hollow). */
  terminalMode: boolean;
  /** The symbol and interval written large behind the bars. */
  watermark: boolean;
  /** A faint green or red tint of the chart by the day's change. */
  pulse: boolean;
  /** Watchlist tiles coloured by the day's change, under the list (off, or their strength). */
  heatmap: Heatmap;
  imageDim: number;
  imageBlur: number;
  /** Settings › Numbers (DEF1): how every number is written. */
  numbers: NumberSettings;
  /** Settings › Dates & time (DEF2), bar the time zone (`timeZone` above). */
  dates: DateSettings;
  /** Settings › Currency (DEF2). */
  currency: CurrencySettings;
  /** Settings › General (DEF3). */
  general: GeneralSettings;
  /** Settings › Day trading (DT1): the setup history's knobs. */
  setupHistory: SetupKnobs;
  /** Settings › Chart (DEF4): the look of every chart and what a new chart opens with. */
  chart: ChartDefaults;
  /** Settings › Day trading (DT2): the Trade plan's session clock. */
  sessionClock: ClockKnobs;
  /** Settings › Day trading (DT3): the Trade plan's exit rules. */
  exits: ExitKnobs;
  /** Settings › Day trading (DT4): sizing's account, limits, Kelly and evidence ladder. */
  sizing: SizingKnobs;
  /** Settings › Day trading (DT5): the pre-trade check's day limits and entry window. */
  check: CheckKnobs;
  /** Settings › Day trading (DT6): the ORB scan's range, volume, side, ranking and symbols. */
  scan: ScanKnobs;
  /** Settings › Day trading (DT7): what a new alert of the plan and the clock starts with. */
  alerts: AlertKnobs;
  /** Settings › Market data (DEF5): providers, refresh times, backfill depth, the dollar. */
  marketData: MarketData;
  /** Settings › Storage (DEF5): the backups and the limits. */
  storage: Storage;
  /** Settings › Day trading (DT8): MOVING's threshold, the tags shown, the days back. */
  news: NewsKnobs;
  /** Settings › Keys & privacy (DEF11): the log level. */
  privacy: PrivacySettings;
  /** Settings › Quant (QB1): the residual's window, half-life band and s-score levels. */
  quant: QuantSettings;
  /** Settings › Portfolio (XY14, XY15): the plan's smallest trade, the tax base, the warnings. */
  portfolio: PortfolioSettings;
  /** Settings › Notifications (NT1): Telegram, each kind's channels, quiet hours, the cap. */
  notifications: NotificationSettings;
  /** Settings › Day trading (DT11): the ranges' coverages, the calibration, the minimums. */
  probabilities: OddsKnobs;
  /** Settings › Day trading (DT12): how far and how finely the decision's flip is searched. */
  why: WhyKnobs;
  /** Settings › Day trading (DT13): the decision journal's bins and minimums. */
  journal: JournalKnobs;
  /** Settings › Day trading (DT14): the Desk's recording conditions and hidden steps. */
  desk: DeskKnobs;
  /** Settings › Calculations (DEF6): how a run's metrics are computed, resamples, holdout. */
  calculations: Calculations;
  /** Settings › Backtests (DEF6): what the run forms open with. */
  backtests: Backtests;
  /** Settings › Agents (DEF7): a new account's, a new board's and the service's defaults. */
  agents: Agents;
  /** Settings › Claude (DEF7): each task's model and effort, the answer's length, the budget. */
  claude: ClaudeSettings;
  /** Settings › Planner (DEF8): what a new plan's forms open with and follow. */
  planner: PlannerSettings;
  /** Settings › Equity (DEF9): a new Equity plan's and a chart's first Equity panel's defaults. */
  equity: EquitySettings;
}

export interface SettingsState extends Persisted {
  set: (patch: Partial<Persisted>) => void;
}

const DEFAULTS: Persisted = {
  timeZone: DISPLAY_TIME_ZONE,
  upColor: null,
  downColor: null,
  lastPriceLine: true,
  volume: true,
  quietVolume: true,
  accent: 'theme',
  textScale: 1,
  backdrop: 'solid',
  pageBackdrop: false,
  terminalMode: false,
  watermark: true,
  pulse: true,
  heatmap: 'normal',
  imageDim: 0.85,
  imageBlur: 0,
  numbers: NUMBER_DEFAULTS,
  dates: DATE_DEFAULTS,
  currency: CURRENCY_DEFAULTS,
  general: GENERAL_DEFAULTS,
  density: 'compact',
  motion: 'system',
  pnl: 'green_red',
  gainColor: null,
  lossColor: null,
  focus: 'thin',
  font: 'system',
  numberFont: 'text',
  chartText: null,
  correlation: 'blue_orange',
  tone: 'normal',
  setupHistory: KNOB_DEFAULTS,
  chart: CHART_DEFAULTS,
  sessionClock: CLOCK_DEFAULTS,
  exits: EXIT_KNOB_DEFAULTS,
  sizing: SIZING_DEFAULTS,
  check: CHECK_DEFAULTS,
  scan: SCAN_DEFAULTS,
  alerts: ALERT_DEFAULTS,
  marketData: MARKET_DATA_DEFAULTS,
  storage: STORAGE_DEFAULTS,
  news: NEWS_DEFAULTS,
  privacy: PRIVACY_DEFAULTS,
  quant: QUANT_DEFAULTS,
  portfolio: PORTFOLIO_DEFAULTS,
  notifications: NOTIFICATION_DEFAULTS,
  probabilities: ODDS_DEFAULTS,
  why: WHY_DEFAULTS,
  journal: JOURNAL_DEFAULTS,
  desk: DESK_DEFAULTS,
  calculations: CALCULATIONS_DEFAULTS,
  backtests: BACKTESTS_DEFAULTS,
  agents: AGENTS_DEFAULTS,
  claude: CLAUDE_DEFAULTS,
  planner: PLANNER_DEFAULTS,
  equity: EQUITY_SETTINGS_DEFAULTS,
};

const inRange = (v: unknown, lo: number, hi: number) =>
  typeof v === 'number' && v >= lo && v <= hi ? v : undefined;

/** Only well-formed settings survive from storage; anything else is the default. */
export function sanitizePersisted(persisted: unknown): Persisted {
  const r = isRecord(persisted) ? persisted : {};
  const color = (v: unknown) => (typeof v === 'string' && COLOR.test(v) ? v : null);
  return {
    timeZone: TIME_ZONES.find((z) => z === r['timeZone']) ?? DEFAULTS.timeZone,
    upColor: color(r['upColor']),
    downColor: color(r['downColor']),
    lastPriceLine: r['lastPriceLine'] !== false,
    volume: r['volume'] !== false,
    quietVolume: r['quietVolume'] !== false,
    accent: ACCENTS.find((a) => a === r['accent']) ?? DEFAULTS.accent,
    textScale: TEXT_SCALES.find((t) => t === r['textScale']) ?? DEFAULTS.textScale,
    backdrop: BACKDROPS.find((b) => b === r['backdrop']) ?? DEFAULTS.backdrop,
    pageBackdrop: r['pageBackdrop'] === true,
    terminalMode: r['terminalMode'] === true,
    watermark: r['watermark'] !== false,
    pulse: r['pulse'] !== false,
    // Before DEF3 the heatmap was on or off.
    heatmap:
      typeof r['heatmap'] === 'boolean'
        ? r['heatmap']
          ? 'normal'
          : 'off'
        : oneOf(HEATMAPS, r['heatmap'], DEFAULTS.heatmap),
    imageDim: inRange(r['imageDim'], DIM_RANGE[0], DIM_RANGE[1]) ?? DEFAULTS.imageDim,
    imageBlur: inRange(r['imageBlur'], 0, BLUR_MAX) ?? DEFAULTS.imageBlur,
    numbers: sanitizeNumbers(r['numbers']),
    dates: sanitizeDates(r['dates']),
    currency: sanitizeCurrency(r['currency']),
    general: sanitizeGeneral(r['general']),
    density: oneOf(DENSITIES, r['density'], DEFAULTS.density),
    motion: oneOf(MOTIONS, r['motion'], DEFAULTS.motion),
    pnl: oneOf(PNL_PAIRS, r['pnl'], DEFAULTS.pnl),
    gainColor: color(r['gainColor']),
    lossColor: color(r['lossColor']),
    focus: oneOf(FOCUS_RINGS, r['focus'], DEFAULTS.focus),
    font: oneOf(FONTS, r['font'], DEFAULTS.font),
    numberFont: oneOf(NUMBER_FONTS, r['numberFont'], DEFAULTS.numberFont),
    chartText:
      typeof r['chartText'] === 'number' && Number.isInteger(r['chartText'])
        ? (inRange(r['chartText'], CHART_TEXT_RANGE[0], CHART_TEXT_RANGE[1]) ?? null)
        : null,
    correlation: oneOf(CORRELATIONS, r['correlation'], DEFAULTS.correlation),
    tone: oneOf(TONES, r['tone'], DEFAULTS.tone),
    setupHistory: sanitizeKnobs(r['setupHistory']),
    chart: sanitizeChartDefaults(r['chart']),
    sessionClock: sanitizeClock(r['sessionClock']),
    exits: sanitizeExitKnobs(r['exits']),
    sizing: sanitizeSizing(r['sizing']),
    check: sanitizeCheck(r['check']),
    scan: sanitizeScan(r['scan']),
    alerts: sanitizeAlertKnobs(r['alerts']),
    marketData: sanitizeMarketData(r['marketData']),
    storage: sanitizeStorage(r['storage']),
    news: sanitizeNewsKnobs(r['news']),
    privacy: sanitizePrivacy(r['privacy']),
    quant: sanitizeQuant(r['quant']),
    portfolio: sanitizePortfolio(r['portfolio']),
    notifications: sanitizeNotifications(r['notifications']),
    probabilities: sanitizeOddsKnobs(r['probabilities']),
    why: sanitizeWhyKnobs(r['why']),
    journal: sanitizeJournalKnobs(r['journal']),
    desk: sanitizeDeskKnobs(r['desk']),
    calculations: sanitizeCalculations(r['calculations']),
    backtests: sanitizeBacktests(r['backtests']),
    agents: sanitizeAgents(r['agents']),
    claude: sanitizeClaude(r['claude']),
    planner: sanitizePlanner(r['planner']),
    equity: sanitizeEquity(r['equity']),
  };
}

/** Chart and appearance settings (the gear in the top bar), remembered between visits. */
export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      set: (patch) => {
        set(patch);
      },
    }),
    {
      name: 'chartlab.settings',
      version: 5,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): Persisted => sanitizePersisted(s),
      // v2 (ER3): blue was the default, so a copy saved before it holds the theme's own, as the
      // backend's settings_v3_to_v4 moves the document. v3 (BT1): the rate's default was 0, as
      // settings_v4_to_v5 moves it. v4 (WV6): notifications were kept 30 days. v5 (DP1): Portfolio
      // is a button of the rail.
      migrate: (persisted, version) => {
        const s = sanitizePersisted(persisted);
        if (version < 2 && s.accent === 'blue') s.accent = 'theme';
        if (version < 3) s.calculations = withNewRate(s.calculations);
        if (version < 4 && s.notifications.inbox_days === 30)
          s.notifications = { ...s.notifications, inbox_days: NOTIFICATION_DEFAULTS.inbox_days };
        if (version < 5) {
          const { rail } = s.general;
          s.general = { ...s.general, rail: { ...rail, pinned: withPortfolio(rail.pinned) } };
        }
        return s;
      },
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);

// The formatters write with the store's settings, from the first render on.
function apply(s: Persisted): void {
  setNumberSettings(s.numbers);
  setDateSettings(s.dates);
  setCurrencySettings(s.currency);
  setAmountsHidden(s.privacy.hide_amounts);
}

/** The top bar's button and Alt+Shift+M (QW5). */
export function toggleAmounts(): void {
  const { privacy, set } = useSettingsStore.getState();
  set({ privacy: { ...privacy, hide_amounts: !privacy.hide_amounts } });
}
apply(useSettingsStore.getState());
useSettingsStore.subscribe(apply);

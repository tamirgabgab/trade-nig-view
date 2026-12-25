import { isRecord, type Schemas } from '../api/client.ts';
import { HHMM } from '../components/exitRulesView.ts';

/**
 * Settings › Notifications (NT1, ADR 0162): Telegram, each kind of alert's channels, the quiet
 * hours, the day's cap, when an unsent message is stale, and the "back up" and "alive" messages;
 * NT2 (ADR 0165): the watchers' cap of watcher × symbol pairs, their re-arm bars and the nightly
 * research check's time. NT6 (ADR 0169): how often the Watch board's prices move.
 * The copies are checked against the backend's model (`notificationSettings.test.ts`); the
 * sanitizer keeps exactly what the backend accepts.
 */
export type Channels = Schemas['Channels'];
export type AlertKind = NonNullable<Schemas['Fired']['kind']>;
export type FollowUpPlan = Schemas['FollowUpPlan'];
export type FollowUpSettings = Required<Schemas['FollowUpSettings']>;
export type NotificationSettings = Omit<
  Required<Schemas['Notifications']>,
  'channels' | 'follow_up'
> & {
  channels: Record<AlertKind, Channels>;
  follow_up: FollowUpSettings;
};

/** Each kind as the alerts panel names it. */
export const ALERT_KINDS: readonly (readonly [AlertKind, string])[] = [
  ['price', 'Price'],
  ['indicator', 'Indicator'],
  ['time', 'Time of day'],
  ['bell', 'Opening bell'],
  ['move', '% move'],
  ['orb', 'ORB trigger'],
  ['break', 'Correlation break'],
  ['plan', 'Alert my plan'],
  ['drawing', 'Drawing'],
  ['watcher', 'Watcher'],
  ['follow_up', 'Follow-up'],
];
export const CHANNELS: readonly (readonly [keyof Channels, string])[] = [
  ['app', 'App'],
  ['sound', 'Sound'],
  ['browser', 'Browser'],
  ['telegram', 'Telegram'],
];

const ALL_ON: Channels = { app: true, sound: true, browser: true, telegram: true };

/** A firing's shadow trade (NT4, ADR 0167): 10 bars long, no stop or target. */
export const PLAN_DEFAULTS: FollowUpPlan = {
  on: true,
  side: 'long',
  horizon: 10,
  by_days: false,
  stop: null,
  target: null,
  exit: 'none',
  exit_expr: null,
  benchmark: null,
};
export const FOLLOW_UP_DEFAULTS: FollowUpSettings = {
  plan: PLAN_DEFAULTS,
  check_ins: ['1h', '1d', '1w'],
  minimum: 20,
  spread_us_pct: 0.02,
  spread_tase_pct: 0.1,
  spread_coin_pct: 0.05,
  benchmark_us: 'SPY',
  benchmark_tase: '^TA125.TA',
  benchmark_coin: 'BTC-USD',
  keep_days: 0,
};
/** A check-in's delay: a count and m, h, d or w (the backend's `DELAY`). */
export const DELAY = /^[1-9]\d{0,2}[mhdw]$/;

export const NOTIFICATION_DEFAULTS: NotificationSettings = {
  telegram: true,
  channels: Object.fromEntries(ALERT_KINDS.map(([k]) => [k, ALL_ON])) as Record<
    AlertKind,
    Channels
  >,
  quiet: true,
  quiet_from: '00:00',
  quiet_to: '07:00',
  quiet_drop: false,
  daily_cap: 50,
  stale_hours: 6,
  gap_message: true,
  gap_minutes: 30,
  alive: true,
  alive_at: '08:00',
  watcher_cap: 1000,
  watcher_rearm_bars: 3,
  research_at: '06:00',
  board_price_s: 2,
  money: true,
  follow_up: FOLLOW_UP_DEFAULTS,
  inbox_days: 365,
};

type Ranged =
  | 'daily_cap'
  | 'stale_hours'
  | 'gap_minutes'
  | 'watcher_cap'
  | 'watcher_rearm_bars'
  | 'board_price_s'
  | 'inbox_days';
type Clock = 'quiet_from' | 'quiet_to' | 'alive_at' | 'research_at';
type Switch = 'telegram' | 'quiet' | 'quiet_drop' | 'gap_message' | 'alive' | 'money';
/** Whole numbers, [min, max] as the backend's model says. */
export const NOTIFICATION_RANGES: Record<Ranged, readonly [number, number]> = {
  daily_cap: [1, 1000],
  stale_hours: [1, 48],
  gap_minutes: [5, 1440],
  watcher_cap: [10, 10_000],
  watcher_rearm_bars: [1, 50],
  board_price_s: [1, 30],
  inbox_days: [1, 365],
};

/** The channels a firing of `kind` rings on; an old firing without a kind rings everywhere. */
export const channelsOf = (
  s: NotificationSettings,
  kind: AlertKind | null | undefined,
): Channels => (kind == null ? ALL_ON : s.channels[kind]);

function channels(raw: unknown): Channels {
  const r = isRecord(raw) ? raw : {};
  return Object.fromEntries(CHANNELS.map(([c]) => [c, r[c] !== false])) as Channels;
}

/** Each field in its range or the default; a kind missing from the channels rings everywhere. */
export function sanitizeNotifications(raw: unknown): NotificationSettings {
  const r = isRecord(raw) ? raw : {};
  const d = NOTIFICATION_DEFAULTS;
  const ranged = (key: Ranged): number => {
    const v = r[key];
    const [lo, hi] = NOTIFICATION_RANGES[key];
    return typeof v === 'number' && Number.isInteger(v) && v >= lo && v <= hi ? v : d[key];
  };
  const clock = (key: Clock): string => {
    const v = r[key];
    return typeof v === 'string' && HHMM.test(v) ? v : d[key];
  };
  const on = (key: Switch): boolean => (typeof r[key] === 'boolean' ? r[key] : d[key]);
  const all = isRecord(r['channels']) ? r['channels'] : {};
  return {
    telegram: on('telegram'),
    channels: Object.fromEntries(ALERT_KINDS.map(([k]) => [k, channels(all[k])])) as Record<
      AlertKind,
      Channels
    >,
    quiet: on('quiet'),
    quiet_from: clock('quiet_from'),
    quiet_to: clock('quiet_to'),
    quiet_drop: on('quiet_drop'),
    daily_cap: ranged('daily_cap'),
    stale_hours: ranged('stale_hours'),
    gap_message: on('gap_message'),
    gap_minutes: ranged('gap_minutes'),
    alive: on('alive'),
    alive_at: clock('alive_at'),
    watcher_cap: ranged('watcher_cap'),
    watcher_rearm_bars: ranged('watcher_rearm_bars'),
    research_at: clock('research_at'),
    board_price_s: ranged('board_price_s'),
    money: on('money'),
    follow_up: followUp(r['follow_up']),
    inbox_days: ranged('inbox_days'),
  };
}

const LEVEL_KINDS = new Set(['percent', 'atr']);
const level = (raw: unknown): Schemas['Level'] | null =>
  isRecord(raw) &&
  typeof raw['kind'] === 'string' &&
  LEVEL_KINDS.has(raw['kind']) &&
  typeof raw['value'] === 'number' &&
  raw['value'] > 0 &&
  raw['value'] <= 1000
    ? { kind: raw['kind'] as Schemas['Level']['kind'], value: raw['value'] }
    : null;
const symbolText = (v: unknown): string | null =>
  typeof v === 'string' && v.trim() !== '' && v.length <= 20 ? v.trim() : null;

/** A plan as the backend takes it; what it would refuse falls back to the default. */
export function sanitizePlan(raw: unknown): FollowUpPlan {
  const r = isRecord(raw) ? raw : {};
  const d = PLAN_DEFAULTS;
  const h = r['horizon'];
  const expr = typeof r['exit_expr'] === 'string' ? r['exit_expr'].trim() : '';
  const exit =
    r['exit'] === 'rule_false' || (r['exit'] === 'expression' && expr !== '' && expr.length <= 500)
      ? r['exit']
      : 'none';
  return {
    on: typeof r['on'] === 'boolean' ? r['on'] : d.on,
    side: r['side'] === 'short' ? 'short' : 'long',
    horizon: typeof h === 'number' && Number.isInteger(h) && h >= 1 && h <= 1000 ? h : d.horizon,
    by_days: r['by_days'] === true,
    stop: level(r['stop']),
    target: level(r['target']),
    exit,
    exit_expr: exit === 'expression' ? expr : null,
    benchmark: symbolText(r['benchmark']),
  };
}

function followUp(raw: unknown): FollowUpSettings {
  const r = isRecord(raw) ? raw : {};
  const d = FOLLOW_UP_DEFAULTS;
  const within = (key: keyof FollowUpSettings, lo: number, hi: number, whole: boolean) => {
    const v = r[key];
    return typeof v === 'number' && v >= lo && v <= hi && (!whole || Number.isInteger(v))
      ? v
      : (d[key] as number);
  };
  const checks = r['check_ins'];
  const delays =
    Array.isArray(checks) &&
    checks.length <= 6 &&
    checks.every((c) => typeof c === 'string' && DELAY.test(c)) &&
    new Set(checks).size === checks.length
      ? (checks as string[])
      : d.check_ins;
  return {
    plan: sanitizePlan(r['plan']),
    check_ins: delays,
    minimum: within('minimum', 2, 1000, true),
    spread_us_pct: within('spread_us_pct', 0, 5, false),
    spread_tase_pct: within('spread_tase_pct', 0, 5, false),
    spread_coin_pct: within('spread_coin_pct', 0, 5, false),
    benchmark_us: symbolText(r['benchmark_us']) ?? d.benchmark_us,
    benchmark_tase: symbolText(r['benchmark_tase']) ?? d.benchmark_tase,
    benchmark_coin: symbolText(r['benchmark_coin']) ?? d.benchmark_coin,
    keep_days: within('keep_days', 0, 36_500, true),
  };
}

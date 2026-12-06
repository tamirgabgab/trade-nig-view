import { isRecord, type Schemas } from '../api/client.ts';
import type { SetupHistory } from '../api/setupHistory.ts';
import { HHMM } from './exitRulesView.ts';
import { format } from './formatNumber.ts';

export type SizingKnobs = Schemas['SizingSettings'];
export type CheckKnobs = Schemas['CheckSettings'];
export type EdgeIn = Schemas['EdgeIn'];
export type LimitId = Schemas['LimitRow']['id'];

/** Settings › Day trading › Sizing (DT4, ADR 0126), as the backend's defaults. */
export const SIZING_DEFAULTS: SizingKnobs = {
  account: 10_000,
  cash: null,
  max_loss_pct: 1,
  max_loss_usd: null,
  position_cap_pct: 25,
  position_cap_usd: null,
  largest_order_usd: 25_000,
  cash_buffer_pct: 5,
  min_reward_risk: 1.5,
  quote_max_age_min: 15,
  kelly_fraction: 0.5,
  moderate_n: 30,
  strong_n: 100,
  moderate_width: 0.3,
  strong_width: 0.15,
  moderate_pbo: 0.5,
  strong_pbo: 0.2,
  recent_min: 10,
  cap_thin: 0.25,
  cap_moderate: 0.5,
  cap_strong: 1,
  correlation_days: 60,
  min_slice_pct: 2,
  min_slice_usd: 500,
};

/** Settings › Day trading › Pre-trade check (DT5), as the backend's defaults. */
export const CHECK_DEFAULTS: CheckKnobs = {
  day_loss_pct: 3,
  day_loss_usd: null,
  trades_a_day: 5,
  window_start: '09:45',
  window_end: '15:30',
};

/** Each limit's name on screen, in the backend's order. */
export const LIMITS: Record<LimitId, string> = {
  max_loss: 'Max loss a trade',
  position_cap: 'Position cap',
  largest_order: 'Largest order',
  cash: 'Cash less the buffer',
  kelly: 'Kelly at the lower bound',
  ladder: 'Evidence ladder',
  correlated: 'Correlated with open risk',
};

const num = (x: unknown, lo: number, hi: number, open = false): x is number =>
  typeof x === 'number' && Number.isFinite(x) && (open ? x > lo : x >= lo) && x <= hi;

/** A limit that may be off (null), else its stored value when it is in range. */
const optional = (x: unknown, d: number | null | undefined, lo: number, hi: number) =>
  x === null ? null : num(x, lo, hi, true) ? x : (d ?? null);

export function sanitizeSizing(v: unknown): SizingKnobs {
  const r = isRecord(v) ? v : {};
  const d = SIZING_DEFAULTS;
  const pick = (key: keyof SizingKnobs, lo: number, hi: number, int = false): number => {
    const x = r[key];
    return num(x, lo, hi) && (!int || Number.isInteger(x)) ? x : (d[key] as number);
  };
  const out: SizingKnobs = {
    account: num(r['account'], 0, 1e12, true) ? r['account'] : d.account,
    cash: optional(r['cash'], d.cash, 0, 1e12),
    max_loss_pct: optional(r['max_loss_pct'], d.max_loss_pct, 0, 100),
    max_loss_usd: optional(r['max_loss_usd'], d.max_loss_usd, 0, 1e12),
    position_cap_pct: optional(r['position_cap_pct'], d.position_cap_pct, 0, 100),
    position_cap_usd: optional(r['position_cap_usd'], d.position_cap_usd, 0, 1e12),
    largest_order_usd: optional(r['largest_order_usd'], d.largest_order_usd, 0, 1e12),
    cash_buffer_pct: num(r['cash_buffer_pct'], 0, 99.99) ? r['cash_buffer_pct'] : d.cash_buffer_pct,
    min_reward_risk: pick('min_reward_risk', 0, 20),
    quote_max_age_min: num(r['quote_max_age_min'], 0, 1440, true)
      ? r['quote_max_age_min']
      : d.quote_max_age_min,
    kelly_fraction: pick('kelly_fraction', 0, 1),
    moderate_n: pick('moderate_n', 1, 100_000, true),
    strong_n: pick('strong_n', 1, 100_000, true),
    moderate_width: num(r['moderate_width'], 0, 1, true) ? r['moderate_width'] : d.moderate_width,
    strong_width: num(r['strong_width'], 0, 1, true) ? r['strong_width'] : d.strong_width,
    moderate_pbo: pick('moderate_pbo', 0, 1),
    strong_pbo: pick('strong_pbo', 0, 1),
    recent_min: pick('recent_min', 1, 10_000, true),
    cap_thin: pick('cap_thin', 0, 1),
    cap_moderate: pick('cap_moderate', 0, 1),
    cap_strong: pick('cap_strong', 0, 1),
    correlation_days: pick('correlation_days', 20, 750, true),
    min_slice_pct: optional(r['min_slice_pct'], d.min_slice_pct, 0, 100),
    min_slice_usd: optional(r['min_slice_usd'], d.min_slice_usd, 0, 1e12),
  };
  // The backend's order checks: a ladder out of order falls back whole.
  const ladder =
    out.moderate_n <= out.strong_n &&
    out.strong_width <= out.moderate_width &&
    out.strong_pbo <= out.moderate_pbo &&
    out.cap_thin <= out.cap_moderate &&
    out.cap_moderate <= out.cap_strong;
  return ladder
    ? out
    : {
        ...out,
        ...Object.fromEntries(LADDER_KEYS.map((k) => [k, d[k]])),
      };
}

/** The ladder's knobs, which must stay in order (moderate asks no more than strong). */
export const LADDER_KEYS = [
  'moderate_n',
  'strong_n',
  'moderate_width',
  'strong_width',
  'moderate_pbo',
  'strong_pbo',
  'cap_thin',
  'cap_moderate',
  'cap_strong',
] as const satisfies readonly (keyof SizingKnobs)[];

export function sanitizeCheck(v: unknown): CheckKnobs {
  const r = isRecord(v) ? v : {};
  const d = CHECK_DEFAULTS;
  const start = r['window_start'];
  const end = r['window_end'];
  const window =
    typeof start === 'string' && typeof end === 'string' && HHMM.test(start) && HHMM.test(end)
      ? start < end
        ? { window_start: start, window_end: end }
        : null
      : null;
  const trades = r['trades_a_day'];
  return {
    day_loss_pct: optional(r['day_loss_pct'], d.day_loss_pct, 0, 100),
    day_loss_usd: optional(r['day_loss_usd'], d.day_loss_usd, 0, 1e12),
    trades_a_day:
      trades === null
        ? null
        : num(trades, 1, 1000) && Number.isInteger(trades)
          ? trades
          : d.trades_a_day,
    window_start: window?.window_start ?? d.window_start,
    window_end: window?.window_end ?? d.window_end,
  };
}

/** A History Run's numbers the ladder and Kelly read (DT1's `all` and `recent` groups). */
export function edgeOf(history: SetupHistory): EdgeIn {
  const { all, recent } = history;
  return {
    target: all.target,
    stop: all.stop,
    neither: all.neither,
    low: all.ci[0] ?? null,
    high: all.ci[1] ?? null,
    win: all.win_net,
    loss: all.loss_net,
    recent_target: recent.target,
    recent_stop: recent.stop,
  };
}

/** How old a fresh price is: seconds, minutes, hours or days (a bar's age is an upper bound). */
export function ageText(seconds: number): string {
  if (seconds < 90) return `${format(seconds, 'count')} s old`;
  if (seconds < 90 * 60) return `${format(seconds / 60, 'count')} min old`;
  if (seconds < 36 * 3600) return `${format(seconds / 3600, 'count')} h old`;
  return `${format(seconds / 86_400, 'count')} days old`;
}

/** A fresh price as one line: the price, where it came from and its age. */
export function freshText(f: Schemas['FreshPrice'], decimals?: number): string {
  if (f.price === null || f.age_s === null) return 'No price cached for this symbol';
  const from = f.source === 'live' ? 'IEX live minute' : 'the newest cached bar';
  const shown = format(f.price, 'price', decimals === undefined ? {} : { decimals });
  return `${shown}, ${from}, ${ageText(f.age_s)}`;
}

export const LEVELS: Record<Schemas['LadderOut']['level'], string> = {
  thin: 'Thin',
  moderate: 'Moderate',
  strong: 'Strong',
};

export const CRITERIA: Record<Schemas['CriterionOut']['name'], string> = {
  firings: 'Firings hitting a side',
  width: 'Interval width',
  agreement: 'Recent hit inside the interval',
  pbo: 'PBO',
};

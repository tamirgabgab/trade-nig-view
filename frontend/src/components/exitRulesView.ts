import { isRecord, type Schemas } from '../api/client.ts';

export type ClockKnobs = Schemas['SessionClockSettings'];
export type ExitKnobs = Schemas['ExitSettings'];
export type ExitDefaults = Schemas['ExitDefaults'];
export type ExitFormRule = ExitDefaults['rule'];

/** Settings › Day trading › Session clock (DT2, ADR 0124), as the backend's defaults. */
export const CLOCK_DEFAULTS: ClockKnobs = { k: 2, flat_by: 'close', flat_by_time: '15:55' };

/** Settings › Day trading › Exit rules (DT3), as the backend's defaults. */
export const EXIT_KNOB_DEFAULTS: ExitKnobs = {
  target_r: 2,
  stop_mae_pct: 90,
  target_mfe_pct: 50,
  spread_multiple: 3,
};

/** The exit form as the app opens it: manual, the % and ATR rules' own numbers. */
export const EXIT_DEFAULTS: ExitDefaults = { rule: 'manual', percent: 1, k: 2 };

export const HHMM = /^([01]\d|2[0-3]):([0-5]\d)$/;

const inside = (x: unknown, lo: number, hi: number, low = 'closed'): x is number =>
  typeof x === 'number' && (low === 'open' ? x > lo : x >= lo) && x <= hi;

export function sanitizeClock(v: unknown): ClockKnobs {
  const r = isRecord(v) ? v : {};
  const { k, flat_by: by, flat_by_time: time } = r;
  return {
    k: inside(k, 0, 20) && Number.isInteger(k) ? k : CLOCK_DEFAULTS.k,
    flat_by: by === 'time' ? 'time' : 'close',
    flat_by_time: typeof time === 'string' && HHMM.test(time) ? time : CLOCK_DEFAULTS.flat_by_time,
  };
}

export function sanitizeExitKnobs(v: unknown): ExitKnobs {
  const r = isRecord(v) ? v : {};
  const d = EXIT_KNOB_DEFAULTS;
  return {
    target_r: inside(r['target_r'], 0, 20, 'open') ? r['target_r'] : d.target_r,
    stop_mae_pct: inside(r['stop_mae_pct'], 50, 99) ? r['stop_mae_pct'] : d.stop_mae_pct,
    target_mfe_pct: inside(r['target_mfe_pct'], 5, 95) ? r['target_mfe_pct'] : d.target_mfe_pct,
    spread_multiple: inside(r['spread_multiple'], 0.5, 20)
      ? r['spread_multiple']
      : d.spread_multiple,
  };
}

/** The flat-by the API reads: null = the exchange's close. */
export const flatByOf = (clock: ClockKnobs): string | null =>
  clock.flat_by === 'time' ? clock.flat_by_time : null;

/** The stop rules of the exit form, in its order. */
export const RULES: readonly (readonly [ExitFormRule, string])[] = [
  ['manual', 'Manual (as drawn)'],
  ['range_mid', 'Opening range: mid'],
  ['range_edge', 'Opening range: low (long) / high (short)'],
  ['percent', '% from the entry'],
  ['atr', 'K × ATR(14)'],
  ['mae', 'From history (MAE/MFE)'],
];

/** A saved "my default" of the exit form, or null when malformed. */
export function sanitizeExitDefaults(v: unknown): ExitDefaults | null {
  if (!isRecord(v)) return null;
  const rule = RULES.find(([k]) => k === v['rule'])?.[0];
  const { percent, k } = v;
  if (rule === undefined || !inside(percent, 0, 50, 'open') || !inside(k, 0, 20, 'open'))
    return null;
  return { rule, percent, k };
}

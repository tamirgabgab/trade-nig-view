import { isRecord, type Schemas } from '../api/client.ts';

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window, the half-life band where
 * its s-score is defined, and the s-score levels the Residuals tab marks.
 */
export type QuantSettings = Required<Schemas['Quant']>;
type Key = keyof QuantSettings;

export const QUANT_DEFAULTS: QuantSettings = {
  window: 60,
  min_half_life: 2,
  max_half_life: 30,
  entry: 1.25,
  exit: 0.5,
};

/** Each field's range, as the backend's `Quant` (entry is above 0). */
export const QUANT_RANGES: Record<Key, readonly [number, number]> = {
  window: [20, 500],
  min_half_life: [1, 500],
  max_half_life: [1, 500],
  entry: [0, 10],
  exit: [0, 10],
};

function ranged(key: Key, v: unknown): number {
  const [lo, hi] = QUANT_RANGES[key];
  const ok =
    typeof v === 'number' &&
    Number.isFinite(v) &&
    v <= hi &&
    (key === 'entry' ? v > lo : v >= lo) &&
    (key !== 'window' || Number.isInteger(v));
  return ok ? v : QUANT_DEFAULTS[key];
}

/** Each field in its range; a reversed band or an exit not below the entry falls back whole. */
export function sanitizeQuant(raw: unknown): QuantSettings {
  const r = isRecord(raw) ? raw : {};
  const q = {
    window: ranged('window', r['window']),
    min_half_life: ranged('min_half_life', r['min_half_life']),
    max_half_life: ranged('max_half_life', r['max_half_life']),
    entry: ranged('entry', r['entry']),
    exit: ranged('exit', r['exit']),
  };
  if (q.min_half_life > q.max_half_life) {
    q.min_half_life = QUANT_DEFAULTS.min_half_life;
    q.max_half_life = QUANT_DEFAULTS.max_half_life;
  }
  if (q.exit >= q.entry) {
    q.entry = QUANT_DEFAULTS.entry;
    q.exit = QUANT_DEFAULTS.exit;
  }
  return q;
}

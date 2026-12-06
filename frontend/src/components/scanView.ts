import { isRecord, type Schemas } from '../api/client.ts';

export type ScanKnobs = Schemas['ScanSettings'];
export type AlertKnobs = Schemas['AlertSettings'];

/** Settings › Day trading › Scan (DT6, ADR 0127), as the backend's defaults. */
export const SCAN_DEFAULTS: ScanKnobs = {
  minutes: 15,
  volume_x: null,
  side: 'long',
  rank: 'relative_volume',
  rank_days: 20,
  min_dollar_volume: 5_000_000,
  universe: false,
};

/** Settings › Day trading › Alerts (DT7, ADR 0127), as the backend's defaults. */
export const ALERT_DEFAULTS: AlertKnobs = {
  rearm_pct: 0.2,
  move_pct: 3,
  flat_by_lead_min: 5,
  bell_after_min: 0,
};

const within = (x: unknown, lo: number, hi: number, int = false): x is number =>
  typeof x === 'number' && x >= lo && x <= hi && (!int || Number.isInteger(x));

function pick<T extends string>(options: readonly T[], x: unknown, d: T): T {
  return options.find((o) => o === x) ?? d;
}

export function sanitizeScan(v: unknown): ScanKnobs {
  const r = isRecord(v) ? v : {};
  const d = SCAN_DEFAULTS;
  const volume = r['volume_x'];
  const money = r['min_dollar_volume'];
  return {
    minutes: within(r['minutes'], 5, 390, true) ? r['minutes'] : d.minutes,
    volume_x: volume === null || !within(volume, 0.01, 100) ? null : volume,
    side: pick(['long', 'short', 'both'] as const, r['side'], d.side),
    rank: pick(['relative_volume', 'dollar_volume'] as const, r['rank'], d.rank),
    rank_days: within(r['rank_days'], 2, 250, true) ? r['rank_days'] : d.rank_days,
    min_dollar_volume: money === null ? null : within(money, 0, 1e12) ? money : d.min_dollar_volume,
    universe: typeof r['universe'] === 'boolean' ? r['universe'] : false,
  };
}

export function sanitizeAlertKnobs(v: unknown): AlertKnobs {
  const r = isRecord(v) ? v : {};
  const d = ALERT_DEFAULTS;
  return {
    rearm_pct: within(r['rearm_pct'], 0, 20) ? r['rearm_pct'] : d.rearm_pct,
    move_pct: within(r['move_pct'], 0.01, 100) ? r['move_pct'] : d.move_pct,
    flat_by_lead_min: within(r['flat_by_lead_min'], 0, 120, true)
      ? r['flat_by_lead_min']
      : d.flat_by_lead_min,
    bell_after_min: within(r['bell_after_min'], 0, 120, true)
      ? r['bell_after_min']
      : d.bell_after_min,
  };
}

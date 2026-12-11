import { isRecord, type Schemas } from '../api/client.ts';
import type { Odds } from '../api/odds.ts';
import { format } from './formatNumber.ts';
import type { Verdict } from './verdicts.ts';

/** Settings › Day trading › Probabilities (DT11, ADR 0130), as the backend's `ProbabilitySettings`. */
export type OddsKnobs = Schemas['ProbabilitySettings'];

export const ODDS_DEFAULTS: OddsKnobs = {
  coverage_low: 0.8,
  coverage_high: 0.9,
  calibration: 'auto',
  platt_below: 500,
  min_events: 50,
  min_residuals: 100,
  min_end_block: 20,
  beats_confidence: 0.95,
};

export const CALIBRATIONS = [
  ['auto', 'Auto (Platt on few points)'],
  ['isotonic', 'Isotonic'],
  ['platt', 'Platt'],
] as const;

/** [field, least, most] of the whole-number knobs (the backend's bounds). */
const COUNTS = [
  ['platt_below', 10, 100_000],
  ['min_events', 5, 10_000],
  ['min_residuals', 10, 100_000],
  ['min_end_block', 1, 10_000],
] as const;

/** Only well-formed knobs survive (storage, the server, a file); the rest are the defaults. */
export function sanitizeOddsKnobs(v: unknown): OddsKnobs {
  const r = isRecord(v) ? v : {};
  const out = { ...ODDS_DEFAULTS };
  const low = r['coverage_low'];
  const high = r['coverage_high'];
  if (typeof low === 'number' && low >= 0.5 && low <= 0.99) out.coverage_low = low;
  if (typeof high === 'number' && high >= 0.5 && high <= 0.995) out.coverage_high = high;
  const beats = r['beats_confidence'];
  if (typeof beats === 'number' && beats >= 0.5 && beats <= 0.999) out.beats_confidence = beats;
  if (out.coverage_low >= out.coverage_high) {
    out.coverage_low = ODDS_DEFAULTS.coverage_low;
    out.coverage_high = ODDS_DEFAULTS.coverage_high;
  }
  const method = CALIBRATIONS.find(([k]) => k === r['calibration'])?.[0];
  if (method !== undefined) out.calibration = method;
  for (const [key, lo, hi] of COUNTS) {
    const x = r[key];
    if (typeof x === 'number' && Number.isInteger(x) && x >= lo && x <= hi) out[key] = x;
  }
  return out;
}

const stat = (x: number | null) => format(x, 'stat');

/**
 * The headline: the calibrated P(target before stop) now, against the break-even hit rate; the
 * badge says whether the walk's combined model beat the constant (the base rate) out of sample
 * by a Diebold-Mariano test at Settings' confidence (DT17, D12): beats, does not beat, or cannot
 * tell yet (better on the scored bars, not surely); one that did not is shown, never hidden.
 */
export function oddsVerdict(odds: Odds): Verdict {
  const beats = odds.beats_constant;
  const facts: Verdict['facts'] = [
    ['Brier, combined', stat(odds.brier), true],
    ['Brier, constant', stat(odds.brier_constant), true],
    ['Skill, lower bound', stat(odds.skill_low), true],
    ['Break-even, before costs', format(odds.break_even, 'fraction')],
    ['Events now', format(odds.events, 'count')],
  ];
  return {
    badge:
      beats === null
        ? odds.brier === null
          ? 'Not enough yet'
          : 'Cannot tell yet'
        : beats
          ? 'Beats the constant'
          : 'Does not beat the constant',
    alert: beats === false,
    key: odds.p === null ? '—' : format(odds.p, 'fraction'),
    keyNote: 'P(target before stop), calibrated',
    caption:
      odds.p === null
        ? (odds.why ?? 'No probability now.')
        : beats === false
          ? 'Out of sample the combined model was no better than the base rate: read this number as the base rate, not as an edge.'
          : beats === null && odds.brier !== null
            ? 'Better than the base rate on the scored bars, but not surely: the skill’s lower bound is not above 0.'
            : 'A probability is information, not a recommendation.',
    facts,
  };
}

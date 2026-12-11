import { isRecord } from '../api/client.ts';
import type { SetupDefaults, SetupGroup, SetupHistory, SetupKnobs } from '../api/setupHistory.ts';
import { format } from './formatNumber.ts';
import { rMultiple as r } from './formatStats.ts';
import type { Verdict } from './verdicts.ts';

/** Settings › Day trading › Setup history (DT1, ADR 0122): the analysis' knobs, as the backend's
 *  `SetupHistorySettings` (its defaults and bounds). */
export const KNOB_DEFAULTS: SetupKnobs = {
  recent_days_intraday: 60,
  recent_days_daily: 365,
  confidence: 0.95,
  near_points: 5,
  far_points: 15,
  min_cell: 20,
  neither_warn: 0.4,
};

/** [field, least, most, whole] of each knob (the backend's bounds; whole: an integer). */
const KNOB_BOUNDS: readonly (readonly [keyof SetupKnobs, number, number, boolean])[] = [
  ['recent_days_intraday', 5, 3650, true],
  ['recent_days_daily', 30, 7300, true],
  ['confidence', 0.8, 0.999999, false],
  ['near_points', 0, 50, false],
  ['far_points', 0, 100, false],
  ['min_cell', 1, 1000, true],
  ['neither_warn', 0, 1, false],
];

/** Only well-formed knobs survive (storage, the server, a file); the rest are the defaults. */
export function sanitizeKnobs(v: unknown): SetupKnobs {
  const r = isRecord(v) ? v : {};
  const out = { ...KNOB_DEFAULTS };
  for (const [key, lo, hi, whole] of KNOB_BOUNDS) {
    const x = r[key];
    if (typeof x === 'number' && x >= lo && x <= hi && (!whole || Number.isInteger(x)))
      out[key] = x;
  }
  // The server refuses only near > far (DT17, A10): then the pair falls back, not every knob.
  return out.near_points <= out.far_points
    ? out
    : { ...out, near_points: KNOB_DEFAULTS.near_points, far_points: KNOB_DEFAULTS.far_points };
}

export const SETUPS = [
  ['orb', 'Opening-range breakout'],
  ['level', 'Close crosses a level'],
  ['strategy', 'A strategy’s entries'],
] as const;

export const SPREADS = [
  ['paid', 'Paid (trades)'],
  ['quoted', 'Quoted (bid-ask)'],
  ['off', 'Off'],
] as const;

/** The app's own setup and costs (the engine's B3 commission, the measured spread paid). */
export const SETUP_DEFAULTS: SetupDefaults = {
  setup: 'orb',
  minutes: 15,
  cost_pct: 0.05,
  slippage_bps: 0,
  spread: 'paid',
};

/** A saved "my default" of the History tab, or null when malformed. */
export function sanitizeSetupDefaults(v: unknown): SetupDefaults | null {
  if (!isRecord(v)) return null;
  const { setup, minutes, cost_pct: cost, slippage_bps: slip, spread } = v;
  const kind = SETUPS.find(([k]) => k === setup)?.[0];
  const paid = SPREADS.find(([k]) => k === spread)?.[0];
  if (kind === undefined || paid === undefined) return null;
  if (typeof minutes !== 'number' || !Number.isInteger(minutes) || minutes < 1 || minutes > 390)
    return null;
  if (typeof cost !== 'number' || !(cost >= 0 && cost <= 5)) return null;
  if (typeof slip !== 'number' || !(slip >= 0 && slip <= 1000)) return null;
  return { setup: kind, minutes, cost_pct: cost, slippage_bps: slip, spread: paid };
}

/** "+3.2 points" past the break-even, graded by the knobs' near and far points. */
function grade(points: number, knobs: SetupKnobs): string {
  const size = Math.abs(points);
  if (size < knobs.near_points) return 'near the break-even';
  const side = points > 0 ? 'above' : 'below';
  return size < knobs.far_points ? side : `well ${side}`;
}

const BADGE: Record<SetupGroup['verdict'], string> = {
  above: 'Beats its break-even',
  below: 'Below its break-even',
  unclear: 'Cannot tell yet',
  costs: 'Costs eat the target',
  none: 'No firing hit a side',
};

/** The headline on the firings' net R: Wilson's interval of the hit rate against the net
 *  break-even (widened by the configurations tried), graded by the distance in points. */
export function setupHistoryVerdict(history: SetupHistory, knobs: SetupKnobs): Verdict {
  const g = history.all;
  const decided = g.target + g.stop;
  const [lo, hi] = g.ci;
  const points = g.points;
  return {
    badge: BADGE[g.verdict],
    alert: g.verdict === 'below' || g.verdict === 'costs',
    key: g.hit === null ? '—' : format(g.hit, 'fraction'),
    keyNote: `targets of ${format(decided, 'count')} firings that hit a side, net of costs`,
    caption:
      g.verdict === 'none'
        ? 'No firing reached its target or its stop.'
        : g.verdict === 'costs'
          ? 'After costs the target pays no more than nothing: no hit rate breaks even.'
          : `Break-even ${format(g.break_even, 'fraction')}; ${format(
              history.confidence,
              'fraction',
            )} interval ${format(lo, 'fraction')}–${format(hi, 'fraction')} (${format(
              history.trials,
              'count',
            )} configurations tried).${
              points === null ? '' : ` ${format(points, 'number')} points: ${grade(points, knobs)}.`
            }`,
    facts: [
      ['Mean R, net', r(g.mean_net)],
      ['Mean R, gross', r(g.mean_gross)],
      ['Against a random bar', g.lift === null ? '—' : `${r(g.lift)} (t ${format(g.t, 'number')})`],
    ],
  };
}

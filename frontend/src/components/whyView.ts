import { isRecord, type Schemas } from '../api/client.ts';
import { format } from './formatNumber.ts';

/**
 * DT12's "why" cards (ADR 0132): the odds' terms and what would change the decision, and the
 * size's arithmetic and every rule of the check. Every number is the backend's, shown here
 * through `format` only.
 */
export type WhyKnobs = Schemas['WhySettings'];
export type OddsExplain = Schemas['OddsExplain'];
export type SizeExplain = Schemas['SizeExplain'];
type Shown = Schemas['TermOut']['shown'];
type Kind = Schemas['RuleOut']['kind'];

/** Settings › Day trading › What would change it (DT12), as the backend's `WhySettings`. */
export const WHY_DEFAULTS: WhyKnobs = {
  close_sigmas: 4,
  range_max: 4,
  range_tolerance: 0.01,
  steps: 40,
};

/** [field, least, most, whole] (the backend's bounds). */
const WHY_BOUNDS = [
  ['close_sigmas', 0.5, 20, false],
  ['range_max', 1.5, 20, false],
  ['range_tolerance', 0.001, 0.5, false],
  ['steps', 4, 200, true],
] as const;

/** Only well-formed knobs survive (storage, the server, a file); the rest are the defaults. */
export function sanitizeWhyKnobs(v: unknown): WhyKnobs {
  const r = isRecord(v) ? v : {};
  const out = { ...WHY_DEFAULTS };
  for (const [key, lo, hi, whole] of WHY_BOUNDS) {
    const x = r[key];
    if (typeof x === 'number' && x >= lo && x <= hi && (!whole || Number.isInteger(x))) {
      out[key] = x;
    }
  }
  return out;
}

export const SOURCES: Record<Schemas['TermOut']['source'], string> = {
  forecast: 'Forecast (F1)',
  meta_label: 'Meta-label (AG6)',
  regime: 'Regime (G1)',
  setup: 'Setup (DT1)',
  session: 'Session clock (DT2)',
  residual: 'Residual s-score (QB1)',
};

export const RULES: Record<Schemas['RuleOut']['code'], string> = {
  exit: 'Exit of a position held',
  stop_side: 'Stop on the losing side',
  max_loss: 'Max loss a trade',
  reward_risk: 'Reward to risk',
  day_risk: 'Day risk',
  trades: 'Trades a day',
  window: 'Entry window',
  closed: 'Market closed',
  duplicate: 'Same symbol and side today',
  price_age: 'Price age, minutes',
  no_price: 'No price',
  kelly: 'Kelly above 0',
  ladder: 'Evidence ladder',
  correlated: 'Correlated with open risk',
  size: 'A size above 0',
  window_unchecked: 'Entry window',
  earnings: 'Earnings inside the trade',
  odds: 'Calibrated probability at break-even',
};

export const STATES: Record<Schemas['RuleOut']['state'], string> = {
  pass: 'Pass',
  block: 'Block',
  warn: 'Warn',
  off: 'Off',
  unchecked: 'Not checked',
};

/** A value as its kind shows it ("none" and a flag have no digits; a price its tick). */
export function shownValue(x: number | null, kind: Shown | Kind, decimals = 2): string {
  if (x === null || kind === 'none') return '—';
  if (kind === 'flag') return x >= 0.5 ? 'Yes' : 'No';
  return format(x, kind, { decimals, currency: '$' });
}

/** A point, or a range whose open end (null) has no bound that side. */
function bandText(b: Schemas['Band'], show: (x: number) => string): string {
  if (b.lo !== null && b.lo === b.hi) return `at ${show(b.lo)}`;
  if (b.lo === null && b.hi === null) return 'at any value';
  if (b.lo === null) return `up to ${show(b.hi ?? Number.NaN)}`;
  return b.hi === null ? `from ${show(b.lo)} up` : `from ${show(b.lo)} to ${show(b.hi)}`;
}

/** One input's flip: where p meets the break-even, the rest held. */
export function inputText(i: Schemas['InputOut'], p: (x: number) => string): string {
  switch (i.status) {
    case 'solved':
      return i.bands.map((b) => bandText(b, (x) => shownValue(x, i.shown))).join('; ');
    case 'toggle':
      return `toggled, p would be ${p(i.toggled ?? Number.NaN)}`;
    default:
      return i.why ?? '—';
  }
}

/** The log-odds where p meets the threshold, or why none does. */
export function starText(e: OddsExplain): string {
  const r = (x: number) => format(x, 'ratio');
  if (e.crossing === 'always') return 'every log-odds reaches it: the map never falls under it';
  if (e.crossing === 'never') return 'no log-odds reaches it: the map stays under it';
  const s = e.log_odds_star;
  if (s === null) return '—';
  const text = bandText(s, r);
  return e.crossing === 'range' ? `${text} (a flat step of the map at the threshold)` : text;
}

/** The calibration step, as its formula with its numbers. */
export function mapText(m: Schemas['MapOut']): string {
  const f = (x: number | null) => format(x, 'fraction');
  if (m.kind === 'platt') {
    return `Platt: p = sigmoid(a · logit(s) + b), a = ${format(m.a, 'ratio')}, b = ${format(m.b, 'ratio')}`;
  }
  if (m.s0 === m.s1) return `Isotonic: flat at ${f(m.g0)} beyond its knots`;
  if (m.g0 === m.g1) return `Isotonic: flat at ${f(m.g0)} on this step`;
  return `Isotonic: linear between (${f(m.s0)}, ${f(m.g0)}) and (${f(m.s1)}, ${f(m.g1)})`;
}

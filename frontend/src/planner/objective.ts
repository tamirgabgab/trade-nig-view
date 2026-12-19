import { isRecord, type Schemas } from '../api/client.ts';
import { oneOf } from '../components/formatNumber.ts';
import { plainPercent, shekels } from './plannerFormat.ts';

/**
 * What counts as better (TY0, ADR 0199): one objective for the whole Planner, scored by the
 * backend on each realization's real net worth (`app.planner.objective`). Settings › Planner
 * holds a new scenario's; a saved scenario keeps its own.
 */

export type ObjectiveKind = Schemas['ObjectiveDefaults']['kind'];
/** Settings › Planner's defaults, in the API's names. */
export type ObjectiveDefaults = Required<Schemas['ObjectiveDefaults']>;
/** The Planner's objective: Settings' fields and a goal in real shekels (0: the money put in in
 *  Compare, the start in Withdraw). */
export type Objective = ObjectiveDefaults & { goal: number };

export const OBJECTIVES: readonly (readonly [ObjectiveKind, string])[] = [
  ['end_value', 'End value'],
  ['average', 'Net worth averaged over time'],
  ['withdrawals', 'Total withdrawals'],
  ['present_value', 'Present value of the withdrawals'],
  ['consumption', 'Certainty-equivalent income'],
  ['worst_year', 'Worst year’s income'],
  ['goal', 'Reaching a goal'],
  ['drawdown', 'End value less a drawdown penalty'],
  ['slope', 'Growth over the last years'],
];
const KINDS = OBJECTIVES.map(([kind]) => kind);
/** Objectives of a plan's withdrawals: Withdraw only (Compare scores the end value instead). */
export const INCOME: readonly ObjectiveKind[] = [
  'withdrawals',
  'present_value',
  'consumption',
  'worst_year',
];

export const OBJECTIVE_DEFAULTS: ObjectiveDefaults = {
  kind: 'end_value',
  discount_pct: 2,
  bequest: 0.5,
  gamma: 2,
  penalty: 1,
  years: 5,
};
export const DEFAULT_OBJECTIVE: Objective = { ...OBJECTIVE_DEFAULTS, goal: 0 };
export const OBJECTIVE_RANGES = {
  discount_pct: [-10, 20],
  bequest: [0, 10],
  gamma: [0, 20],
  penalty: [0, 10],
  years: [1, 50],
} as const;
type Ranged = keyof typeof OBJECTIVE_RANGES;

export const objectiveLabel = (kind: ObjectiveKind): string =>
  OBJECTIVES.find(([k]) => k === kind)?.[1] ?? kind;

/** Only what the backend accepts survives (storage, the server, a saved scenario). */
export function sanitizeObjective(raw: unknown, d: ObjectiveDefaults = OBJECTIVE_DEFAULTS) {
  const r = isRecord(raw) ? raw : {};
  const n = (k: Ranged) => {
    const v = r[k];
    const [lo, hi] = OBJECTIVE_RANGES[k];
    const ok = typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
    return ok && (k !== 'years' || Number.isInteger(v)) ? v : d[k];
  };
  return {
    kind: oneOf(KINDS, r['kind'], d.kind),
    discount_pct: n('discount_pct'),
    bequest: n('bequest'),
    gamma: n('gamma'),
    penalty: n('penalty'),
    years: n('years'),
  };
}

/** The request's objective; an income objective in Compare is sent as it is (the backend says
 *  why it scores the end value). */
export const toObjective = ({ goal, ...rest }: Objective): Schemas['ObjectiveIn'] => ({
  ...rest,
  goal: goal > 0 ? goal : null,
});

/** A value under `kind`: a goal is met or missed, the rest are real shekels (a slope a year). */
export function objectiveValue(kind: ObjectiveKind, value: number): string {
  if (kind === 'goal') return value >= 0.5 ? 'Met' : 'Missed';
  return kind === 'slope' ? `${shekels(value)} a year` : shekels(value);
}

/** The share of realizations that met a goal (each scores 0 or 1). */
export const metShare = (values: readonly number[]): string =>
  plainPercent(values.length ? values.filter((v) => v >= 0.5).length / values.length : 0);

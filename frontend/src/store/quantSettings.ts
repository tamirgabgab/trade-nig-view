import { isRecord, type Schemas } from '../api/client.ts';

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window, the half-life band where
 * its s-score is defined, and the s-score level the Residuals tab marks. QB2a (ADR 0143): the
 * Portfolio tab's covariance window and estimator, EWMA's decay, the risk aversion and the mean.
 * QB2b (ADR 0145): the constrained portfolios' cap, L1 limit, L2 penalty and turnover cost.
 * QB3 (ADR 0147): the tests on a family, its false discovery rate and method, SPA's and StepM's
 * level and the bootstrap's mean block.
 */
export type QuantSettings = Required<Schemas['Quant']>;
type Numeric =
  | 'window'
  | 'min_half_life'
  | 'max_half_life'
  | 'entry'
  | 'cov_window'
  | 'ewma_lambda'
  | 'risk_aversion'
  | 'cap'
  | 'l1_limit'
  | 'l2'
  | 'turnover_cost'
  | 'fdr_q'
  | 'family_alpha'
  | 'family_block_days'
  | 'research_from'
  | 'relations_window'
  | 'break_window'
  | 'break_coverage'
  | 'break_history'
  | 'map_nodes'
  | 'factor_window';
export type Estimator = QuantSettings['cov_estimator'];
export type Mean = QuantSettings['mean'];
export type FdrMethod = QuantSettings['fdr_method'];
export type RelationsSource = QuantSettings['relations_source'];
export const ESTIMATORS: readonly (readonly [Estimator, string])[] = [
  ['ledoit_wolf', 'Ledoit-Wolf'],
  ['sample', 'Sample'],
  ['ewma', 'EWMA'],
  ['hybrid', 'Yang-Zhang × shrunk correlation'],
];
export const MEANS: readonly (readonly [Mean, string])[] = [
  ['bayes_stein', 'Bayes-Stein'],
  ['sample', 'Sample'],
];
export const FDR_METHODS: readonly (readonly [FdrMethod, string])[] = [
  ['bh', 'Benjamini-Hochberg'],
  ['by', 'Benjamini-Yekutieli'],
];

export const SOURCES: readonly (readonly [RelationsSource, string])[] = [
  ['returns', 'Returns'],
  ['residuals', 'Residuals (QB1)'],
];

export const QUANT_DEFAULTS: QuantSettings = {
  window: 60,
  min_half_life: 2,
  max_half_life: 30,
  entry: 1.25,
  cov_window: 252,
  cov_estimator: 'ledoit_wolf',
  ewma_lambda: 0.94,
  risk_aversion: 3,
  mean: 'bayes_stein',
  cap: 0.25,
  l1_limit: 1.6,
  l2: 1,
  turnover_cost: 0.5,
  fdr_q: 0.1,
  fdr_method: 'bh',
  family_alpha: 0.05,
  family_block_days: 21,
  research_from: 2016,
  relations_source: 'returns',
  relations_window: 504,
  break_window: 63,
  break_coverage: 0.95,
  break_history: 756,
  map_nodes: 50,
  factor_window: 504,
};

/** Each field's range, as the backend's `Quant` (entry and the cap are above 0). */
export const QUANT_RANGES: Record<Numeric, readonly [number, number]> = {
  window: [20, 500],
  min_half_life: [1, 500],
  max_half_life: [1, 500],
  entry: [0, 10],
  cov_window: [60, 1000],
  ewma_lambda: [0.5, 0.999],
  risk_aversion: [0.1, 100],
  cap: [0, 1],
  l1_limit: [1, 5],
  l2: [0, 100],
  turnover_cost: [0, 100],
  fdr_q: [0.001, 0.5],
  family_alpha: [0.001, 0.5],
  family_block_days: [1, 252],
  research_from: [2016, 2025],
  relations_window: [126, 1260],
  break_window: [21, 252],
  break_coverage: [0.8, 0.995],
  break_history: [252, 2520],
  map_nodes: [10, 200],
  factor_window: [126, 2520],
};

/** The fields that count days: a typed 100.5 is kept as 101 (the backend takes integers). */
export const WHOLE: ReadonlySet<Numeric> = new Set([
  'window',
  'cov_window',
  'family_block_days',
  'research_from',
  'relations_window',
  'break_window',
  'break_history',
  'map_nodes',
  'factor_window',
]);

/** The fields whose least is excluded. */
export const ABOVE: ReadonlySet<Numeric> = new Set(['entry', 'cap']);

function ranged(key: Numeric, v: unknown): number {
  const [lo, hi] = QUANT_RANGES[key];
  const ok =
    typeof v === 'number' &&
    Number.isFinite(v) &&
    v <= hi &&
    (ABOVE.has(key) ? v > lo : v >= lo) &&
    (!WHOLE.has(key) || Number.isInteger(v));
  return ok ? v : QUANT_DEFAULTS[key];
}

function oneOf<T extends string>(choices: readonly (readonly [T, string])[], v: unknown, d: T): T {
  return choices.find(([id]) => id === v)?.[0] ?? d;
}

/** Each field in its range; a reversed band falls back whole. */
export function sanitizeQuant(raw: unknown): QuantSettings {
  const r = isRecord(raw) ? raw : {};
  const q = {
    window: ranged('window', r['window']),
    min_half_life: ranged('min_half_life', r['min_half_life']),
    max_half_life: ranged('max_half_life', r['max_half_life']),
    entry: ranged('entry', r['entry']),
    cov_window: ranged('cov_window', r['cov_window']),
    cov_estimator: oneOf(ESTIMATORS, r['cov_estimator'], QUANT_DEFAULTS.cov_estimator),
    ewma_lambda: ranged('ewma_lambda', r['ewma_lambda']),
    risk_aversion: ranged('risk_aversion', r['risk_aversion']),
    mean: oneOf(MEANS, r['mean'], QUANT_DEFAULTS.mean),
    cap: ranged('cap', r['cap']),
    l1_limit: ranged('l1_limit', r['l1_limit']),
    l2: ranged('l2', r['l2']),
    turnover_cost: ranged('turnover_cost', r['turnover_cost']),
    fdr_q: ranged('fdr_q', r['fdr_q']),
    fdr_method: oneOf(FDR_METHODS, r['fdr_method'], QUANT_DEFAULTS.fdr_method),
    family_alpha: ranged('family_alpha', r['family_alpha']),
    family_block_days: ranged('family_block_days', r['family_block_days']),
    research_from: ranged('research_from', r['research_from']),
    relations_source: oneOf(SOURCES, r['relations_source'], QUANT_DEFAULTS.relations_source),
    relations_window: ranged('relations_window', r['relations_window']),
    break_window: ranged('break_window', r['break_window']),
    break_coverage: ranged('break_coverage', r['break_coverage']),
    break_history: ranged('break_history', r['break_history']),
    map_nodes: ranged('map_nodes', r['map_nodes']),
    factor_window: ranged('factor_window', r['factor_window']),
  };
  if (q.min_half_life > q.max_half_life) {
    q.min_half_life = QUANT_DEFAULTS.min_half_life;
    q.max_half_life = QUANT_DEFAULTS.max_half_life;
  }
  return q;
}

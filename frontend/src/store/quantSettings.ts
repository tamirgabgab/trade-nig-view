import { isRecord, type Schemas } from '../api/client.ts';

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window, the half-life band where
 * its s-score is defined, and the s-score level the Residuals tab marks. QB2a (ADR 0143): the
 * Portfolio tab's covariance window and estimator, EWMA's decay, the risk aversion and the mean.
 * QB2b (ADR 0145): the constrained portfolios' cap, L1 limit, L2 penalty and turnover cost.
 * QB3 (ADR 0147): the tests on a family, its false discovery rate and method, SPA's and StepM's
 * level and the bootstrap's mean block. QB8 (ADR 0155): the ranking's horizons, the board's, the
 * IC's least stocks a day, the quantiles, the cost a side, the board's size, pool and correlation
 * limit, the regime's trend days and the plan's stop and target in sigma. NT5 (ADR 0168): the
 * event studies' horizons in bars, the one shown first (and Watch this's), and the fewest
 * occurrences a horizon's rates need. NT7 (ADR 0170): the research agent's holdout share,
 * budget, finalists, proposals and horizon, its nightly run and set, and its Telegram message.
 * DEF13 (ADR 0187): the calculations' own defaults: seasonality's fewest days, turn days and
 * level, a break's fewest rows, a factor regression's fewest days and significant |t|, the
 * agent's most conditions and pairs' share, and the board's calibration bins.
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
  | 'factor_window'
  | 'ic_min_stocks'
  | 'ranking_quantiles'
  | 'ranking_cost_bps'
  | 'ranking_candidates'
  | 'ranking_pool'
  | 'ranking_max_rho'
  | 'regime_days'
  | 'plan_stop_sigma'
  | 'plan_target_sigma'
  | 'event_minimum'
  | 'agent_holdout_pct'
  | 'agent_budget'
  | 'agent_finalists'
  | 'agent_proposals'
  | 'agent_horizon'
  | 'seasonality_min_n'
  | 'seasonality_turn_days'
  | 'seasonality_alpha'
  | 'break_min_rows'
  | 'factor_min_days'
  | 'factor_t'
  | 'agent_max_atoms'
  | 'agent_pair_share'
  | 'board_bins';
export type Estimator = QuantSettings['cov_estimator'];
export type Mean = QuantSettings['mean'];
export type FdrMethod = QuantSettings['fdr_method'];
export type RelationsSource = QuantSettings['relations_source'];
export type RankingHorizon = QuantSettings['ranking_horizon'];
/** The horizons a ranking test may use, trading days (the backend's `RankingHorizon`). */
export const HORIZONS: readonly RankingHorizon[] = [1, 2, 3, 5, 10, 15, 21, 42, 63];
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

export const AGENT_SETS: readonly (readonly [QuantSettings['agent_nightly_set'], string])[] = [
  ['research', 'The research universe'],
  ['universe', 'The trading universe'],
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
  ranking_horizons: [1, 5, 10, 21],
  ranking_horizon: 10,
  ic_min_stocks: 30,
  ranking_quantiles: 5,
  ranking_cost_bps: 10,
  ranking_candidates: 10,
  ranking_pool: 20,
  ranking_max_rho: 0.7,
  regime_days: 63,
  plan_stop_sigma: 1,
  plan_target_sigma: 1.5,
  event_horizons: [1, 5, 10, 21],
  event_horizon: 10,
  event_minimum: 20,
  agent_holdout_pct: 30,
  agent_budget: 1000,
  agent_finalists: 20,
  agent_proposals: 5,
  agent_horizon: 10,
  agent_nightly: false,
  agent_nightly_set: 'research',
  agent_telegram: true,
  seasonality_min_n: 30,
  seasonality_turn_days: 3,
  seasonality_alpha: 0.05,
  break_min_rows: 126,
  factor_min_days: 60,
  factor_t: 2,
  agent_max_atoms: 3,
  agent_pair_share: 60,
  board_bins: 10,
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
  ic_min_stocks: [10, 500],
  ranking_quantiles: [2, 10],
  ranking_cost_bps: [0, 100],
  ranking_candidates: [1, 50],
  ranking_pool: [1, 100],
  ranking_max_rho: [0.1, 1],
  regime_days: [5, 252],
  plan_stop_sigma: [0, 5],
  plan_target_sigma: [0, 10],
  event_minimum: [2, 1000],
  agent_holdout_pct: [10, 50],
  agent_budget: [50, 10000],
  agent_finalists: [2, 100],
  agent_proposals: [1, 20],
  agent_horizon: [1, 252],
  seasonality_min_n: [10, 200],
  seasonality_turn_days: [1, 5],
  seasonality_alpha: [0.001, 0.2],
  break_min_rows: [63, 504],
  factor_min_days: [30, 504],
  factor_t: [1, 4],
  agent_max_atoms: [1, 4],
  agent_pair_share: [0, 100],
  board_bins: [5, 20],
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
  'ic_min_stocks',
  'ranking_quantiles',
  'ranking_candidates',
  'ranking_pool',
  'regime_days',
  'event_minimum',
  'agent_holdout_pct',
  'agent_budget',
  'agent_finalists',
  'agent_proposals',
  'agent_horizon',
  'seasonality_min_n',
  'seasonality_turn_days',
  'break_min_rows',
  'factor_min_days',
  'agent_max_atoms',
  'agent_pair_share',
  'board_bins',
]);

/** The fields whose least is excluded. */
export const ABOVE: ReadonlySet<Numeric> = new Set([
  'entry',
  'cap',
  'plan_stop_sigma',
  'plan_target_sigma',
]);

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

function horizons(v: unknown): RankingHorizon[] {
  const all = Array.isArray(v) ? v : [];
  const ok = HORIZONS.filter((h) => all.includes(h));
  return ok.length === all.length && ok.length >= 1 && ok.length <= 6
    ? ok
    : [...QUANT_DEFAULTS.ranking_horizons];
}

/** The event study's horizons: 1 to 6 whole bars from 1 to 252, each once, sorted. */
function eventHorizons(v: unknown): number[] {
  const all = Array.isArray(v) ? v : [];
  const ok = all.every((h) => Number.isInteger(h) && h >= 1 && h <= 252);
  const sorted = [...new Set(all as number[])].sort((a, b) => a - b);
  return ok && sorted.length === all.length && sorted.length >= 1 && sorted.length <= 6
    ? sorted
    : [...QUANT_DEFAULTS.event_horizons];
}

/** Each field in its range; a reversed band, a board horizon outside the horizons or a pool under
 * the board's size falls back whole. */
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
    ranking_horizons: horizons(r['ranking_horizons']),
    ranking_horizon:
      HORIZONS.find((h) => h === r['ranking_horizon']) ?? QUANT_DEFAULTS.ranking_horizon,
    ic_min_stocks: ranged('ic_min_stocks', r['ic_min_stocks']),
    ranking_quantiles: ranged('ranking_quantiles', r['ranking_quantiles']),
    ranking_cost_bps: ranged('ranking_cost_bps', r['ranking_cost_bps']),
    ranking_candidates: ranged('ranking_candidates', r['ranking_candidates']),
    ranking_pool: ranged('ranking_pool', r['ranking_pool']),
    ranking_max_rho: ranged('ranking_max_rho', r['ranking_max_rho']),
    regime_days: ranged('regime_days', r['regime_days']),
    plan_stop_sigma: ranged('plan_stop_sigma', r['plan_stop_sigma']),
    plan_target_sigma: ranged('plan_target_sigma', r['plan_target_sigma']),
    event_horizons: eventHorizons(r['event_horizons']),
    event_horizon:
      typeof r['event_horizon'] === 'number' ? r['event_horizon'] : QUANT_DEFAULTS.event_horizon,
    event_minimum: ranged('event_minimum', r['event_minimum']),
    agent_holdout_pct: ranged('agent_holdout_pct', r['agent_holdout_pct']),
    agent_budget: ranged('agent_budget', r['agent_budget']),
    agent_finalists: ranged('agent_finalists', r['agent_finalists']),
    agent_proposals: ranged('agent_proposals', r['agent_proposals']),
    agent_horizon: ranged('agent_horizon', r['agent_horizon']),
    agent_nightly: r['agent_nightly'] === true,
    agent_nightly_set: oneOf(AGENT_SETS, r['agent_nightly_set'], QUANT_DEFAULTS.agent_nightly_set),
    agent_telegram: r['agent_telegram'] !== false,
    seasonality_min_n: ranged('seasonality_min_n', r['seasonality_min_n']),
    seasonality_turn_days: ranged('seasonality_turn_days', r['seasonality_turn_days']),
    seasonality_alpha: ranged('seasonality_alpha', r['seasonality_alpha']),
    break_min_rows: ranged('break_min_rows', r['break_min_rows']),
    factor_min_days: ranged('factor_min_days', r['factor_min_days']),
    factor_t: ranged('factor_t', r['factor_t']),
    agent_max_atoms: ranged('agent_max_atoms', r['agent_max_atoms']),
    agent_pair_share: ranged('agent_pair_share', r['agent_pair_share']),
    board_bins: ranged('board_bins', r['board_bins']),
  };
  if (q.min_half_life > q.max_half_life) {
    q.min_half_life = QUANT_DEFAULTS.min_half_life;
    q.max_half_life = QUANT_DEFAULTS.max_half_life;
  }
  if (!q.ranking_horizons.includes(q.ranking_horizon)) {
    q.ranking_horizons = [...QUANT_DEFAULTS.ranking_horizons];
    q.ranking_horizon = QUANT_DEFAULTS.ranking_horizon;
  }
  if (!q.event_horizons.includes(q.event_horizon)) {
    q.event_horizons = [...QUANT_DEFAULTS.event_horizons];
    q.event_horizon = QUANT_DEFAULTS.event_horizon;
  }
  if (q.break_min_rows > q.break_history) {
    q.break_min_rows = QUANT_DEFAULTS.break_min_rows;
    q.break_history = QUANT_DEFAULTS.break_history;
  }
  if (q.ranking_pool < q.ranking_candidates) {
    q.ranking_pool = QUANT_DEFAULTS.ranking_pool;
    q.ranking_candidates = QUANT_DEFAULTS.ranking_candidates;
  }
  return q;
}

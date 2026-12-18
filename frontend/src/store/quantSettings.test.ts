import { QUANT_DEFAULTS, sanitizeQuant } from './quantSettings.ts';

describe('sanitizeQuant (QB1, QB2a, QB2b, QB3, QB4, QB5, QB8)', () => {
  it('keeps a valid document and fills what is missing', () => {
    const q = {
      window: 90,
      min_half_life: 3,
      max_half_life: 40,
      entry: 1.5,
      cov_window: 500,
      cov_estimator: 'hybrid',
      ewma_lambda: 0.97,
      risk_aversion: 5,
      mean: 'sample',
      cap: 0.4,
      l1_limit: 1.3,
      l2: 0,
      turnover_cost: 2,
      fdr_q: 0.05,
      fdr_method: 'by',
      family_alpha: 0.1,
      family_block_days: 5,
      research_from: 2020,
      relations_source: 'residuals',
      relations_window: 252,
      break_window: 42,
      break_coverage: 0.9,
      break_history: 504,
      map_nodes: 30,
      factor_window: 252,
      ranking_horizons: [5, 21, 63],
      ranking_horizon: 21,
      ic_min_stocks: 50,
      ranking_quantiles: 10,
      ranking_cost_bps: 5,
      ranking_candidates: 5,
      ranking_pool: 5,
      ranking_max_rho: 0.5,
      regime_days: 21,
      plan_stop_sigma: 1.5,
      plan_target_sigma: 3,
      event_horizons: [2, 15],
      event_horizon: 15,
      event_minimum: 40,
      agent_holdout_pct: 20,
      agent_budget: 500,
      agent_finalists: 10,
      agent_proposals: 3,
      agent_horizon: 5,
      agent_nightly: true,
      agent_nightly_set: 'universe',
      agent_telegram: false,
      seasonality_min_n: 60,
      seasonality_turn_days: 2,
      seasonality_alpha: 0.01,
      break_min_rows: 252,
      factor_min_days: 120,
      factor_t: 2.5,
      agent_max_atoms: 4,
      agent_pair_share: 40,
      board_bins: 20,
    };
    expect(sanitizeQuant(q)).toEqual(q);
    // DEF13: a break that needs more rows than its history falls back with it.
    const short = sanitizeQuant({ ...q, break_min_rows: 504, break_history: 300 });
    expect([short.break_min_rows, short.break_history]).toEqual([126, 756]);
    expect(sanitizeQuant({ map_nodes: 5000, relations_source: 'prices' })).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant(undefined)).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant({ window: 90 })).toEqual({ ...QUANT_DEFAULTS, window: 90 });
  });

  it('drops a value out of range and resets a reversed band', () => {
    expect(sanitizeQuant({ window: 19 }).window).toBe(60);
    expect(sanitizeQuant({ window: 60.5 }).window).toBe(60);
    expect(sanitizeQuant({ entry: 0 }).entry).toBe(1.25);
    expect(sanitizeQuant({ min_half_life: 40, max_half_life: 10 })).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant({ cov_window: 252.5 }).cov_window).toBe(252);
    expect(sanitizeQuant({ ewma_lambda: 1 }).ewma_lambda).toBe(0.94);
    expect(sanitizeQuant({ risk_aversion: 0 }).risk_aversion).toBe(3);
    expect(sanitizeQuant({ cov_estimator: 'median', mean: 'mode' })).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant({ cap: 0 }).cap).toBe(0.25); // above 0
    expect(sanitizeQuant({ cap: 1 }).cap).toBe(1);
    expect(sanitizeQuant({ l1_limit: 0.9 }).l1_limit).toBe(1.6);
    expect(sanitizeQuant({ l2: -1, turnover_cost: 101 })).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant({ fdr_q: 0.6, fdr_method: 'holm', family_alpha: 0 })).toEqual(
      QUANT_DEFAULTS,
    );
    expect(sanitizeQuant({ family_block_days: 21.5 }).family_block_days).toBe(21);
    expect(sanitizeQuant({ research_from: 2010 }).research_from).toBe(2016); // before 2016
    expect(sanitizeQuant({ research_from: 2019.5 }).research_from).toBe(2016);
  });

  it('keeps the board possible (QB8)', () => {
    const d = QUANT_DEFAULTS;
    const sorted = sanitizeQuant({ ranking_horizons: [21, 5], ranking_horizon: 5 });
    expect(sorted.ranking_horizons).toEqual([5, 21]);
    expect(sanitizeQuant({ ranking_horizons: [5, 7] }).ranking_horizons).toEqual([1, 5, 10, 21]);
    expect(sanitizeQuant({ ranking_horizons: [] }).ranking_horizons).toEqual([1, 5, 10, 21]);
    expect(sanitizeQuant({ ranking_horizons: [1, 5], ranking_horizon: 21 })).toEqual(d);
    expect(sanitizeQuant({ ranking_pool: 5, ranking_candidates: 10 })).toEqual(d);
    expect(sanitizeQuant({ ic_min_stocks: 30.5, plan_stop_sigma: 0 })).toEqual(d);
    expect(sanitizeQuant({ ranking_max_rho: 0.05 }).ranking_max_rho).toBe(0.7);
  });

  it("keeps the event study's horizon among its horizons (NT5)", () => {
    const d = QUANT_DEFAULTS;
    expect(d).toMatchObject({
      event_horizons: [1, 5, 10, 21],
      event_horizon: 10,
      event_minimum: 20,
    });
    expect(sanitizeQuant({ event_horizons: [21, 3, 252], event_horizon: 3 })).toMatchObject({
      event_horizons: [3, 21, 252],
      event_horizon: 3,
    });
    expect(sanitizeQuant({ event_horizons: [0, 5] }).event_horizons).toEqual([1, 5, 10, 21]);
    expect(sanitizeQuant({ event_horizons: [5, 5] }).event_horizons).toEqual([1, 5, 10, 21]);
    expect(sanitizeQuant({ event_horizons: [1, 2, 3, 4, 5, 6, 7] }).event_horizons).toEqual([
      1, 5, 10, 21,
    ]);
    expect(sanitizeQuant({ event_horizons: [1, 5], event_horizon: 10 })).toEqual(d);
    expect(sanitizeQuant({ event_minimum: 1 }).event_minimum).toBe(20);
  });

  it("drops an agent field out of range and keeps the switches' defaults (NT7)", () => {
    const d = QUANT_DEFAULTS;
    expect(d).toMatchObject({
      agent_holdout_pct: 30,
      agent_budget: 1000,
      agent_nightly: false,
      agent_telegram: true,
    });
    expect(sanitizeQuant({ agent_holdout_pct: 60, agent_budget: 49 })).toEqual(d);
    expect(sanitizeQuant({ agent_horizon: 2.5, agent_proposals: 0 })).toEqual(d);
    expect(sanitizeQuant({ agent_nightly: 'yes', agent_telegram: 0 })).toEqual(d);
    expect(sanitizeQuant({ agent_nightly_set: 'everything' })).toEqual(d);
  });
});

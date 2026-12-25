/** NT7's log as the Agent tab reads it, a run and one proposal, each fraction through `long`. */
export function agentLog(long: (x: number) => number = (x) => x) {
  const sample = (n: number, mean: number) => ({
    n, dates: n, mean_net: long(mean), mean_gross: long(mean + 0.001), median_net: long(mean),
    hit_rate: long(0.6), hit_ci: { low: long(0.5), high: long(0.7) }, edge: long(mean - 0.001),
    t: long(2.5), mean_ci: { low: long(0.001), high: long(0.02) },
    edge_ci: { low: long(0), high: long(0.019) }, p: long(0.0123),
  }); // prettier-ignore
  const family = {
    candidates: 1000,
    finalists: 20,
    tried: 3000,
    holdout_family: 60,
    holdout_runs: 3,
  };
  const evidence = {
    discovery: sample(120, 0.012), holdout: sample(40, 0.009), double_cost_net: long(0.007),
    folds: 5, folds_positive: 4,
    years: [{ label: '2025', n: 40, mean_net: long(0.008), hit_rate: long(0.6) }],
    regimes: [{ label: 'Bull', n: 30, mean_net: long(0.01), hit_rate: long(0.62) }],
    symbols: 4, symbols_positive: long(0.75), q: long(0.0456), stepm: true, spa_p: long(0.031),
    dsr: long(0.962), survived: true, why_not: null,
    follow_up: { trades: 12, wins: 8, mean_net: long(0.006), best: long(0.04),
      worst: long(-0.02), total: long(0.072) },
  }; // prettier-ignore
  const set = { kind: 'symbols', symbols: ['AAPL', 'MSFT'] };
  const run = {
    id: 'r1', started: '2026-12-14T10:00:00Z', finished: '2026-12-14T10:01:00Z', nightly: false,
    request: { set, side: 'long', goal: '', qb8: false, templates: ['level'] }, horizon: 10,
    holdout_pct: 30, holdout_from: 1_735_689_600, seeded: 'The templates asked', family,
    proposals: ['p1'], set_size: 2, studied: 2, notes: [], survivorship: null,
    finalists: [{ title: 'Price above SMA(50)', expression: 'close > sma(50)',
      evidence: { ...evidence, survived: false, why_not: 'q above the FDR' } }],
  }; // prettier-ignore
  const proposal = {
    id: 'p1', run: 'r1', created: '2026-12-14T10:00:00Z', title: 'RSI(14) below 30',
    expression: 'rsi(14) < 30', filters: { indicators: [], groups: [] }, set, side: 'long',
    horizon: 10, holdout_from: 1_735_689_600, evidence, family, luck: ['Chosen from many.'],
    state: 'proposed', flagged: false, watcher: null, decided: null,
  }; // prettier-ignore
  return { runs: [run], proposals: [proposal] };
}

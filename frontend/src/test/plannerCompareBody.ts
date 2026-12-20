const RUN_X = {
  wealth: 2_100_000,
  wealth_real: 1_800_000,
  xirr: 0.0991,
  xirr_real: 0.07,
  own: 900_000,
  topped_up: 0,
  home: { value: 2_700_000, balance: 600_000, betterment_tax: 0, net_worth: 2_100_000 },
  account: null,
};
const RUN_Y = {
  wealth: 2_500_000,
  wealth_real: 2_100_000,
  xirr: 0.1207,
  xirr_real: 0.09,
  own: 0,
  topped_up: 900_000,
  home: null,
  account: { deposited: 900_000, value: 3_000_000, tax: 500_000, net_value: 2_500_000 },
};

/** POST /api/planner/run, as the backend sends it. */
export const SCENARIO_RESULT = {
  start: '2015-01-15',
  end: '2025-01-15',
  months: 120,
  spent: 900_000,
  x: RUN_X,
  y: RUN_Y,
  options: [RUN_X, RUN_Y],
  difference: -400_000,
  difference_real: -300_000,
  objective: {
    kind: 'end_value',
    x: 1_800_000,
    y: 2_100_000,
    difference: -300_000,
    all: [1_800_000, 2_100_000],
  },
  breakeven: {
    appreciation: 0.0625,
    market_return: 0.12,
    mortgage_shift: null,
    rent_scale: 1.5,
    objective: 'end_value',
  },
  average: {
    x: 1_200_000,
    y: 1_400_000,
    points: [
      {
        months: 40,
        date: '2018-05-15',
        x: 900_000,
        y: 1_000_000,
        x_forced: 800_000,
        y_forced: null,
      },
      {
        months: 80,
        date: '2021-09-15',
        x: 1_700_000,
        y: 1_600_000,
        x_forced: 1_500_000,
        y_forced: null,
      },
      {
        months: 120,
        date: '2025-01-15',
        x: 2_100_000,
        y: 2_500_000,
        x_forced: 1_900_000,
        y_forced: null,
      },
    ],
  },
  decomposition: {
    appreciation: 0.041,
    rent: 0.032,
    leverage: 0.047,
    costs: -0.0209,
    total: 0.0991,
  },
  sensitivity: [
    { input: 'appreciation', step: 0.01, down: -210_000, up: 230_000 },
    { input: 'mortgage_rates', step: 0.01, down: 60_000, up: -90_000 },
    { input: 'rent', step: 0.1, down: -45_000, up: 45_000 },
    { input: 'market_return', step: 0.01, down: 300_000, up: -340_000 },
    { input: 'taxes', step: 0.05, down: null, up: -20_000 },
  ],
  lead: { leader: 'y', since_months: 120, x_share: 1 / 3, step_months: 40 },
  liquidity: {
    discount: 0.1,
    x: { cash: 0, apartment: 2_100_000, forced: 1_900_000, wealth_forced: 1_900_000 },
    y: { cash: 2_500_000, apartment: null, forced: null, wealth_forced: 2_500_000 },
  },
  correlation: { value: 0.12, years: 30, low: -0.25, high: 0.46 },
  paths: {
    x: [
      { date: '2015-01-15', worth: 600_000 },
      { date: '2020-01-15', worth: 1_300_000 },
      { date: '2025-01-15', worth: 2_300_000 },
    ],
    y: [
      { date: '2015-01-31', worth: 610_000 },
      { date: '2020-01-31', worth: 1_500_000 },
      { date: '2024-12-31', worth: 2_900_000 },
    ],
  },
  warnings: ['After the last published CPI it is held flat'],
  assumptions: [],
};

/** POST /api/planner/study: three windows and a win map of two start years by two horizons. */
export const STUDY_RESULT = {
  months: 120,
  summary: {
    windows: 3,
    first: '2002-01-15',
    last: '2002-03-15',
    effective: 1.02,
    p_win: 1 / 3,
    median_difference: -120_000,
    median_difference_real: -90_000,
    x_xirr: 0.05,
    y_xirr: 0.07,
    x_xirr_real: 0.03,
    y_xirr_real: 0.05,
    objective: {
      kind: 'end_value',
      p_win: 1 / 3,
      median_difference: -90_000,
      x_median: 1_500_000,
      y_median: 1_590_000,
    },
  },
  before: 'AAPL has no data before 2001-12-24',
  after: null,
  windows: [],
  win_map: {
    horizons_years: [5, 10],
    rows: [
      {
        start: '2002-01-15',
        cells: [
          {
            x_xirr: 0.08,
            y_xirr: 0.02,
            difference: 300_000,
            objective_difference: 300_000,
            best: null,
          },
          {
            x_xirr: 0.04,
            y_xirr: 0.045,
            difference: -20_000,
            objective_difference: -20_000,
            best: null,
          },
        ],
      },
      {
        start: '2003-01-15',
        cells: [
          {
            x_xirr: 0.03,
            y_xirr: 0.06,
            difference: -90_000,
            objective_difference: -90_000,
            best: null,
          },
          null,
        ],
      },
    ],
  },
  ranking: {
    best: [1 / 3, 2 / 3],
    beats: [
      [0.5, 1 / 3],
      [2 / 3, 0.5],
    ],
    medians: [1_500_000, 1_590_000],
  },
  warnings: [],
  assumptions: [],
};

const SPREAD = { p5: 1_000_000, p25: 1_500_000, p50: 2_000_000, p75: 2_500_000, p95: 3_200_000 };
const RETURNS = { p5: -0.01, p25: 0.02, p50: 0.04, p75: 0.06, p95: 0.09, mean: 0.04, cvar5: -0.03 };
const OPTION_RISK = {
  wealth: { ...SPREAD, mean: 2_050_000, cvar5: 800_000 },
  wealth_real: { ...SPREAD, mean: 2_050_000, cvar5: 800_000 },
  xirr: RETURNS,
  xirr_real: RETURNS,
  shortfall: 0.1,
  regret_mean: 150_000,
  regret_p95: 900_000,
  certainty_equivalent: 1_800_000,
  ruin: 0,
  negative_equity: 0.05,
  stress: 0.25,
  stress_median: 0.31,
  under_water: null,
  drawdown_median: 0.12,
  drawdown_p95: 0.4,
  sharpe: 0.8,
  sortino: 1.4,
};

/** POST /api/planner/simulate: four worlds of a block bootstrap. */
export const SIMULATION_RESULT = {
  method: 'bootstrap',
  runs: 4,
  months: 120,
  market: null,
  history: { first: '2002-01-01', last: '2026-08-01', months: 295, effective: 2.46 },
  p_win: 0.25,
  median_difference: -300_000,
  median_difference_real: -250_000,
  dominance: 'y_second',
  objective: {
    kind: 'end_value',
    p_win: 0.25,
    median_difference: -250_000,
    dominance: 'y_second',
    x: OPTION_RISK.wealth_real,
    y: OPTION_RISK.wealth_real,
  },
  x: OPTION_RISK,
  y: {
    ...OPTION_RISK,
    certainty_equivalent: null,
    ruin: 0.02,
    negative_equity: null,
    stress: null,
    stress_median: null,
    under_water: 0.3,
    sharpe: null,
  },
  samples: {
    x_wealth: [1_000_000, 2_000_000, 3_000_000, 4_000_000],
    y_wealth: [1_500_000, 2_500_000, 3_500_000, 3_900_000],
    x_wealth_real: [900_000, 1_800_000, 2_700_000, 3_600_000],
    y_wealth_real: [1_300_000, 2_200_000, 3_100_000, 3_500_000],
    x_xirr: [0.01, 0.03, 0.05, 0.07],
    y_xirr: [0.02, 0.04, 0.06, 0.065],
    x_xirr_real: [-0.01, 0.01, 0.03, 0.05],
    y_xirr_real: [0, 0.02, 0.04, 0.045],
    x_objective: [900_000, 1_800_000, 2_700_000, 3_600_000],
    y_objective: [1_300_000, 2_200_000, 3_100_000, 3_500_000],
    objectives: [
      [900_000, 1_800_000, 2_700_000, 3_600_000],
      [1_300_000, 2_200_000, 3_100_000, 3_500_000],
    ],
  },
  ranking: {
    best: [0.25, 0.75],
    beats: [
      [0.5, 0.25],
      [0.75, 0.5],
    ],
    medians: [2_250_000, 2_650_000],
  },
  split: [
    { weight: 0, p50: 2_300_000, p5: 900_000, cvar5: 700_000 },
    { weight: 0.5, p50: 2_150_000, p5: 1_200_000, cvar5: 1_000_000 },
    { weight: 1, p50: 2_000_000, p5: 1_000_000, cvar5: 800_000 },
  ],
  warnings: [],
  assumptions: ['Inflation has no spread: it is the same in every world'],
};

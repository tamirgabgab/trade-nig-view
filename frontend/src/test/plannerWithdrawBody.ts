import type { ObjectiveKind } from '../planner/objective.ts';

/** A POST /api/planner/withdraw body: a fixed 10,000 a month from 30,000, two months paid. */
const row = (month: number, date: string, net: number, balance: number) => ({
  month,
  date,
  prices: 1,
  due: month === 0 ? 0 : 10_000,
  sold: net === 0 ? 0 : net + 500,
  commission: 0,
  tax: net === 0 ? 0 : 500,
  fee: 0,
  net,
  net_real: net,
  balance,
  balance_floor: Math.max(balance - 3_000, 0),
  balance_ceiling: balance + 1_500,
  net_floor: net,
  net_ceiling: net,
  home: 0,
  home_cash: 0,
  invested: 0,
  injected: 0,
  spent: 0,
});

const summary = (cost_share: number, balance: number, depleted: number | null) => ({
  cost_share,
  taken: 27_000,
  taken_real: 26_400,
  tax: 1_500,
  fees: 120,
  commissions: 30,
  balance,
  balance_real: balance,
  liquidation: balance,
  liquidation_real: balance,
  depleted_month: depleted,
  depleted_on: depleted === null ? null : '2030-04-15',
  months_paid: depleted === null ? 3 : depleted - 1,
  short_months: depleted === null ? 0 : 4 - depleted,
  first_short_month: depleted,
  first_short_on: depleted === null ? null : '2030-04-15',
  lowest_net_real: depleted === null ? 9_800 : 7_000,
  home_worth: 0,
  home_cash: 0,
  invested: 0,
  injected: 0,
  injected_real: 0,
  injected_pv: 0,
  largest_injection: 0,
  months_injecting: 0,
  flow_real: 26_400,
  spent: 0,
  spent_real: 0,
  home_sold_month: null as number | null,
  home_sold_on: null as string | null,
  home_sale: null as 'planned' | 'empty' | 'forced' | null,
});

export const WITHDRAW_RESULT = {
  start: '2030-01-15',
  end: '2030-04-15',
  months: 3,
  summary: summary(0.5, 0, 3),
  floor: summary(0, 0, 3) as ReturnType<typeof summary> | null,
  ceiling: summary(1, 1_500, null) as ReturnType<typeof summary> | null,
  reversed: null as ReturnType<typeof summary> | null,
  accumulated: null as {
    deposited: number;
    value: number;
    cost_share: number;
    first: string;
    deposits: number;
  } | null,
  rows: [
    row(0, '2030-01-15', 0, 30_000),
    row(1, '2030-02-15', 10_000, 19_500),
    row(2, '2030-03-15', 10_000, 9_000),
    row(3, '2030-04-15', 7_000, 0),
  ],
  objective: { kind: 'end_value' as ObjectiveKind, value: 0 },
  needed_return: {
    solutions: [0.0412],
    ranges: [
      { low: -0.5, high: 0.0412, reached: false },
      { low: 0.0412, high: 1, reached: true },
    ],
  } as { solutions: number[]; ranges: { low: number; high: number; reached: boolean }[] } | null,
  warnings: ['After the last published CPI it is held flat'],
  assumptions: [],
};

/**
 * The same plan with an apartment worth 1,900,000 net that pays 2,000 a month: the floor's account
 * empties in month 2 and the apartment is sold then; the others keep it.
 */
const withHome = (rows: typeof WITHDRAW_RESULT.rows) =>
  rows.map((r) => ({ ...r, home: 1_900_000, home_cash: r.month === 0 ? 0 : 2_000 }));

export const WITHDRAW_HOME_RESULT = {
  ...WITHDRAW_RESULT,
  summary: {
    ...WITHDRAW_RESULT.summary,
    home_worth: 1_900_000,
    home_cash: 6_000,
    liquidation: 1_900_000,
    liquidation_real: 1_850_000,
  },
  floor: {
    ...WITHDRAW_RESULT.floor,
    home_sold_month: 2,
    home_sold_on: '2030-03-15',
    home_sale: 'forced' as const,
    invested: 1_900_000,
  },
  ceiling: { ...WITHDRAW_RESULT.ceiling, home_worth: 1_900_000 },
  rows: withHome(WITHDRAW_RESULT.rows),
};

/** The apartment sold on a date: month 2, for 1,900,000 put into the account. */
export const WITHDRAW_SOLD_RESULT = {
  ...WITHDRAW_HOME_RESULT,
  summary: {
    ...WITHDRAW_HOME_RESULT.summary,
    home_worth: 0,
    liquidation: 0,
    liquidation_real: 0,
    home_sold_month: 2,
    home_sold_on: '2030-03-15',
    home_sale: 'planned' as const,
    invested: 1_900_000,
  },
};

const realization = (start: string | null, left: number, depleted: number | null) => ({
  start,
  left,
  left_real: left * 0.8,
  taken_real: 500_000,
  tax: 20_000,
  depleted_month: depleted,
  lowest_net_real: depleted === null ? 5_800 : 0,
  drawdown: 0.3,
  home_sold_month: null as number | null,
  drawn_share: 0,
  source: 'history' as 'history' | 'drawn',
  objective: left * 0.8,
  injected_real: 0,
});

const bound = (cost_share: number, lasts: number) => ({
  cost_share,
  lasts,
  left_real: 480_000 * (1 + cost_share),
  taken_real: 500_000,
  lowest_net_real: 4_000 + 2_000 * cost_share,
});

/**
 * A POST /api/planner/withdraw/study body: three windows of ten years from 1,000,000. One ran
 * out in month 80; the others left 600,000 and 1,500,000.
 */
export const WITHDRAW_MANY_RESULT = {
  method: 'windows' as 'windows' | 'bootstrap' | 'monte_carlo',
  months: 120,
  count: 3,
  start_worth: 1_000_000,
  objective: 'end_value' as ObjectiveKind,
  realizations: [
    realization('2002-01-15', 0, 80),
    realization('2002-02-15', 600_000, null),
    realization('2002-03-15', 1_500_000, null),
  ],
  bounds: [bound(0, 1 / 3), bound(0.5, 2 / 3), bound(1, 1)],
  survival: [
    { month: 0, share: 1, floor: 1, ceiling: 1, drawn_share: 0, source: 'history' as const },
    { month: 60, share: 1, floor: 2 / 3, ceiling: 1, drawn_share: 0, source: 'history' as const },
    {
      month: 120,
      share: 2 / 3,
      floor: 1 / 3,
      ceiling: 1,
      drawn_share: 0,
      source: 'history' as const,
    },
  ],
  income: [
    {
      year: 1,
      p5: 5_000,
      p25: 5_500,
      p50: 6_000,
      p75: 6_500,
      p95: 7_000,
      drawn_share: 0,
      source: 'history' as const,
    },
    {
      year: 2,
      p5: 4_000,
      p25: 5_000,
      p50: 6_000,
      p75: 7_000,
      p95: 8_000,
      drawn_share: 0,
      source: 'history' as const,
    },
  ],
  sustainable: { amount: 5_250, target_pct: 95 } as { amount: number; target_pct: number } | null,
  horizon: 79,
  capital: null as { amount: number | null; target_pct: number } | null,
  evidence: { independent: 1.02 as number | null, history_months: null as number | null },
  market: null as { mean_pct: number; sd_pct: number; estimated: boolean } | null,
  before: 'AAPL has no data before 2001-12-24: start the plan later' as string | null,
  after: null as string | null,
  warnings: [],
  assumptions: ['The CPI is assumed: every window has the same inflation'],
};

const vehicle = (kind: string, lasts: number, sustainable: number | null) => ({
  kind,
  lasts,
  left_real: 450_000,
  taken_real: 480_000,
  switch_value: 400_000,
  switch_net: 360_000,
  sustainable,
});

/**
 * A POST /api/planner/withdraw/retire/simulate body (M6): three worlds from the Market tab's
 * plan, each from its own lots (no tax bounds), drawn from 11/2026 on, and the two vehicles.
 */
export const WITHDRAW_RETIRE_RESULT = {
  ...WITHDRAW_MANY_RESULT,
  method: 'bootstrap' as const,
  start_worth: 400_000,
  realizations: WITHDRAW_MANY_RESULT.realizations.map((r, index) => ({
    ...r,
    start: null,
    switch_value: 300_000 + 100_000 * index,
    first_drawn: '2026-11-01',
    drawn_share: 0.8,
    source: 'drawn' as const,
  })),
  bounds: [],
  survival: WITHDRAW_MANY_RESULT.survival.map((p) => ({
    ...p,
    drawn_share: p.month === 0 ? 0 : 1,
    source: p.month === 0 ? ('history' as const) : ('drawn' as const),
  })),
  evidence: { independent: 1.6, history_months: 298, term_months: 240 },
  switch: '2020-01-15',
  vehicles: [
    vehicle('account', 2 / 3, 5_250),
    vehicle('study_fund', 1, null),
    vehicle('provident_fund', 1, null),
  ],
  drawn: {
    splice: '2026-11-01',
    first: '2026-11-01',
    months_history: 142,
    months_drawn: 98,
    method: 'bootstrap',
    history_from: '2002-01-01',
    history_to: '2026-10-01',
    effective: 1.24,
    starts_past: 3,
    history_lasts: null,
    history_count: 0,
    note: 'From 11/2026 on, the market is drawn from 01/2002–10/2026 by block bootstrap, not history: these months are assumptions only.',
  },
  seconds: 12,
  warnings: ['This run took 12 s: 3 worlds x 3 alternatives x both phases'],
  assumptions: [],
};

/** The plan from a Market plan's lots: no tax bounds, and what the plan handed over. */
export const WITHDRAW_LOTS_RESULT = {
  ...WITHDRAW_RESULT,
  summary: { ...summary(0.62, 0, 3) },
  floor: null,
  ceiling: null,
  accumulated: {
    deposited: 190_000,
    value: 310_000,
    cost_share: 0.62,
    first: '2015-01-02',
    deposits: 120,
  },
};

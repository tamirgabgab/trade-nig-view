import type { MortgageOption, MortgageResult } from '../api/mortgage.ts';

const option = (after: 'shorter' | 'lower', bar: number, ahead: number): MortgageOption => ({
  after,
  fee: {
    total: 60,
    operational: 60,
    no_notice: 0,
    index: 0,
    discounting: 0,
    reduction: 0,
    other: null,
  },
  payment: after === 'shorter' ? 6112 : 5463,
  payments: after === 'shorter' ? 142 : 240,
  ends: after === 'shorter' ? '2038-10-31' : '2046-12-31',
  to_pay: 1_400_000,
  money: 262_000,
  money_real: 176_000,
  ahead,
  bar: { nominal_pct: bar, real_pct: bar - 2, untaxed_pct: 4.91 },
  drawn: null,
  curve: [
    { value: 0, difference: -100_000 },
    { value: 10, difference: 200_000 },
  ],
});

/** An answer of POST /api/planner/mortgage. */
export const MORTGAGE: MortgageResult = {
  day: '2026-12-31',
  amount: 100_000,
  left: 333_000,
  owed: 1_000_000,
  rate_pct: 4.8,
  discounted: 0,
  average: null,
  granted: null,
  keep: {
    payment: 6112,
    payments: 240,
    ends: '2046-12-31',
    to_pay: 1_450_000,
    money: 277_000,
    money_real: 186_000,
  },
  options: [option('shorter', 5.57, 15_314), option('lower', 5.53, -9_251)],
  worlds: null,
  warnings: [],
  assumptions: ['The tax at the end is one rate'],
};

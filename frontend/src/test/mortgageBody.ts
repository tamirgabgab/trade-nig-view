import type {
  MortgageHistory,
  MortgageOption,
  MortgageResult,
  RefinanceHistory,
  RefinanceResult,
} from '../api/mortgage.ts';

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

const track = (amount: number, bars: number[]): MortgageResult['tracks'][number] => ({
  amount,
  ways: [
    { after: 'shorter', fee: 60, bars },
    { after: 'lower', fee: 60, bars: bars.map((b) => b - 0.04) },
  ],
});

/** An answer of POST /api/planner/mortgage. */
export const MORTGAGE: MortgageResult = {
  day: '2026-12-31',
  amount: 100_000,
  left: 333_000,
  owed: 1_000_000,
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
  rates_pct: [2.25, 3.25, 4.25],
  tracks: [
    track(100_000, [5.57, 5.57, 5.57]),
    track(100_000, [4.1, 5.3, 6.5]),
    track(100_000, [5.3, 5.9, 6.5]),
  ],
  warnings: [],
  assumptions: ['The tax at the end is one rate'],
};

/** Nine starts of ten-year loans, the Bank of Israel rate from 9% to 1%: investing against a shorter
 *  loan was ahead in the last six, by ₪10,000 more each. */
const windows = Array.from({ length: 9 }, (_, i) => {
  const way = { fee: 1000 - 100 * i, ahead: (i - 2) * 10_000 - 5000, earned_pct: i + 1 };
  return {
    start: `200${String(i)}-01-31`,
    rate_pct: 9 - i,
    ways: [
      { ...way, after: 'shorter' as const, bar_pct: 4.5 },
      { ...way, after: 'lower' as const, ahead: way.ahead - 50_000, bar_pct: i === 0 ? null : 5.5 },
    ],
  };
});

/** An answer of POST /api/planner/mortgage/history. */
export const HISTORY: MortgageHistory = {
  own: 240,
  sweeps: [
    {
      months: 60,
      windows: windows.slice(3),
      separate: 1.98,
      before: 'SPY has no data',
      after: null,
    },
    { months: 120, windows, separate: 1.79, before: 'SPY has no data', after: 'It ends after' },
    { months: 240, windows: [], separate: null, before: 'No start is this long', after: null },
  ],
  warnings: ['The dollar is Yahoo’s'],
  assumptions: ['The money is new'],
};

const FEE = { operational: 60, no_notice: 0, index: 0, discounting: 0, reduction: 0, other: null };

/** An answer of POST /api/planner/mortgage/refinance: the fixed track gains, the prime one loses. */
export const REFINANCED: RefinanceResult = {
  day: '2026-12-31',
  owed: 1_000_000,
  payment: [6112, 5890],
  to_pay: [1_569_000, 1_545_000],
  fee: 19_013,
  costs: 0,
  cash: 19_013,
  gain: 18_000,
  back_months: 98,
  reduction_pct: 20,
  tracks: [
    {
      track: 0,
      left: 333_000,
      borrowed: 333_000,
      rate_pct: 4.8,
      offer_pct: 3.5,
      average_offer_pct: 4,
      average_offer_month: '2026-11',
      discount_pct: 4.07,
      average: { pct: 4.07, month: '2026-11' },
      granted: { pct: 4.9, month: '2022-11' },
      fee: { ...FEE, total: 18_953, discounting: 23_616, reduction: 4723 },
      costs: 0,
      payment: [2161, 1931],
      ends: ['2046-12-31', '2046-12-31'],
      above: 23_616,
      below: 14_299,
      gain: 18_962,
      pays_below_pct: 4.16,
      curve: [
        { value: 2.5, difference: 47_000 },
        { value: 5.2, difference: -31_000 },
      ],
    },
    {
      track: 1,
      left: 333_000,
      borrowed: 333_000,
      rate_pct: 4.25,
      offer_pct: -0.45,
      average_offer_pct: -0.45,
      average_offer_month: '2026-11',
      discount_pct: 4.07,
      average: null,
      granted: null,
      fee: { ...FEE, total: 60 },
      costs: 0,
      payment: [2062, 2070],
      ends: ['2046-12-31', '2046-12-31'],
      above: -14_000,
      below: 13_098,
      gain: -962,
      pays_below_pct: -0.5,
      curve: [
        { value: -1.5, difference: 15_000 },
        { value: 0.5, difference: -16_000 },
      ],
    },
  ],
  waits: [
    {
      day: '2027-12-31',
      reduction_pct: 30,
      changes: [2],
      fee: 15_452,
      gain: 19_100,
      rise_pct: 0.03,
    },
  ],
  warnings: ['Track 3, if it stays, is counted at 4.20%'],
  assumptions: ['An estimate'],
};

const start = (taken: string, moved_pct: number, gain: number) => ({
  taken,
  day: taken,
  rate_pct: 4,
  offer_pct: 3.5,
  moved_pct,
  fee: 60,
  gain,
});
/** An answer of POST /api/planner/mortgage/refinance/history. */
export const REFINANCE_HISTORY: RefinanceHistory = {
  years: 4,
  loan_margin_pct: 0.1,
  offer_margin_pct: -0.5,
  sweeps: [
    {
      years: 1,
      separate: 1.1,
      starts: [start('2013-04-30', -0.5, -60), start('2013-05-30', -0.4, -60)],
    },
    {
      years: 5,
      separate: 1.2,
      starts: [
        start('2013-04-30', -1, 9000),
        start('2013-05-30', -0.5, 3000),
        start('2013-06-30', 1, -20_000),
      ],
    },
  ],
  warnings: [],
  assumptions: ['As known on the day'],
};

import type { MortgageHistory, MortgageOption, MortgageResult } from '../api/mortgage.ts';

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

const track = (amount: number, left: number, bars: number[]): MortgageResult['tracks'][number] => ({
  amount,
  left,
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
    track(100_000, 333_000, [5.57, 5.57, 5.57]),
    track(100_000, 333_000, [4.1, 5.3, 6.5]),
    track(100_000, 334_000, [5.9, 5.9, 5.9]),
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
  amount: 100_000,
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

const axis = (
  id: string,
  label: string,
  group: string,
  plan: number,
  [low, high, step]: [number, number, number],
  unit = 'rate',
) => ({ id, label, unit, group, low, high, step, value: plan, plan });

/** POST /api/planner/constant, as the backend sends it: two breakevens along the market's return. */
export const CONSTANT_RESULT = {
  axes: [
    axis('market', 'Market return', 'Rates', 0.07, [-0.05, 0.15, 0.001]),
    axis('appreciation', 'Apartment appreciation', 'Rates', 0.03, [-0.05, 0.1, 0.001]),
    axis('loan_rate', 'Loan rate', 'Rates', 0.045, [0, 0.1, 0.0005]),
    axis('inflation', 'Inflation', 'Rates', 0.025, [0, 0.1, 0.001]),
    axis('price', 'Price', 'Apartment', 2_000_000, [1_000_000, 4_000_000, 10_000], 'money'),
    axis('equity', 'Equity', 'Apartment', 600_000, [0, 2_000_000, 10_000], 'money'),
    axis('months', 'Holding time', 'Apartment', 120, [12, 360, 1], 'months'),
    axis('gains_tax', 'Capital gains tax', 'Taxes', 0.25, [0, 0.5, 0.01]),
    axis('betterment_tax', 'Betterment tax', 'Taxes', 0.25, [0, 0.5, 0.01]),
    axis('management_fee', 'Management fee a year', 'Account fees', 0.005, [0, 0.02, 0.0001]),
  ],
  axis: 'market',
  x: { wealth: 1_500_000, wealth_real: 1_170_000, xirr: 0.051 },
  y: { wealth: 1_620_000, wealth_real: 1_270_000, xirr: 0.0634 },
  difference: -120_000,
  difference_real: -100_000,
  parts: [
    { key: 'sale', label: 'Sale after its costs', value: 2_600_000 },
    { key: 'purchase', label: 'Equity and purchase costs', value: -2_800_000 },
    { key: 'gains_tax', label: 'Capital gains tax', value: 80_000 },
  ],
  plain: -120_000,
  engine: -119_940,
  own: -150_000,
  refinance_gain: null,
  curve: [
    { value: -0.05, difference: -50_000 },
    { value: 0.02, difference: 90_000 },
    { value: 0.07, difference: -120_000 },
    { value: 0.15, difference: -900_000 },
  ],
  solutions: [-0.0215, 0.0461],
  ranges: [
    { low: -0.05, high: -0.0215, leader: 'y' },
    { low: -0.0215, high: 0.0461, leader: 'x' },
    { low: 0.0461, high: 0.15, leader: 'y' },
  ],
  warnings: [],
  assumptions: ['Every rate is constant'],
};
